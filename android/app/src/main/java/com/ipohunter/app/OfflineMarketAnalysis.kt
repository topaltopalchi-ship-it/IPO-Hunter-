package com.ipohunter.app

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.weight
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import java.time.LocalDate
import java.time.temporal.ChronoUnit

private const val MARKET_CSV_FILE = "market_candles.csv"
private const val MAX_MARKET_CSV_CHARS = 20_000_000

data class DailyCandle(
    val symbol: String,
    val date: LocalDate,
    val open: Double,
    val high: Double,
    val low: Double,
    val close: Double,
    val volume: Long
)

enum class TechnicalSignal { BUY_WATCH, HOLD, SELL_REVIEW, INSUFFICIENT }

data class StockTechnicalResult(
    val symbol: String,
    val latestDate: LocalDate,
    val close: Double,
    val sma20: Double,
    val sma50: Double,
    val rsi14: Double,
    val macdHistogram: Double,
    val volumeRatio: Double,
    val score: Int,
    val signal: TechnicalSignal,
    val isStale: Boolean,
    val explanations: List<String>
)

object OfflineStockAnalyzer {
    fun parseCsv(csv: String): List<DailyCandle> {
        require(csv.length in 1..MAX_MARKET_CSV_CHARS) { "حجم فایل خالی یا بیش از حد مجاز است." }
        val lines = csv.lineSequence().map { it.trim() }.filter { it.isNotEmpty() }.toList()
        require(lines.size >= 2) { "فایل باید شامل عنوان ستون‌ها و حداقل یک ردیف باشد." }
        val header = splitCsvLine(lines.first().removePrefix("\uFEFF")).map { it.trim().lowercase() }
        val required = listOf("symbol", "date", "open", "high", "low", "close", "volume")
        val indexes = required.associateWith { name ->
            header.indexOf(name).also { require(it >= 0) { "ستون $name در فایل وجود ندارد." } }
        }
        require(lines.size <= 200_001) { "تعداد ردیف‌ها از سقف ۲۰۰ هزار بیشتر است." }
        val candles = lines.drop(1).mapIndexed { rowIndex, line ->
            val cells = splitCsvLine(line)
            fun cell(name: String) = cells.getOrNull(indexes.getValue(name))?.trim()
                ?.takeIf { it.isNotEmpty() }
                ?: throw IllegalArgumentException("مقدار ستون $name در ردیف ${rowIndex + 2} خالی است.")
            fun number(name: String): Double {
                val value = cell(name).replace(",", "").toDoubleOrNull()
                require(value != null && value.isFinite() && value > 0) {
                    "مقدار ستون $name در ردیف ${rowIndex + 2} نامعتبر است."
                }
                return value
            }
            val symbol = cell("symbol").uppercase()
            require(symbol.length <= 32) { "نماد در ردیف ${rowIndex + 2} بیش از حد طولانی است." }
            val date = try { LocalDate.parse(cell("date")) } catch (_: Exception) {
                throw IllegalArgumentException("تاریخ ردیف ${rowIndex + 2} باید به شکل YYYY-MM-DD باشد.")
            }
            val open = number("open")
            val high = number("high")
            val low = number("low")
            val close = number("close")
            val volumeText = cell("volume").replace(",", "")
            val volume = volumeText.toLongOrNull()
            require(volume != null && volume >= 0) { "حجم ردیف ${rowIndex + 2} نامعتبر است." }
            require(high >= maxOf(open, close, low) && low <= minOf(open, close, high)) {
                "دامنه قیمت در ردیف ${rowIndex + 2} ناسازگار است."
            }
            DailyCandle(symbol, date, open, high, low, close, volume)
        }
        require(candles.isNotEmpty()) { "هیچ داده قیمتی در فایل پیدا نشد." }
        val duplicateKeys = candles.groupBy { it.symbol to it.date }.any { it.value.size > 1 }
        require(!duplicateKeys) { "برای یک نماد، تاریخ تکراری وجود دارد." }
        return candles
    }

    fun analyze(candles: List<DailyCandle>, today: LocalDate = LocalDate.now()): List<StockTechnicalResult> {
        return candles.groupBy { it.symbol }.mapNotNull { (symbol, rows) ->
            val data = rows.sortedBy { it.date }
            if (data.size < 60) return@mapNotNull null
            val closes = data.map { it.close }
            val latest = data.last()
            val sma20 = closes.takeLast(20).average()
            val sma50 = closes.takeLast(50).average()
            val rsi = calculateRsi(closes, 14)
            val macd = calculateMacdHistogram(closes)
            val averageVolume = data.takeLast(20).map { it.volume.toDouble() }.average()
            val volumeRatio = if (averageVolume > 0) latest.volume / averageVolume else 0.0
            val explanations = mutableListOf<String>()
            var score = 0
            if (latest.close > sma20) { score++; explanations += "قیمت بالاتر از میانگین ۲۰روزه است." }
            if (sma20 > sma50) { score++; explanations += "میانگین ۲۰روزه بالاتر از ۵۰روزه است." }
            if (rsi in 50.0..68.0) { score++; explanations += "قدرت نسبی در محدوده مثبت و نه بیش‌خرید است." }
            if (macd > 0) { score++; explanations += "هیستوگرام MACD مثبت است." }
            if (volumeRatio >= 1.2) { score++; explanations += "حجم امروز حداقل ۱٫۲ برابر میانگین ۲۰روزه است." }
            val sellCondition = (latest.close < sma20 && sma20 < sma50) || (rsi >= 78 && macd < 0)
            val stale = ChronoUnit.DAYS.between(latest.date, today) > 3 || latest.date.isAfter(today)
            val signal = when {
                stale -> TechnicalSignal.INSUFFICIENT
                sellCondition -> TechnicalSignal.SELL_REVIEW
                score >= 4 -> TechnicalSignal.BUY_WATCH
                else -> TechnicalSignal.HOLD
            }
            if (stale) explanations += "داده آخرین روز معاملاتی قدیمی یا دارای تاریخ آینده است؛ سیگنال مسدود شد."
            if (data.size < 120) explanations += "تاریخچه کمتر از ۱۲۰ روز است؛ نتیجه با احتیاط بررسی شود."
            if (signal == TechnicalSignal.SELL_REVIEW) explanations += "شرایط ضعف روند یا واگرایی مومنتوم دیده شده؛ بازبینی انسانی لازم است."
            if (signal == TechnicalSignal.HOLD) explanations += "شرایط کافی برای برچسب پیگیری خرید یا هشدار فروش فراهم نیست."
            StockTechnicalResult(symbol, latest.date, latest.close, sma20, sma50, rsi, macd, volumeRatio, score, signal, stale, explanations)
        }.sortedWith(compareBy<StockTechnicalResult> { it.signal.ordinal }.thenByDescending { it.score })
    }

    private fun calculateRsi(closes: List<Double>, period: Int): Double {
        var gains = 0.0
        var losses = 0.0
        for (i in closes.size - period until closes.size) {
            val change = closes[i] - closes[i - 1]
            if (change > 0) gains += change else losses -= change
        }
        if (losses == 0.0) return 100.0
        val rs = (gains / period) / (losses / period)
        return 100.0 - (100.0 / (1.0 + rs))
    }

    private fun calculateMacdHistogram(closes: List<Double>): Double {
        fun ema(values: List<Double>, period: Int): List<Double> {
            val alpha = 2.0 / (period + 1.0)
            val result = mutableListOf<Double>()
            var current = values.first()
            values.forEachIndexed { index, value ->
                current = if (index == 0) value else alpha * value + (1 - alpha) * current
                result += current
            }
            return result
        }
        val fast = ema(closes, 12)
        val slow = ema(closes, 26)
        val macd = fast.indices.map { fast[it] - slow[it] }
        val signal = ema(macd, 9)
        return macd.last() - signal.last()
    }

    private fun splitCsvLine(line: String): List<String> {
        val result = mutableListOf<String>()
        val current = StringBuilder()
        var quoted = false
        var index = 0
        while (index < line.length) {
            val char = line[index]
            if (char == '"') {
                if (quoted && index + 1 < line.length && line[index + 1] == '"') {
                    current.append('"'); index++
                } else quoted = !quoted
            } else if (char == ',' && !quoted) {
                result += current.toString(); current.clear()
            } else current.append(char)
            index++
        }
        require(!quoted) { "ساختار نقل‌قول در فایل CSV ناقص است." }
        result += current.toString()
        return result
    }
}

@Composable
fun OfflineMarketAnalysisScreen() {
    val context = LocalContext.current
    var csv by remember(context) { mutableStateOf(runCatching { context.openFileInput(MARKET_CSV_FILE).bufferedReader(Charsets.UTF_8).use { it.readText() } }.getOrDefault("")) }
    var message by remember { mutableStateOf("برای تحلیل، فایل تاریخچه قیمت نمادها را وارد کنید.") }
    var results by remember(csv) {
        mutableStateOf(runCatching { if (csv.isBlank()) emptyList() else OfflineStockAnalyzer.analyze(OfflineStockAnalyzer.parseCsv(csv)) }.getOrElse { emptyList() })
    }
    val importLauncher = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri == null) {
            message = "ورود فایل لغو شد."
        } else {
            runCatching {
                val imported = context.contentResolver.openInputStream(uri)?.bufferedReader(Charsets.UTF_8)?.use { it.readText() }
                    ?: throw IllegalArgumentException("خواندن فایل ممکن نشد.")
                require(imported.length <= MAX_MARKET_CSV_CHARS) { "حجم فایل بیش از ۲۰ مگابایت است." }
                val parsed = OfflineStockAnalyzer.parseCsv(imported)
                csv = imported
                context.openFileOutput(MARKET_CSV_FILE, android.content.Context.MODE_PRIVATE).bufferedWriter(Charsets.UTF_8).use { it.write(imported) }
                results = OfflineStockAnalyzer.analyze(parsed)
                val symbols = parsed.map { it.symbol }.distinct().size
                message = "$symbols نماد و ${parsed.size} ردیف داده وارد شد؛ تحلیل روی گوشی انجام شد."
            }.onFailure { message = it.message ?: "فایل قابل پردازش نیست." }
        }
    }

    Column(modifier = Modifier.fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("موتور تحلیل تکنیکال آفلاین", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
        Text("تحلیل چندنمادی با داده‌ای که خودتان وارد می‌کنید؛ بدون اینترنت، API یا اتصال کارگزاری.")
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = { importLauncher.launch(arrayOf("text/*", "text/csv", "application/vnd.ms-excel")) }) {
                Text("ورود فایل CSV")
            }
            OutlinedButton(onClick = {
                csv = ""
                results = emptyList()
                context.deleteFile(MARKET_CSV_FILE)
                message = "داده‌های واردشده از حافظه برنامه پاک شد."
            }, enabled = csv.isNotBlank()) { Text("پاک‌کردن داده‌ها") }
        }
        Text(message, style = MaterialTheme.typography.bodySmall)
        Text("قالب CSV: symbol,date,open,high,low,close,volume — تاریخ YYYY-MM-DD و حداقل ۶۰ روز برای هر نماد.")
        Text("سیگنال‌ها: پیگیری خرید، نگهداری/انتظار، بازبینی فروش یا داده ناکافی. این‌ها خروجی قواعد تکنیکال‌اند، نه تضمین سود یا دستور معامله.")
        if (results.isEmpty()) {
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("هنوز تحلیل قابل ارائه‌ای وجود ندارد.", fontWeight = FontWeight.Bold)
                    Text("فایل CSV تاریخچه روزانه چند نماد را وارد کنید. برای هر نماد حداقل ۶۰ ردیف لازم است.")
                }
            }
        } else {
            Text("نتیجه تحلیل ${results.size} نماد", fontWeight = FontWeight.Bold)
            LazyColumn(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                items(results, key = { it.symbol }) { item ->
                    val (label, detail) = when (item.signal) {
                        TechnicalSignal.BUY_WATCH -> "پیگیری خرید" to "چند شرط روند و مومنتوم مثبت"
                        TechnicalSignal.HOLD -> "نگهداری / انتظار" to "شرایط کافی برای سیگنال قوی وجود ندارد"
                        TechnicalSignal.SELL_REVIEW -> "بازبینی فروش" to "ضعف روند یا مومنتوم؛ بررسی انسانی"
                        TechnicalSignal.INSUFFICIENT -> "داده ناکافی / قدیمی" to "سیگنال معاملاتی مسدود است"
                    }
                    Card(modifier = Modifier.fillMaxWidth(), colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant)) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Text("${item.symbol} — $label", fontWeight = FontWeight.Bold)
                            Text(detail)
                            Text("آخرین تاریخ: ${item.latestDate} | قیمت پایانی: ${formatMetric(item.close)}")
                            Text("SMA20: ${formatMetric(item.sma20)} | SMA50: ${formatMetric(item.sma50)}")
                            Text("RSI14: ${formatMetric(item.rsi14)} | MACD-H: ${formatMetric(item.macdHistogram)}")
                            Text("امتیاز شروط مثبت: ${item.score}/5 | نسبت حجم: ${formatMetric(item.volumeRatio)}")
                            item.explanations.forEach { Text("• $it", style = MaterialTheme.typography.bodySmall) }
                        }
                    }
                }
            }
        }
        Text("محدودیت: چون برنامه عمداً آفلاین است، بدون فایل قیمت به‌روز نمی‌تواند همه نمادهای بازار را اسکن کند یا قیمت لحظه‌ای و صف خرید/فروش را تشخیص دهد.", style = MaterialTheme.typography.bodySmall)
    }
}

private fun formatMetric(value: Double): String = String.format(java.util.Locale.US, "%.2f", value)
