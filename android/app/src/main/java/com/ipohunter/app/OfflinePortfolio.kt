package com.ipohunter.app

import android.content.ContentValues
import android.content.Context
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteOpenHelper
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import org.json.JSONArray
import org.json.JSONObject
import java.math.BigDecimal
import java.math.RoundingMode

data class LocalPortfolioPosition(
    val symbol: String,
    val quantity: String,
    val averageCost: String,
    val lastPrice: String,
    val updatedAt: Long
)

data class PortfolioValuation(
    val invested: BigDecimal,
    val marketValue: BigDecimal,
    val profitLoss: BigDecimal,
    val profitPercent: BigDecimal
)

object OfflinePortfolioMath {
    fun value(position: LocalPortfolioPosition): PortfolioValuation {
        val quantity = position.quantity.toBigDecimalOrNull()
            ?: throw IllegalArgumentException("Invalid quantity")
        val averageCost = position.averageCost.toBigDecimalOrNull()
            ?: throw IllegalArgumentException("Invalid average cost")
        val lastPrice = position.lastPrice.toBigDecimalOrNull()
            ?: throw IllegalArgumentException("Invalid last price")
        require(quantity > BigDecimal.ZERO && averageCost >= BigDecimal.ZERO && lastPrice >= BigDecimal.ZERO)
        val invested = quantity.multiply(averageCost)
        val marketValue = quantity.multiply(lastPrice)
        val pnl = marketValue.subtract(invested)
        val percent = if (invested.compareTo(BigDecimal.ZERO) == 0) {
            BigDecimal.ZERO
        } else {
            pnl.multiply(BigDecimal("100")).divide(invested, 4, RoundingMode.HALF_UP)
        }
        return PortfolioValuation(invested, marketValue, pnl, percent)
    }

    fun total(positions: List<LocalPortfolioPosition>): PortfolioValuation {
        val values = positions.map(::value)
        val invested = values.fold(BigDecimal.ZERO) { sum, item -> sum.add(item.invested) }
        val market = values.fold(BigDecimal.ZERO) { sum, item -> sum.add(item.marketValue) }
        val pnl = market.subtract(invested)
        val percent = if (invested.compareTo(BigDecimal.ZERO) == 0) BigDecimal.ZERO
        else pnl.multiply(BigDecimal("100")).divide(invested, 4, RoundingMode.HALF_UP)
        return PortfolioValuation(invested, market, pnl, percent)
    }
}

class LocalPortfolioDatabase(context: Context) :
    SQLiteOpenHelper(context, "ipo_hunter_portfolio.db", null, 1) {

    override fun onCreate(db: SQLiteDatabase) {
        db.execSQL(
            """
            CREATE TABLE positions (
                symbol TEXT PRIMARY KEY NOT NULL,
                quantity TEXT NOT NULL,
                average_cost TEXT NOT NULL,
                last_price TEXT NOT NULL,
                updated_at INTEGER NOT NULL
            )
            """.trimIndent()
        )
    }

    override fun onUpgrade(db: SQLiteDatabase, oldVersion: Int, newVersion: Int) = Unit

    fun save(position: LocalPortfolioPosition) {
        val symbol = position.symbol.trim().uppercase()
        require(symbol.isNotBlank())
        OfflinePortfolioMath.value(position)
        val values = ContentValues().apply {
            put("symbol", symbol)
            put("quantity", position.quantity)
            put("average_cost", position.averageCost)
            put("last_price", position.lastPrice)
            put("updated_at", System.currentTimeMillis())
        }
        writableDatabase.insertWithOnConflict("positions", null, values, SQLiteDatabase.CONFLICT_REPLACE)
    }

    fun all(): List<LocalPortfolioPosition> {
        val result = mutableListOf<LocalPortfolioPosition>()
        readableDatabase.query(
            "positions",
            arrayOf("symbol", "quantity", "average_cost", "last_price", "updated_at"),
            null, null, null, null, "symbol ASC"
        ).use { cursor ->
            while (cursor.moveToNext()) {
                result += LocalPortfolioPosition(
                    cursor.getString(0), cursor.getString(1), cursor.getString(2),
                    cursor.getString(3), cursor.getLong(4)
                )
            }
        }
        return result
    }

    fun delete(symbol: String): Int =
        writableDatabase.delete("positions", "symbol = ?", arrayOf(symbol.trim().uppercase()))

    fun isEmpty(): Boolean = all().isEmpty()

    fun clearAll() {
        writableDatabase.delete("positions", null, null)
    }

    fun exportBackupJson(): JSONObject {
        val array = JSONArray()
        all().forEach { position ->
            array.put(JSONObject()
                .put("symbol", position.symbol)
                .put("quantity", position.quantity)
                .put("averageCost", position.averageCost)
                .put("lastPrice", position.lastPrice)
                .put("updatedAt", position.updatedAt))
        }
        return JSONObject()
            .put("schemaVersion", PORTFOLIO_BACKUP_VERSION)
            .put("positions", array)
    }

    fun validateBackupJson(json: JSONObject): List<LocalPortfolioPosition> {
        require(json.optInt("schemaVersion", -1) == PORTFOLIO_BACKUP_VERSION) {
            "Unsupported portfolio backup version"
        }
        val array = json.optJSONArray("positions")
            ?: throw IllegalArgumentException("Portfolio positions are missing")
        require(array.length() <= MAX_PORTFOLIO_POSITIONS) { "Too many portfolio positions" }
        val parsed = (0 until array.length()).map { index ->
            val item = array.getJSONObject(index)
            val symbol = item.getString("symbol").trim().uppercase()
            val position = LocalPortfolioPosition(
                symbol = symbol,
                quantity = item.getString("quantity"),
                averageCost = item.getString("averageCost"),
                lastPrice = item.getString("lastPrice"),
                updatedAt = item.getLong("updatedAt")
            )
            require(symbol.isNotBlank() && symbol.length <= 32)
            require(position.updatedAt > 0)
            OfflinePortfolioMath.value(position)
            position
        }
        require(parsed.map { it.symbol }.toSet().size == parsed.size) {
            "Duplicate portfolio symbols"
        }
        return parsed
    }

    fun restoreBackupJson(json: JSONObject): Int {
        val parsed = validateBackupJson(json)
        val db = writableDatabase
        db.beginTransaction()
        try {
            val existing = db.rawQuery("SELECT COUNT(*) FROM positions", null).use {
                it.moveToFirst()
                it.getInt(0)
            }
            require(existing == 0) { "Portfolio restore requires an empty portfolio" }
            parsed.forEach { position ->
                val values = ContentValues().apply {
                    put("symbol", position.symbol)
                    put("quantity", position.quantity)
                    put("average_cost", position.averageCost)
                    put("last_price", position.lastPrice)
                    put("updated_at", position.updatedAt)
                }
                db.insertOrThrow("positions", null, values)
            }
            db.setTransactionSuccessful()
            return parsed.size
        } finally {
            db.endTransaction()
        }
    }

    companion object {
        private const val PORTFOLIO_BACKUP_VERSION = 1
        private const val MAX_PORTFOLIO_POSITIONS = 10_000
    }
}

@Composable
fun OfflinePortfolioScreen(database: LocalPortfolioDatabase) {
    var symbol by remember { mutableStateOf("") }
    var quantity by remember { mutableStateOf("") }
    var averageCost by remember { mutableStateOf("") }
    var lastPrice by remember { mutableStateOf("") }
    var refresh by remember { mutableIntStateOf(0) }
    var message by remember { mutableStateOf("") }
    val positions = remember(database, refresh) { database.all() }
    val total = runCatching { OfflinePortfolioMath.total(positions) }.getOrNull()

    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = androidx.compose.foundation.layout.PaddingValues(18.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        item {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("سبد دارایی آفلاین", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
                Text("مقادیر را دستی وارد کنید. قیمت‌ها زنده نیستند و فقط برآورد بر اساس آخرین قیمت ثبت‌شده توسط شما هستند.")
                OutlinedTextField(symbol, { symbol = it.trim().uppercase() }, label = { Text("نماد") }, modifier = Modifier.fillMaxWidth(), singleLine = true)
                PortfolioNumberField("تعداد سهم", quantity) { quantity = it }
                PortfolioNumberField("میانگین قیمت خرید هر سهم", averageCost) { averageCost = it }
                PortfolioNumberField("آخرین قیمت واردشده هر سهم", lastPrice) { lastPrice = it }
                Button(
                    onClick = {
                        try {
                            val position = LocalPortfolioPosition(
                                symbol, quantity, averageCost, lastPrice, System.currentTimeMillis()
                            )
                            require(symbol.isNotBlank())
                            OfflinePortfolioMath.value(position)
                            database.save(position)
                            symbol = ""; quantity = ""; averageCost = ""; lastPrice = ""
                            message = "موقعیت در پایگاه‌داده محلی ذخیره شد."
                            refresh++
                        } catch (_: Exception) {
                            message = "اطلاعات نامعتبر است؛ نماد و تعداد مثبت و قیمت‌ها را بررسی کنید."
                        }
                    },
                    modifier = Modifier.fillMaxWidth()
                ) { Text("ذخیره / به‌روزرسانی نماد") }
                if (message.isNotBlank()) Text(message, color = MaterialTheme.colorScheme.primary)
            }
        }
        if (total != null && positions.isNotEmpty()) {
            item {
                Card(modifier = Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text("خلاصه سبد", fontWeight = FontWeight.Bold)
                        Text("ارزش خرید: ${money(total.invested)}")
                        Text("ارزش برآوردی فعلی: ${money(total.marketValue)}")
                        Text("سود / زیان: ${money(total.profitLoss)}")
                        Text("بازده: ${total.profitPercent.setScale(2, RoundingMode.HALF_UP).toPlainString()}٪")
                    }
                }
            }
        }
        if (positions.isEmpty()) {
            item { Text("هنوز موقعیتی ثبت نشده است.") }
        }
        items(positions, key = { it.symbol }) { position ->
            val valuation = OfflinePortfolioMath.value(position)
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
                    Row(horizontalArrangement = Arrangement.SpaceBetween, modifier = Modifier.fillMaxWidth()) {
                        Text(position.symbol, fontWeight = FontWeight.Bold)
                        TextButton(onClick = { database.delete(position.symbol); refresh++ }) { Text("حذف") }
                    }
                    Text("تعداد: ${position.quantity} | میانگین خرید: ${position.averageCost}")
                    Text("قیمت ثبت‌شده: ${position.lastPrice}")
                    Text("ارزش: ${money(valuation.marketValue)}")
                    Text("سود / زیان: ${money(valuation.profitLoss)} (${valuation.profitPercent.setScale(2, RoundingMode.HALF_UP).toPlainString()}٪)")
                }
            }
        }
        item {
            Text(
                "این بخش ابزار ثبت و محاسبه است، نه توصیه خرید یا فروش. قیمت و تعداد باید توسط کاربر به‌روز شوند.",
                style = MaterialTheme.typography.bodySmall
            )
        }
    }
}

@Composable
private fun PortfolioNumberField(label: String, value: String, onChange: (String) -> Unit) {
    OutlinedTextField(
        value = value,
        onValueChange = { input ->
            onChange(input.map { digit ->
                when (digit) {
                    in '۰'..'۹' -> ('0'.code + digit.code - '۰'.code).toChar()
                    in '٠'..'٩' -> ('0'.code + digit.code - '٠'.code).toChar()
                    else -> digit
                }
            }.filter { it.isDigit() || it == '.' }.joinToString("")) },
        label = { Text(label) },
        modifier = Modifier.fillMaxWidth(),
        singleLine = true,
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal)
    )
}

private fun money(value: BigDecimal): String =
    value.setScale(0, RoundingMode.HALF_UP).toPlainString()
