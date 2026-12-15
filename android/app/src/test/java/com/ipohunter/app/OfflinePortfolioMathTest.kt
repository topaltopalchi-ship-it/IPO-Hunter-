package com.ipohunter.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.math.BigDecimal

class OfflinePortfolioMathTest {
    @Test
    fun calculatesPositionValueAndProfit() {
        val position = LocalPortfolioPosition("AAA", "10", "100", "125", 1L)
        val result = OfflinePortfolioMath.value(position)
        assertEquals(BigDecimal("1000"), result.invested)
        assertEquals(BigDecimal("1250"), result.marketValue)
        assertEquals(BigDecimal("250"), result.profitLoss)
        assertEquals(BigDecimal("25.0000"), result.profitPercent)
    }

    @Test
    fun calculatesLossAndAggregatePortfolioReturn() {
        val positions = listOf(
            LocalPortfolioPosition("AAA", "10", "100", "90", 1L),
            LocalPortfolioPosition("BBB", "2", "200", "250", 1L)
        )
        val result = OfflinePortfolioMath.total(positions)
        assertEquals(BigDecimal("1400"), result.invested)
        assertEquals(BigDecimal("1400"), result.marketValue)
        assertEquals(BigDecimal.ZERO, result.profitLoss)
        assertEquals(BigDecimal("0.0000"), result.profitPercent)
    }

    @Test
    fun rejectsZeroOrNegativeQuantity() {
        assertThrows(IllegalArgumentException::class.java) {
            OfflinePortfolioMath.value(LocalPortfolioPosition("AAA", "0", "10", "11", 1L))
        }
        assertThrows(IllegalArgumentException::class.java) {
            OfflinePortfolioMath.value(LocalPortfolioPosition("AAA", "-2", "10", "11", 1L))
        }
    }

    @Test
    fun zeroCostBasisDoesNotDivideByZero() {
        val result = OfflinePortfolioMath.value(
            LocalPortfolioPosition("AAA", "5", "0", "12", 1L)
        )
        assertEquals(BigDecimal("60"), result.marketValue)
        assertEquals(BigDecimal.ZERO, result.profitPercent)
    }
}
