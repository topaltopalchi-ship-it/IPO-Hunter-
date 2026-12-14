package com.ipohunter.app

import android.content.ContentValues
import android.content.Context
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteOpenHelper

data class LocalOrderDraft(
    val id: String,
    val symbol: String,
    val currency: String,
    val budget: String,
    val buyingPower: String,
    val limitPrice: String,
    val quantity: String,
    val estimatedAmount: String,
    val createdAt: Long,
    val status: String
)

class LocalOrderDatabase(context: Context) :
    SQLiteOpenHelper(context, DATABASE_NAME, null, DATABASE_VERSION) {

    override fun onCreate(db: SQLiteDatabase) {
        createDraftTable(db)
        createAuditTable(db)
    }

    private fun createDraftTable(db: SQLiteDatabase) {
        db.execSQL(
            """
            CREATE TABLE IF NOT EXISTS $TABLE_DRAFTS (
                id TEXT PRIMARY KEY NOT NULL,
                symbol TEXT NOT NULL,
                currency TEXT NOT NULL,
                budget TEXT NOT NULL,
                buying_power TEXT NOT NULL,
                limit_price TEXT NOT NULL,
                quantity TEXT NOT NULL,
                estimated_amount TEXT NOT NULL,
                created_at INTEGER NOT NULL,
                status TEXT NOT NULL
            )
            """.trimIndent()
        )
        db.execSQL("CREATE INDEX IF NOT EXISTS idx_drafts_created_at ON $TABLE_DRAFTS(created_at DESC)")
    }

    private fun createAuditTable(db: SQLiteDatabase) {
        db.execSQL(
            """
            CREATE TABLE IF NOT EXISTS $TABLE_AUDIT (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                intent_id TEXT NOT NULL,
                from_status TEXT,
                to_status TEXT NOT NULL,
                actor TEXT NOT NULL,
                occurred_at INTEGER NOT NULL,
                reason TEXT NOT NULL
            )
            """.trimIndent()
        )
        db.execSQL("CREATE INDEX IF NOT EXISTS idx_local_audit_intent ON $TABLE_AUDIT(intent_id, event_id)")
    }

    override fun onUpgrade(db: SQLiteDatabase, oldVersion: Int, newVersion: Int) {
        if (oldVersion < 2) {
            createAuditTable(db)
        }
    }

    fun saveDraft(draft: LocalOrderDraft) {
        val values = ContentValues().apply {
            put("id", draft.id)
            put("symbol", draft.symbol)
            put("currency", draft.currency)
            put("budget", draft.budget)
            put("buying_power", draft.buyingPower)
            put("limit_price", draft.limitPrice)
            put("quantity", draft.quantity)
            put("estimated_amount", draft.estimatedAmount)
            put("created_at", draft.createdAt)
            put("status", draft.status)
        }
        writableDatabase.insertOrThrow(TABLE_DRAFTS, null, values)
        recordEvent(
            draft.id, null, draft.status, "local-device",
            draft.createdAt, "draft_created_on_device"
        )
    }

    /**
     * Records the user's one-time local approval and arms the draft.
     * This is device-local bookkeeping only; it never contacts a server or broker.
     */
    fun approveAndArm(intentId: String, actor: String = "local-device-user"): Boolean {
        if (intentId.isBlank() || actor.isBlank()) return false
        val db = writableDatabase
        db.beginTransaction()
        try {
            val currentStatus = db.query(
                TABLE_DRAFTS,
                arrayOf("status"),
                "id = ?",
                arrayOf(intentId),
                null,
                null,
                null,
                "1"
            ).use { cursor ->
                if (cursor.moveToFirst()) cursor.getString(0) else null
            }
            if (currentStatus != STATUS_LOCAL_DRAFT) return false

            val now = System.currentTimeMillis()
            val approvedValues = ContentValues().apply {
                put("status", STATUS_LOCAL_APPROVED)
            }
            val changed = db.update(
                TABLE_DRAFTS,
                approvedValues,
                "id = ? AND status = ?",
                arrayOf(intentId, STATUS_LOCAL_DRAFT)
            )
            if (changed != 1) return false

            insertAudit(db, intentId, STATUS_LOCAL_DRAFT, STATUS_LOCAL_APPROVED,
                actor, now, "user_confirmed_order")
            val armedValues = ContentValues().apply {
                put("status", STATUS_LOCAL_ARMED)
            }
            val armedChanged = db.update(
                TABLE_DRAFTS,
                armedValues,
                "id = ? AND status = ?",
                arrayOf(intentId, STATUS_LOCAL_APPROVED)
            )
            if (armedChanged != 1) return false

            insertAudit(db, intentId, STATUS_LOCAL_APPROVED, STATUS_LOCAL_ARMED,
                actor, now, "armed_locally_not_submitted")
            db.setTransactionSuccessful()
            return true
        } finally {
            db.endTransaction()
        }
    }

    private fun recordEvent(
        intentId: String,
        fromStatus: String?,
        toStatus: String,
        actor: String,
        occurredAt: Long,
        reason: String
    ) {
        insertAudit(writableDatabase, intentId, fromStatus, toStatus, actor, occurredAt, reason)
    }

    private fun insertAudit(
        db: SQLiteDatabase,
        intentId: String,
        fromStatus: String?,
        toStatus: String,
        actor: String,
        occurredAt: Long,
        reason: String
    ) {
        val values = ContentValues().apply {
            put("intent_id", intentId)
            if (fromStatus == null) putNull("from_status") else put("from_status", fromStatus)
            put("to_status", toStatus)
            put("actor", actor)
            put("occurred_at", occurredAt)
            put("reason", reason)
        }
        db.insertOrThrow(TABLE_AUDIT, null, values)
    }

    fun getAuditHistory(intentId: String): List<String> {
        val events = mutableListOf<String>()
        readableDatabase.query(
            TABLE_AUDIT,
            arrayOf("from_status", "to_status", "actor", "occurred_at", "reason"),
            "intent_id = ?",
            arrayOf(intentId),
            null,
            null,
            "event_id ASC"
        ).use { cursor ->
            while (cursor.moveToNext()) {
                val from = if (cursor.isNull(0)) "—" else cursor.getString(0)
                events += "$from → ${cursor.getString(1)} · ${cursor.getString(2)} · ${cursor.getLong(3)} · ${cursor.getString(4)}"
            }
        }
        return events
    }

    fun deleteDraft(id: String): Int {
        val db = writableDatabase
        db.beginTransaction()
        try {
            db.delete(TABLE_AUDIT, "intent_id = ?", arrayOf(id))
            val deleted = db.delete(TABLE_DRAFTS, "id = ?", arrayOf(id))
            db.setTransactionSuccessful()
            return deleted
        } finally {
            db.endTransaction()
        }
    }

    fun getRecentDrafts(limit: Int = 100): List<LocalOrderDraft> {
        val safeLimit = limit.coerceIn(1, 500)
        val drafts = mutableListOf<LocalOrderDraft>()
        readableDatabase.query(
            TABLE_DRAFTS,
            arrayOf(
                "id", "symbol", "currency", "budget", "buying_power",
                "limit_price", "quantity", "estimated_amount", "created_at", "status"
            ),
            null,
            null,
            null,
            null,
            "created_at DESC",
            safeLimit.toString()
        ).use { cursor ->
            while (cursor.moveToNext()) {
                drafts += LocalOrderDraft(
                    id = cursor.getString(0),
                    symbol = cursor.getString(1),
                    currency = cursor.getString(2),
                    budget = cursor.getString(3),
                    buyingPower = cursor.getString(4),
                    limitPrice = cursor.getString(5),
                    quantity = cursor.getString(6),
                    estimatedAmount = cursor.getString(7),
                    createdAt = cursor.getLong(8),
                    status = cursor.getString(9)
                )
            }
        }
        return drafts
    }

    companion object {
        const val STATUS_LOCAL_DRAFT = "LOCAL_DRAFT"
        const val STATUS_LOCAL_APPROVED = "LOCAL_APPROVED"
        const val STATUS_LOCAL_ARMED = "LOCAL_ARMED"

        private const val DATABASE_NAME = "ipo_hunter_local.db"
        private const val DATABASE_VERSION = 2
        private const val TABLE_DRAFTS = "order_drafts"
        private const val TABLE_AUDIT = "order_audit_events"
    }
}
