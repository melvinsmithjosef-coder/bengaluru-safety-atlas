package app.safetyatlas

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier

class MainActivity : ComponentActivity() {
    private val vm: AtlasViewModel by viewModels()
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { AtlasTheme { Root(vm) } }
    }
}

@Composable
fun Root(vm: AtlasViewModel) {
    var tab by remember { mutableIntStateOf(0) }
    val tabs = listOf("Map", "Analytics", "Sources", "Settings")
    Scaffold(
        bottomBar = {
            NavigationBar(containerColor = MaterialTheme.colorScheme.surface) {
                tabs.forEachIndexed { i, t ->
                    NavigationBarItem(selected = tab == i, onClick = { tab = i }, label = { Text(t) }, icon = {})
                }
            }
        },
    ) { pad ->
        val m = Modifier.padding(pad)
        when (tab) {
            0 -> MapScreen(vm, m)
            1 -> AnalyticsScreen(vm, m)
            2 -> SourcesScreen(vm, m)
            else -> SettingsScreen(m)
        }
    }
}
