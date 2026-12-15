package com.ipohunter.app

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import org.json.JSONArray
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner

@RunWith(RobolectricTestRunner::class)
class LocalOrderDatabaseTest {
    private lateinit var context: Context
    private var database: LocalOrderDatabase? = null

    @Before
    fun setUp() {
        context = ApplicationProvider.getApplicationContext()
        context.deleteDatabase(DATABASE_NAME)
    }

    @After
    fun tearDown() {
        database?.close()
        context.deleteDatabase(DATABASE_NAME)
    }

    @Test
    fun backupRestorePreservesDraftStatusAndFullAuditTrail() {
        val original = db()
        original.saveDraft(sampleDraft())
        assertTrue(original.approveAndArm("draft-1"))
        val backup = original.exportBackupJson()

        original.close()
        database = null
        context.deleteDatabase(DATABASE_NAME)

        val restored = db()
        assertEquals(1, restored.restoreBackupJson(backup))
        val draft = restored.getRecentDrafts().single()
        assertEquals(LocalOrderDatabase.STATUS_LOCAL_ARMED, draft.status)

        val history = restored.getAuditHistory("draft-1")
        assertEquals(3, history.size)
        assertTrue(history[0].contains("draft_created_on_device"))
        assertTrue(history[1].contains("user_confirmed_order"))
        assertTrue(history[2].contains("armed_locally_not_submitted"))
    }

    @Test
    fun restoreRefusesToMergeIntoNonEmptyDatabase() {
        val source = db()
        source.saveDraft(sampleDraft())
        val backup = source.exportBackupJson()

        source.saveDraft(sampleDraft(id = "draft-2"))
        assertThrows(IllegalArgumentException::class.java) {
            source.restoreBackupJson(backup)
        }
        assertEquals(2, source.getRecentDrafts().size)
    }

    @Test
    fun unsupportedBackupVersionIsRejectedWithoutWritingRecords() {
        val invalid = JSONObject()
            .put("format", "IPO_HUNTER_LOCAL_BACKUP")
            .put("schemaVersion", 999)
            .put("drafts", JSONArray())
            .put("auditEvents", JSONArray())

        assertThrows(IllegalArgumentException::class.java) {
            db().restoreBackupJson(invalid.toString())
        }
        assertTrue(db().getRecentDrafts().isEmpty())
    }

    @Test
    fun duplicateDraftIdsAreRejectedBeforeDatabaseChanges() {
        val source = db()
        source.saveDraft(sampleDraft())
        val root = JSONObject(source.exportBackupJson())
        val drafts = root.getJSONArray("drafts")
        drafts.put(drafts.getJSONObject(0))

        source.close()
        database = null
        context.deleteDatabase(DATABASE_NAME)

        val target = db()
        assertThrows(IllegalArgumentException::class.java) {
            target.restoreBackupJson(root.toString())
        }
        assertFalse(target.getRecentDrafts().isNotEmpty())
    }

    private fun db(): LocalOrderDatabase {
        return LocalOrderDatabase(context).also { database = it }
    }

    private fun sampleDraft(id: String = "draft-1") = LocalOrderDraft(
        id = id,
        symbol = "TEST",
        currency = "IRR",
        budget = "1000000",
        buyingPower = "1000000",
        limitPrice = "10000",
        quantity = "100",
        estimatedAmount = "1000000",
        createdAt = 1_735_689_600_000L,
        status = LocalOrderDatabase.STATUS_LOCAL_DRAFT
    )

    companion object {
        private const val DATABASE_NAME = "ipo_hunter_local.db"
    }
}
