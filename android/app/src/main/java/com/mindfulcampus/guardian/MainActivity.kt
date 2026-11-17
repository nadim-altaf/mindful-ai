package com.mindfulcampus.guardian

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.OutlinedTextField
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

class MainActivity : ComponentActivity() {
    private val viewModel by viewModels<GuardianViewModel>()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { GuardianScreen(this, viewModel) }
        viewModel.refresh()
    }

    override fun onResume() {
        super.onResume()
        viewModel.refresh()
    }
}

@androidx.compose.runtime.Composable
private fun GuardianScreen(activity: MainActivity, viewModel: GuardianViewModel) {
    val state by viewModel.state.collectAsState()
    val context = LocalContext.current
    var email by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    MaterialTheme {
        LazyColumn(
            modifier = Modifier.fillMaxSize().padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            item {
                Text("Mindful Campus Guardian", style = MaterialTheme.typography.headlineMedium)
                Text("Your usage stays on this device unless you explicitly connect it to your consented wellbeing account.")
            }
            item {
                Card(Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text("Optional wellbeing connection", style = MaterialTheme.typography.titleLarge)
                        if (!state.isLoggedIn) {
                            OutlinedTextField(
                                value = email,
                                onValueChange = { email = it },
                                label = { Text("Student email") },
                                singleLine = true,
                                modifier = Modifier.fillMaxWidth()
                            )
                            OutlinedTextField(
                                value = password,
                                onValueChange = { password = it },
                                label = { Text("Password") },
                                singleLine = true,
                                modifier = Modifier.fillMaxWidth()
                            )
                            Button(
                                onClick = { viewModel.login(email, password) },
                                enabled = email.isNotBlank() && password.isNotBlank()
                            ) { Text("Connect account") }
                        } else {
                            Text(
                                if (state.consentActive == true) {
                                    "Connected with active consent. Only aggregate usage is uploaded."
                                } else {
                                    "Connected, but sync is paused until consent is active in the web platform."
                                }
                            )
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                Button(onClick = viewModel::syncNow, enabled = !state.syncing) {
                                    Text(if (state.syncing) "Syncing…" else "Sync now")
                                }
                                OutlinedButton(onClick = viewModel::logout) { Text("Disconnect") }
                            }
                            state.recommendations.forEach { recommendation ->
                                Text("${recommendation.title}: ${recommendation.message}", style = MaterialTheme.typography.bodySmall)
                            }
                        }
                    }
                }
            }
            item {
                Card(Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text("Permissions", style = MaterialTheme.typography.titleLarge)
                        Button(onClick = { activity.startActivity(viewModel.usageAccessIntent()) }) {
                            Text("Open Usage Access in Settings")
                        }
                        OutlinedButton(onClick = { activity.startActivity(viewModel.accessibilityIntent()) }) {
                            Text("Open Accessibility Settings")
                        }
                        Text("Android requires these permissions explicitly. Nothing is monitored before Usage Access is granted.")
                    }
                }
            }
            item {
                Text("Mode", style = MaterialTheme.typography.titleLarge)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    GuardianMode.values().filter { it != GuardianMode.OFF }.forEach { mode ->
                        FilterChip(
                            selected = state.mode == mode,
                            onClick = { viewModel.setMode(if (state.mode == mode) GuardianMode.OFF else mode) },
                            label = { Text(mode.name.lowercase().replaceFirstChar { it.uppercase() }) }
                        )
                    }
                }
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text("Strict mode blocks selected apps after their limit")
                    Switch(checked = state.strictMode, onCheckedChange = viewModel::setStrict)
                }
            }
            item {
                val usage = state.usage
                Text("Today", style = MaterialTheme.typography.titleLarge)
                Text(
                    usage?.let { "${it.totalMinutes} minutes total · ${it.socialMinutes} social/video minutes" }
                        ?: "Grant Usage Access to view today’s real app usage."
                )
                state.message?.let { Text(it, color = MaterialTheme.colorScheme.error) }
            }
            item { Text("Choose apps to limit", style = MaterialTheme.typography.titleLarge) }
            items(state.usage?.apps.orEmpty().take(20), key = { it.packageName }) { app ->
                var showLimitDialog by remember { mutableStateOf(false) }
                var limitText by remember { mutableStateOf(GuardianPreferences.limit(context, app.packageName).toString()) }
                Card(Modifier.fillMaxWidth()) {
                    Row(Modifier.fillMaxWidth().padding(12.dp), horizontalArrangement = Arrangement.SpaceBetween) {
                        Column(Modifier.weight(1f)) {
                            Text(app.label)
                            Text("${app.minutes} minutes · ${app.category.name.lowercase()}")
                            Text("Limit: ${limitText} minutes")
                            TextButton(onClick = { showLimitDialog = true }) { Text("Change limit") }
                        }
                        Switch(
                            checked = app.packageName in state.selectedPackages,
                            onCheckedChange = { viewModel.togglePackage(app.packageName) }
                        )
                    }
                }
                if (showLimitDialog) {
                    AlertDialog(
                        onDismissRequest = { showLimitDialog = false },
                        title = { Text("Daily limit for ${app.label}") },
                        text = {
                            OutlinedTextField(
                                value = limitText,
                                onValueChange = { limitText = it.filter(Char::isDigit).take(4) },
                                label = { Text("Minutes") }
                            )
                        },
                        confirmButton = {
                            TextButton(onClick = {
                                limitText.toIntOrNull()?.let { viewModel.setLimit(app.packageName, it) }
                                showLimitDialog = false
                            }) { Text("Save") }
                        },
                        dismissButton = {
                            TextButton(onClick = { showLimitDialog = false }) { Text("Cancel") }
                        }
                    )
                }
            }
            item {
                Spacer(Modifier.height(20.dp))
                Text("Restrictions are voluntary, reversible, and only apply when you enable Strict mode and the Android Accessibility service. Account connection is optional and requires active web consent.")
            }
        }
    }
}
