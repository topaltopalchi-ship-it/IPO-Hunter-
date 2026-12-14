package com.ipohunter.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class OfflineStockAnalyzerTest {
    @Test
    fun parsesAndAnalyzesMultipleSymbols() {
        val csv = buildString {
            appendLine("symbol,date,open,high,low,close,volume")
            for (symbol in listOf("AAA", "BBB")) {
                for (day in 0 until 70) {
                    val close = if (symbol == "AAA") 100.0 + day else 200.0 - day * 0.3
                    val date = LocalDate.of(2026, 10, 1).plusDays(day.toLong())
                    appendLine("$symbol,$date,$close,\${close + 1},\${close - 1},$close,1000")
                }
            }
        }
        val parsed = OfflineStockAnalyzer.parseCsv(csv)
        assertEquals(140, parsed.size)
        val results = OfflineStockAnalyzer.analyze(parsed, LocalDate.of(2026, 12, 14))
        assertEquals(2, results.size)
        assertTrue(results.all { it.score in 0..5 })
        assertTrue(results.all { it.rsi14 in 0.0..100.0 })
    }

    @Test
    fun rejectsMissingRequiredColumn() {
        val csv = "symbol,date,open,high,low,close\nAAA,2026-01-01,10,11,9,10"
        assertThrows(IllegalArgumentException::class.java) {
            OfflineStockAnalyzer.parseCsv(csv)
        }
    }

    @Test
    fun rejectsDuplicateSymbolAndDate() {
        val csv = """symbol,date,open,high,low,close,volume
AAA,2026-01-01,10,11,9,10,100
AAA,2026-01-01,10,11,9,10,100"""
        assertThrows(IllegalArgumentException::class.java) {
            OfflineStockAnalyzer.parseCsv(csv)
        }
    }

    @Test
    fun staleDataNeverProducesBuyWatchSignal() {
        val csv = buildString {
            appendLine("symbol,date,open,high,low,close,volume")
            for (day in 0 until 70) {
                val close = 100.0 + day
                val date = LocalDate.of(2025, 1, 1).plusDays(day.toLong())
                appendLine("AAA,$date,$close,\${close + 1},\${close - 1},$close,1000")
            }
        }
        val result = OfflineStockAnalyzer.analyze(
            OfflineStockAnalyzer.parseCsv(csv),
            LocalDate.of(2026, 12, 14)
        ).single()
        assertEquals(TechnicalSignal.INSUFFICIENT, result.signal)
        assertTrue(result.isStale)
    }
}
