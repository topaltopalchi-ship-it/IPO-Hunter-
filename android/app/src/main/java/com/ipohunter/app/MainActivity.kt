package com.ipohunter.app

import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import java.math.BigDecimal
import java.math.BigInteger
import java.math.RoundingMode
import java.net.HttpURLConnection
import java.net.URI
import java.net.URL
import org.json.JSONObject
import java.text.DateFormat
import java.util.Date
import java.util.Locale
import java.util.UUID

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                CompositionRtl {
                    IPOHunterApp()
                }
            }
        }
    }
}

@Composable
private fun CompositionRtl(content: @Composable () -> Unit) {
    androidx.compose.runtime.CompositionLocalProvider(
        LocalLayoutDirection provides LayoutDirection.Rtl,
        content = content
    )
}

private enum class AppTab(val title: String, val marker: String) {
    HOME("خانه", "⌂"),
    OFFERS("عرضه‌ها", "◈"),
    PLANNER("محاسبه خرید", "٪"),
    ORDERS("سفارش‌ها", "≡"),
    SETTINGS("تنظیمات", "⚙")
}

@Composable
private fun IPOHunterApp() {
    var selectedTab by remember { mutableIntStateOf(0) }
    var orderRefreshKey by remember { mutableIntStateOf(0) }
    val context = LocalContext.current
    val orderDatabase = remember(context) { LocalOrderDatabase(context) }

    Scaffold(
        bottomBar = {
            NavigationBar {
                AppTab.entries.forEachIndexed { index, tab ->
                    NavigationBarItem(
                        selected = selectedTab == index,
                        onClick = { selectedTab = index },
                        icon = { Text(tab.marker) },
                        label = { Text(tab.title) }
                    )
                }
            }
        }
    ) { innerPadding ->
        Surface(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding),
            color = MaterialTheme.colorScheme.background
        ) {
            when (AppTab.entries[selectedTab]) {
                AppTab.HOME -> HomeScreen()
                AppTab.OFFERS -> OffersScreen()
                AppTab.PLANNER -> OrderPlannerScreen(orderDatabase) { orderRefreshKey++ }
                AppTab.ORDERS -> OrdersScreen(orderDatabase, orderRefreshKey) { orderRefreshKey++ }
                AppTab.SETTINGS -> SettingsScreen()
            }
        }
    }
}

@Composable
private fun PageColumn(content: @Composable () -> Unit) {
    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(20.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp)
    ) {
        item { content() }
    }
}

@Composable
private fun HomeScreen() {
    PageColumn {
        Column(verticalArrangement = Arrangement.spacedBy(14.dp)) {
            Text(
                text = "IPO-Hunter",
                style = MaterialTheme.typography.headlineMedium,
                fontWeight = FontWeight.Bold
            )
            Text(
                text = "دستیار هوشمند عرضه‌های اولیه",
                style = MaterialTheme.typography.titleMedium
            )
            StatusCard()
            InfoCard(
                title = "موتور تحلیل",
                body = "هسته تحلیل عرضه، کنترل سرمایه و بررسی اعتبار داده‌ها در بخش موتور آماده است."
            )
            InfoCard(
                title = "مدیریت سفارش",
                body = "پیش‌نویس را می‌توانید روی گوشی تأیید و به وضعیت ARMED محلی ببرید؛ این وضعیت به معنی ارسال سفارش نیست."
            )
            InfoCard(
                title = "اتصال کارگزاری",
                body = "اتصال زنده به مفید هنوز فعال نیست و هیچ سفارش واقعی ارسال نمی‌شود."
            )
        }
    }
}

@Composable
private fun StatusCard() {
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.secondaryContainer
        )
    ) {
        Column(
            modifier = Modifier.padding(18.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Text("وضعیت نسخه", fontWeight = FontWeight.Bold)
            Text("نسخه آزمایشی رابط کاربری")
            Text("داده زنده و حساب کارگزاری متصل نیست.")
        }
    }
}

@Composable
private fun InfoCard(title: String, body: String) {
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(
            modifier = Modifier.padding(18.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Text(title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
            Text(body, style = MaterialTheme.typography.bodyMedium)
        }
    }
}

@Composable
private fun OffersScreen() {
    PageColumn {
        Column(verticalArrangement = Arrangement.spacedBy(14.dp)) {
            Text("عرضه‌های اولیه", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
            InfoCard(
                title = "هنوز داده‌ای وارد نشده است",
                body = "اطلاعات عرضه باید از منبع معتبر دریافت و قبل از استفاده بررسی شود."
            )
        }
    }
}

@Composable
private fun OrderPlannerScreen(database: LocalOrderDatabase, onDraftSaved: () -> Unit) {
    var symbol by remember { mutableStateOf("") }
    var budget by remember { mutableStateOf("") }
    var buyingPower by remember { mutableStateOf("") }
    var saveMessage by remember { mutableStateOf("") }
    var sharePrice by remember { mutableStateOf("") }
    var maximumQuantity by remember { mutableStateOf("") }
    var minimumQuantity by remember { mutableStateOf("1") }
    var currency by remember { mutableStateOf("ریال") }

    val budgetValue = budget.toBigDecimalOrNull()
    val buyingPowerValue = buyingPower.toBigDecimalOrNull()
    val priceValue = sharePrice.toBigDecimalOrNull()
    val maxValue = maximumQuantity.toBigIntegerOrNull()
    val minValue = minimumQuantity.toBigIntegerOrNull()

    val invalidInput = listOf(budgetValue, buyingPowerValue, priceValue).any { it == null || it <= BigDecimal.ZERO } ||
        maxValue == null || maxValue <= BigInteger.ZERO ||
        minValue == null || minValue < BigInteger.ZERO ||
        (maxValue != null && minValue != null && minValue > maxValue)

    val affordableQuantity = if (!invalidInput) {
        val available = minOf(budgetValue!!, buyingPowerValue!!)
        available.divideToIntegralValue(priceValue!!).toBigInteger()
            .min(maxValue!!)
    } else {
        BigInteger.ZERO
    }
    val meetsMinimum = !invalidInput && affordableQuantity >= minValue!!
    val estimatedAmount = if (meetsMinimum) {
        priceValue!!.multiply(BigDecimal(affordableQuantity))
    } else {
        BigDecimal.ZERO
    }

    PageColumn {
        Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Text(
                "محاسبه مقدار خرید",
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.Bold
            )
            Text(
                "این ابزار فقط مقدار قابل خرید را بر اساس اعداد واردشده محاسبه می‌کند؛ قیمت و سقف عرضه باید از منبع معتبر تأیید شوند."
            )

            Text("واحد پول", fontWeight = FontWeight.SemiBold)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                FilterChip(
                    selected = currency == "ریال",
                    onClick = { currency = "ریال" },
                    label = { Text("ریال") }
                )
                FilterChip(
                    selected = currency == "تومان",
                    onClick = { currency = "تومان" },
                    label = { Text("تومان") }
                )
            }

            OutlinedTextField(
                value = symbol,
                onValueChange = { symbol = it.trim().uppercase() },
                label = { Text("نماد عرضه") },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true
            )
            NumericField("بودجه اختصاص‌یافته ($currency)", budget) { budget = it }
            NumericField("قدرت خرید فعلی ($currency)", buyingPower) { buyingPower = it }
            NumericField("قیمت هر سهم ($currency)", sharePrice) { sharePrice = it }
            NumericField("حداکثر تعداد مجاز سهم", maximumQuantity) { maximumQuantity = it }
            NumericField("حداقل تعداد سفارش", minimumQuantity) { minimumQuantity = it }

            if (invalidInput) {
                InfoCard(
                    title = "اطلاعات ناقص یا نامعتبر",
                    body = "همه مبالغ و قیمت باید عدد مثبت باشند؛ حداکثر تعداد باید مثبت و حداقل تعداد نباید از حداکثر بیشتر باشد."
                )
            } else if (!meetsMinimum) {
                InfoCard(
                    title = "بودجه کافی نیست",
                    body = "با بودجه و قدرت خرید فعلی، تعداد قابل خرید به حداقل تعداد سفارش نمی‌رسد."
                )
            } else {
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    colors = CardDefaults.cardColors(
                        containerColor = MaterialTheme.colorScheme.secondaryContainer
                    )
                ) {
                    Column(
                        modifier = Modifier.padding(18.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        Text("نتیجه محاسبه", fontWeight = FontWeight.Bold)
                        Text(
                            "تعداد قابل خرید: ${affordableQuantity}",
                            style = MaterialTheme.typography.titleLarge,
                            fontWeight = FontWeight.Bold
                        )
                        Text("مبلغ تقریبی سفارش: ${estimatedAmount.setScale(0, RoundingMode.DOWN).toPlainString()} $currency")
                        Text("مبنای محاسبه: کمترینِ بودجه و قدرت خرید، با رعایت سقف تعداد عرضه.")
                    }
                }
            }

            Button(
                onClick = {
                    try {
                        database.saveDraft(
                            LocalOrderDraft(
                                id = UUID.randomUUID().toString(),
                                symbol = symbol,
                                currency = currency,
                                budget = budget,
                                buyingPower = buyingPower,
                                limitPrice = sharePrice,
                                quantity = affordableQuantity.toString(),
                                estimatedAmount = estimatedAmount.setScale(0, RoundingMode.DOWN).toPlainString(),
                                createdAt = System.currentTimeMillis(),
                                status = "LOCAL_DRAFT"
                            )
                        )
                        saveMessage = "پیش‌نویس روی همین گوشی ذخیره شد."
                        onDraftSaved()
                    } catch (error: Exception) {
                        saveMessage = "ذخیره پیش‌نویس انجام نشد؛ دوباره تلاش کنید."
                    }
                },
                enabled = meetsMinimum && symbol.isNotBlank(),
                modifier = Modifier.fillMaxWidth()
            ) {
                Text("ذخیره پیش‌نویس روی گوشی")
            }
            if (saveMessage.isNotBlank()) {
                Text(saveMessage, color = MaterialTheme.colorScheme.primary)
            }

            InfoCard(
                title = "محدودیت ایمنی",
                body = "این صفحه فقط پیش‌نویس را در حافظه خصوصی برنامه ذخیره می‌کند. هیچ سفارش واقعی یا ارتباطی با کارگزاری انجام نمی‌شود."
            )
        }
    }
}

@Composable
private fun NumericField(label: String, value: String, onValueChange: (String) -> Unit) {
    OutlinedTextField(
        value = value,
        onValueChange = { input ->
            onValueChange(input.map { digit ->
                when (digit) {
                    in '۰'..'۹' -> ('0'.code + digit.code - '۰'.code).toChar()
                    in '٠'..'٩' -> ('0'.code + digit.code - '٠'.code).toChar()
                    else -> digit
                }
            }.filter { it.isDigit() }.joinToString(""))
        },
        label = { Text(label) },
        modifier = Modifier.fillMaxWidth(),
        singleLine = true,
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number)
    )
}

@Composable
private fun OrdersScreen(
    database: LocalOrderDatabase,
    refreshKey: Int,
    onDraftDeleted: () -> Unit
) {
    val drafts = remember(database, refreshKey) { database.getRecentDrafts(limit = 500) }
    val context = LocalContext.current
    var pendingDeleteId by remember { mutableStateOf<String?>(null) }
    var pendingArmId by remember { mutableStateOf<String?>(null) }
    var lifecycleMessage by remember { mutableStateOf("") }

    if (pendingArmId != null) {
        AlertDialog(
            onDismissRequest = { pendingArmId = null },
            title = { Text("تأیید و آماده‌سازی خرید") },
            text = {
                Text(
                    "با تأیید شما، پیش‌نویس فقط روی همین گوشی به وضعیت ARMED می‌رود. " +
                        "این کار سفارش را به سرور یا کارگزاری ارسال نمی‌کند."
                )
            },
            confirmButton = {
                TextButton(
                    onClick = {
                        val id = pendingArmId
                        val armed = id != null && database.approveAndArm(id)
                        pendingArmId = null
                        lifecycleMessage = if (armed) {
                            "تأیید ثبت شد؛ سفارش فقط به‌صورت محلی ARMED است و ارسال نشده است."
                        } else {
                            "این پیش‌نویس قبلاً تغییر کرده یا قابل آماده‌سازی نیست."
                        }
                        onDraftDeleted()
                    }
                ) { Text("تأیید و آماده‌سازی") }
            },
            dismissButton = {
                TextButton(onClick = { pendingArmId = null }) { Text("انصراف") }
            }
        )
    }

    if (pendingDeleteId != null) {
        AlertDialog(
            onDismissRequest = { pendingDeleteId = null },
            title = { Text("حذف پیش‌نویس") },
            text = { Text("این پیش‌نویس از حافظه همین گوشی حذف شود؟") },
            confirmButton = {
                TextButton(
                    onClick = {
                        val id = pendingDeleteId
                        if (id != null) {
                            database.deleteDraft(id)
                            pendingDeleteId = null
                            onDraftDeleted()
                        }
                    }
                ) { Text("حذف") }
            },
            dismissButton = {
                TextButton(onClick = { pendingDeleteId = null }) { Text("انصراف") }
            }
        )
    }

    PageColumn {
        Column(verticalArrangement = Arrangement.spacedBy(14.dp)) {
            Text("سفارش‌ها", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
            Text("پیش‌نویس‌ها و وضعیت آماده‌سازی محلی؛ بدون ارسال به کارگزاری")
            if (lifecycleMessage.isNotBlank()) {
                InfoCard(title = "نتیجه عملیات", body = lifecycleMessage)
            }
            if (drafts.isNotEmpty()) {
                Button(
                    onClick = { shareDrafts(context, drafts) },
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text("خروجی CSV و اشتراک‌گذاری")
                }
            }
            if (drafts.isEmpty()) {
                InfoCard(
                    title = "فهرست پیش‌نویس‌ها خالی است",
                    body = "از بخش محاسبه خرید می‌توانید یک پیش‌نویس محلی ایجاد کنید."
                )
            } else {
                drafts.forEach { draft ->
                    Card(modifier = Modifier.fillMaxWidth()) {
                        Column(
                            modifier = Modifier.padding(18.dp),
                            verticalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            Text(
                                "${draft.symbol} · ${draft.quantity} سهم",
                                style = MaterialTheme.typography.titleMedium,
                                fontWeight = FontWeight.Bold
                            )
                            Text("قیمت: ${draft.limitPrice} ${draft.currency}")
                            Text("مبلغ: ${draft.estimatedAmount} ${draft.currency}")
                            Text(
                                "زمان ثبت: " + DateFormat.getDateTimeInstance(
                                    DateFormat.SHORT,
                                    DateFormat.SHORT,
                                    Locale.getDefault()
                                ).format(Date(draft.createdAt))
                            )
                            when (draft.status) {
                                LocalOrderDatabase.STATUS_LOCAL_DRAFT ->
                                    Text("وضعیت: پیش‌نویس محلی (DRAFT)")
                                LocalOrderDatabase.STATUS_LOCAL_APPROVED ->
                                    Text("وضعیت: تأییدشده محلی (APPROVED)")
                                LocalOrderDatabase.STATUS_LOCAL_ARMED ->
                                    Text(
                                        "وضعیت: آماده محلی (ARMED) — ارسال نشده",
                                        color = MaterialTheme.colorScheme.primary,
                                        fontWeight = FontWeight.Bold
                                    )
                                else -> Text("وضعیت محلی: ${draft.status}")
                            }
                            if (draft.status == LocalOrderDatabase.STATUS_LOCAL_DRAFT) {
                                Button(
                                    onClick = { pendingArmId = draft.id },
                                    modifier = Modifier.fillMaxWidth()
                                ) {
                                    Text("تأیید خرید و آماده‌سازی")
                                }
                            }
                            Button(
                                onClick = { pendingDeleteId = draft.id },
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Text("حذف پیش‌نویس")
                            }
                        }
                    }
                }
            }
            InfoCard(
                title = "مرز ایمنی",
                body = "وضعیت ARMED فقط در حافظه همین گوشی ثبت می‌شود. هیچ داده‌ای به مفید یا سرور ارسال نمی‌شود و هیچ سفارش واقعی ثبت نشده است."
            )
        }
    }
}

private fun shareDrafts(context: Context, drafts: List<LocalOrderDraft>) {
    val header = listOf(
        "نماد", "واحد پول", "بودجه", "قدرت خرید", "قیمت", "تعداد",
        "مبلغ تخمینی", "زمان ثبت (UTC)", "وضعیت"
    ).joinToString(",") { csvCell(it) }
    val rows = drafts.map { draft ->
        listOf(
            draft.symbol,
            draft.currency,
            draft.budget,
            draft.buyingPower,
            draft.limitPrice,
            draft.quantity,
            draft.estimatedAmount,
            Date(draft.createdAt).toInstant().toString(),
            draft.status
        ).joinToString(",") { csvCell(it) }
    }
    val csv = "\uFEFF" + (listOf(header) + rows).joinToString("\n")
    val sendIntent = Intent(Intent.ACTION_SEND).apply {
        type = "text/csv"
        putExtra(Intent.EXTRA_SUBJECT, "IPO-Hunter - پیش‌نویس سفارش‌ها")
        putExtra(Intent.EXTRA_TEXT, csv)
    }
    context.startActivity(
        Intent.createChooser(sendIntent, "اشتراک‌گذاری پیش‌نویس‌ها")
    )
}

private fun csvCell(value: String): String {
    val safeValue = if (
        value.startsWith("=") || value.startsWith("+") ||
        value.startsWith("-") || value.startsWith("@")
    ) {
        "'$value"
    } else {
        value
    }
    return "\"" + safeValue.replace("\"", "\"\"") + "\""
}

private const val SERVER_PREFS_NAME = "ipo_hunter_server_settings"
private const val SERVER_BASE_URL_KEY = "base_url"

@Composable
private fun SettingsScreen() {
    val context = LocalContext.current
    val preferences = remember(context) {
        context.getSharedPreferences(SERVER_PREFS_NAME, Context.MODE_PRIVATE)
    }
    var serverUrl by remember {
        mutableStateOf(preferences.getString(SERVER_BASE_URL_KEY, "") ?: "")
    }
    var connectionMessage by remember { mutableStateOf("هنوز اتصال سرور آزمایش نشده است.") }
    var isTesting by remember { mutableStateOf(false) }

    PageColumn {
        Column(verticalArrangement = Arrangement.spacedBy(14.dp)) {
            Text("تنظیمات", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
            Text("نشانی سرور آزمایشی", fontWeight = FontWeight.SemiBold)
            OutlinedTextField(
                value = serverUrl,
                onValueChange = { serverUrl = it.trim() },
                label = { Text("نشانی پایه HTTPS سرور") },
                placeholder = { Text("https://api.example.com") },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri)
            )
            Button(
                onClick = {
                    val normalized = normalizeServerBaseUrl(serverUrl)
                    if (normalized == null) {
                        connectionMessage = "نشانی نامعتبر است؛ فقط HTTPS معتبر پذیرفته می‌شود."
                    } else {
                        serverUrl = normalized
                        preferences.edit().putString(SERVER_BASE_URL_KEY, normalized).apply()
                        connectionMessage = "نشانی سرور روی گوشی ذخیره شد."
                    }
                },
                modifier = Modifier.fillMaxWidth()
            ) {
                Text("ذخیره نشانی سرور")
            }
            Button(
                onClick = {
                    val normalized = normalizeServerBaseUrl(serverUrl)
                    if (normalized == null) {
                        connectionMessage = "ابتدا یک نشانی HTTPS معتبر وارد کنید."
                    } else {
                        preferences.edit().putString(SERVER_BASE_URL_KEY, normalized).apply()
                        serverUrl = normalized
                        isTesting = true
                        connectionMessage = "در حال بررسی پاسخ سرور..."
                        Thread {
                            val result = checkServerHealth(normalized)
                            Handler(Looper.getMainLooper()).post {
                                connectionMessage = result
                                isTesting = false
                            }
                        }.start()
                    }
                },
                enabled = !isTesting && normalizeServerBaseUrl(serverUrl) != null,
                modifier = Modifier.fillMaxWidth()
            ) {
                Text(if (isTesting) "در حال بررسی..." else "آزمایش اتصال سرور")
            }
            Text(connectionMessage, color = MaterialTheme.colorScheme.primary)
            InfoCard(
                title = "محدودیت امنیتی این مرحله",
                body = "برنامه فقط نشانی HTTPS را ذخیره می‌کند و endpoint عمومی سلامت سرور را می‌خواند. هیچ کلید API یا رمز عبوری در APK ذخیره یا ارسال نمی‌شود و این آزمایش سفارش واقعی ارسال نمی‌کند."
            )
            InfoCard(
                title = "امنیت حساب",
                body = "کلیدهای دسترسی نباید داخل فایل APK قرار بگیرند. احراز هویت کاربر و نگهداری امن اعتبارنامه‌ها در مرحله جداگانه پیاده‌سازی خواهد شد."
            )
            InfoCard(
                title = "نسخه برنامه",
                body = "0.1.0 — نسخه آزمایشی"
            )
        }
    }
}

private fun normalizeServerBaseUrl(value: String): String? {
    return try {
        val uri = URI(value.trim())
        if (!uri.scheme.equals("https", ignoreCase = true) ||
            uri.host.isNullOrBlank() ||
            uri.rawUserInfo != null ||
            uri.rawQuery != null ||
            uri.rawFragment != null
        ) {
            null
        } else {
            uri.toASCIIString().trimEnd('/')
        }
    } catch (_: Exception) {
        null
    }
}

private fun checkServerHealth(baseUrl: String): String {
    var connection: HttpURLConnection? = null
    return try {
        connection = URL("$baseUrl/health").openConnection() as HttpURLConnection
        connection.requestMethod = "GET"
        connection.connectTimeout = 5_000
        connection.readTimeout = 5_000
        connection.instanceFollowRedirects = false
        connection.setRequestProperty("Accept", "application/json")
        val responseCode = connection.responseCode
        if (responseCode != HttpURLConnection.HTTP_OK) {
            "پاسخ سرور معتبر نیست (HTTP $responseCode)."
        } else {
            val body = connection.inputStream.bufferedReader().use { it.readText() }
            val brokerStatus = JSONObject(body).optString("broker_connection")
            if (brokerStatus == "disabled") {
                "اتصال برقرار شد؛ وضعیت سرور سالم است و ارسال سفارش زنده غیرفعال است."
            } else {
                "پاسخ سرور با سیاست ایمنی مورد انتظار مطابقت ندارد."
            }
        }
    } catch (_: Exception) {
        "اتصال برقرار نشد؛ نشانی، اینترنت، گواهی TLS و وضعیت سرور را بررسی کنید."
    } finally {
        connection?.disconnect()
    }
}
