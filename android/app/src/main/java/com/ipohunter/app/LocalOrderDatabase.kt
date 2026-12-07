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
        db.execSQL(
            """
            CREATE TABLE $TABLE_DRAFTS (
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
        db.execSQL("CREATE INDEX idx_drafts_created_at ON $TABLE_DRAFTS(created_at DESC)")
    }

    override fun onUpgrade(db: SQLiteDatabase, oldVersion: Int, newVersion: Int) {
        // Keep existing drafts. Future schema changes must use explicit migrations.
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
    }

    fun deleteDraft(id: String): Int {
        return writableDatabase.delete(
            TABLE_DRAFTS,
            "id = ?",
            arrayOf(id)
        )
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
        private const val DATABASE_NAME = "ipo_hunter_local.db"
        private const val DATABASE_VERSION = 1
        private const val TABLE_DRAFTS = "order_drafts"
    }
}
