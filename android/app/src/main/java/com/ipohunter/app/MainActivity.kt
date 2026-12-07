package com.ipohunter.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp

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
    ORDERS("سفارش‌ها", "≡"),
    SETTINGS("تنظیمات", "⚙")
}

@Composable
private fun IPOHunterApp() {
    var selectedTab by remember { mutableIntStateOf(0) }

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
                AppTab.ORDERS -> OrdersScreen()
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
                body = "هسته تحلیل و کنترل سرمایه آماده اتصال به اپلیکیشن است."
            )
            InfoCard(
                title = "مدیریت سفارش",
                body = "در این نسخه فقط پیش‌نویس و وضعیت آزمایشی نمایش داده می‌شود."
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
            Text("نمونه اولیه رابط کاربری")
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
                body = "در مرحله بعد، دریافت و بررسی اطلاعات رسمی عرضه اولیه به این صفحه متصل می‌شود."
            )
            Button(onClick = { }) {
                Text("ورود اطلاعات عرضه — به‌زودی")
            }
        }
    }
}

@Composable
private fun OrdersScreen() {
    PageColumn {
        Column(verticalArrangement = Arrangement.spacedBy(14.dp)) {
            Text("سفارش‌ها", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
            InfoCard(
                title = "فهرست سفارش‌ها خالی است",
                body = "پیش‌نویس‌های معتبر پس از اتصال امن به سرور در این قسمت نمایش داده خواهند شد."
            )
        }
    }
}

@Composable
private fun SettingsScreen() {
    PageColumn {
        Column(verticalArrangement = Arrangement.spacedBy(14.dp)) {
            Text("تنظیمات", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
            InfoCard(
                title = "امنیت حساب",
                body = "کلید مشترک سرور نباید داخل فایل APK قرار بگیرد. اتصال واقعی پس از طراحی ورود امن کاربران فعال خواهد شد."
            )
            InfoCard(
                title = "نسخه برنامه",
                body = "0.1.0 — رابط اولیه"
            )
        }
    }
}
