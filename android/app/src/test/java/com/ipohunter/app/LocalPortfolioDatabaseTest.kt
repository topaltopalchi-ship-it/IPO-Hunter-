package com.ipohunter.app

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner

@RunWith(RobolectricTestRunner::class)
class LocalPortfolioDatabaseTest {
    private lateinit var context: Context
    private var database: LocalPortfolioDatabase? = null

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
    fun backupRestorePreservesPortfolioPositions() {
        val source = db()
        source.save(position())
        val backup = source.exportBackupJson()

        source.close()
        database = null
        context.deleteDatabase(DATABASE_NAME)

        val target = db()
        assertEquals(1, target.restoreBackupJson(backup))
        val restored = target.all().single()
        assertEquals("AAA", restored.symbol)
        assertEquals("12", restored.quantity)
        assertEquals("1000", restored.averageCost)
        assertEquals("1250", restored.lastPrice)
        assertEquals(1234L, restored.updatedAt)
    }

    @Test
    fun restoreRefusesToMergeWithExistingPosition() {
        val target = db()
        target.save(position())
        assertThrows(IllegalArgumentException::class.java) {
            target.restoreBackupJson(target.exportBackupJson())
        }
        assertEquals(1, target.all().size)
    }

    @Test
    fun duplicateSymbolsAreRejectedBeforeDatabaseChanges() {
        val source = db()
        source.save(position())
        val backup = source.exportBackupJson()
        backup.getJSONArray("positions").put(backup.getJSONArray("positions").getJSONObject(0))
        source.close()
        database = null
        context.deleteDatabase(DATABASE_NAME)

        val target = db()
        assertThrows(IllegalArgumentException::class.java) {
            target.restoreBackupJson(backup)
        }
        assertTrue(target.all().isEmpty())
    }

    private fun db() = LocalPortfolioDatabase(context).also { database = it }

    private fun position() = LocalPortfolioPosition("AAA", "12", "1000", "1250", 1234L)

    companion object {
        private const val DATABASE_NAME = "ipo_hunter_portfolio.db"
    }
}
