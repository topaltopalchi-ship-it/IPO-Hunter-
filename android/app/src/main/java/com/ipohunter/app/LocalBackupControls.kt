package com.ipohunter.app

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.getValue
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import org.json.JSONObject
import java.io.InputStream

@Composable
fun LocalBackupControls(
    database: LocalOrderDatabase,
    portfolioDatabase: LocalPortfolioDatabase
) {
    val context = LocalContext.current
    var message by remember { mutableStateOf("پشتیبان شامل سفارش‌ها، تاریخچه ممیزی و سبد دارایی است.") }

    val exportLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.CreateDocument("application/json")
    ) { uri ->
        if (uri == null) {
            message = "ساخت فایل پشتیبان لغو شد."
        } else {
            message = try {
                val root = JSONObject()
                    .put("format", COMBINED_BACKUP_FORMAT)
                    .put("schemaVersion", COMBINED_BACKUP_VERSION)
                    .put("exportedAt", System.currentTimeMillis())
                    .put("orders", JSONObject(database.exportBackupJson()))
                    .put("portfolio", portfolioDatabase.exportBackupJson())
                context.contentResolver.openOutputStream(uri)?.bufferedWriter()?.use {
                    it.write(root.toString(2))
                } ?: throw IllegalStateException("Cannot write backup")
                "پشتیبان کامل سفارش‌ها و سبد دارایی ذخیره شد."
            } catch (_: Exception) {
                "ساخت پشتیبان ناموفق بود؛ فضای ذخیره‌سازی را بررسی کنید."
            }
        }
    }

    val importLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenDocument()
    ) { uri ->
        if (uri == null) {
            message = "بازیابی لغو شد."
        } else {
            message = try {
                val raw = context.contentResolver.openInputStream(uri)?.use { readBoundedBackup(it) }
                    ?: throw IllegalStateException("Cannot read backup")
                val root = JSONObject(raw)
                require(root.optString("format") == COMBINED_BACKUP_FORMAT) { "Invalid combined backup" }
                require(root.optInt("schemaVersion", -1) == COMBINED_BACKUP_VERSION) {
                    "Unsupported combined backup version"
                }
                val orders = root.optJSONObject("orders")
                    ?: throw IllegalArgumentException("Orders backup is missing")
                val portfolio = root.optJSONObject("portfolio")
                    ?: throw IllegalArgumentException("Portfolio backup is missing")
                // Validate portfolio fully before either database is changed.
                portfolioDatabase.validateBackupJson(portfolio)
                require(database.isEmpty() && portfolioDatabase.isEmpty()) {
                    "Restore requires both local databases to be empty"
                }
                try {
                    val restoredOrders = database.restoreBackupJson(orders.toString())
                    val restoredPositions = portfolioDatabase.restoreBackupJson(portfolio)
                    "بازیابی کامل شد: $restoredOrders پیش‌نویس سفارش و $restoredPositions موقعیت سبد."
                } catch (error: Exception) {
                    // Both stores were confirmed empty before import. Clear any partial
                    // cross-database result if the second transaction cannot complete.
                    database.clearAll()
                    portfolioDatabase.clearAll()
                    throw error
                }
            } catch (error: Exception) {
                val detail = error.message.orEmpty()
                when {
                    detail.contains("empty", ignoreCase = true) ->
                        "برای جلوگیری از ادغام یا جایگزینی، هر دو پایگاه‌داده باید خالی باشند."
                    detail.contains("version", ignoreCase = true) ->
                        "نسخه فایل پشتیبان پشتیبانی نمی‌شود."
                    else -> "فایل پشتیبان معتبر نیست یا بازیابی انجام نشد."
                }
            }
        }
    }

    Column(modifier = Modifier.fillMaxWidth().padding(vertical = 8.dp)) {
        Text("پشتیبان‌گیری و بازیابی کامل آفلاین", style = MaterialTheme.typography.titleMedium)
        Text("یک فایل JSON نسخه‌دار شامل سفارش‌ها، تمام رویدادهای ممیزی و سبد دارایی می‌سازد.")
        Button(
            onClick = { exportLauncher.launch("ipo-hunter-full-backup.json") },
            modifier = Modifier.fillMaxWidth()
        ) { Text("ساخت پشتیبان کامل") }
        Button(
            onClick = { importLauncher.launch(arrayOf("application/json", "text/*")) },
            modifier = Modifier.fillMaxWidth()
        ) { Text("بازیابی پشتیبان کامل") }
        Text(message, color = MaterialTheme.colorScheme.primary)
        Text(
            "بازیابی فقط وقتی انجام می‌شود که هر دو پایگاه‌داده محلی خالی باشند. هیچ اطلاعاتی روی سرور ارسال نمی‌شود.",
            style = MaterialTheme.typography.bodySmall
        )
    }
}

private fun readBoundedBackup(input: InputStream): String {
    val reader = input.reader()
    val result = StringBuilder()
    val buffer = CharArray(8192)
    while (true) {
        val count = reader.read(buffer)
        if (count < 0) break
        require(result.length + count <= MAX_COMBINED_BACKUP_CHARS) { "Backup file is too large" }
        result.append(buffer, 0, count)
    }
    return result.toString()
}

private const val COMBINED_BACKUP_FORMAT = "IPO_HUNTER_FULL_LOCAL_BACKUP"
private const val COMBINED_BACKUP_VERSION = 1
private const val MAX_COMBINED_BACKUP_CHARS = 5_000_000
