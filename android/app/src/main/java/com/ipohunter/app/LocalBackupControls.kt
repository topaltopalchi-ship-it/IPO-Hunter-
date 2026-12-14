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
import java.io.InputStream

@Composable
fun LocalBackupControls(database: LocalOrderDatabase) {
    val context = LocalContext.current
    var message by remember { mutableStateOf("پشتیبان شامل سفارش‌ها و تاریخچه تأییدهاست.") }

    val exportLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.CreateDocument("application/json")
    ) { uri ->
        if (uri == null) {
            message = "ساخت فایل پشتیبان لغو شد."
        } else {
            message = try {
                val json = database.exportBackupJson()
                context.contentResolver.openOutputStream(uri)?.bufferedWriter()?.use { it.write(json) }
                    ?: throw IllegalStateException("امکان نوشتن فایل وجود ندارد")
                "فایل پشتیبان با موفقیت ذخیره شد."
            } catch (_: Exception) {
                "ساخت فایل پشتیبان ناموفق بود؛ فضای ذخیره‌سازی و مجوز فایل را بررسی کنید."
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
                val json = context.contentResolver.openInputStream(uri)?.use { readBoundedBackup(it) }
                    ?: throw IllegalStateException("امکان خواندن فایل وجود ندارد")
                val restored = database.restoreBackupJson(json)
                "بازیابی موفق بود: $restored پیش‌نویس و تاریخچه مربوط به آن‌ها وارد شد."
            } catch (error: Exception) {
                error.message?.takeIf { it.contains("empty", ignoreCase = true) }
                    ?.let { "برای جلوگیری از ادغام ناخواسته، بازیابی فقط در پایگاه‌داده خالی انجام می‌شود." }
                    ?: "فایل پشتیبان معتبر نیست یا بازیابی انجام نشد."
            }
        }
    }

    Column(modifier = Modifier.fillMaxWidth().padding(vertical = 8.dp)) {
        Text("پشتیبان‌گیری و بازیابی آفلاین", style = MaterialTheme.typography.titleMedium)
        Text("فایل JSON شامل تمام پیش‌نویس‌ها و رویدادهای ممیزی است. فایل را در حافظه گوشی یا فضای ذخیره‌سازی شخصی خود نگه دارید.")
        Button(
            onClick = { exportLauncher.launch("ipo-hunter-backup.json") },
            modifier = Modifier.fillMaxWidth()
        ) { Text("ساخت فایل پشتیبان") }
        Button(
            onClick = { importLauncher.launch(arrayOf("application/json", "text/*")) },
            modifier = Modifier.fillMaxWidth()
        ) { Text("بازیابی از فایل پشتیبان") }
        Text(message, color = MaterialTheme.colorScheme.primary)
        Text(
            "هشدار: بازیابی فقط وقتی مجاز است که تاریخچه فعلی برنامه خالی باشد. این کار مانع جایگزینی یا ادغام ناخواسته اطلاعات می‌شود.",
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
        require(result.length + count <= 5_000_000) { "Backup file is too large" }
        result.append(buffer, 0, count)
    }
    return result.toString()
}
