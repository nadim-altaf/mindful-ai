package com.mindfulai.studentwellbeing.presentation.consent

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.HealthAndSafety
import androidx.compose.material.icons.outlined.Shield
import androidx.compose.material3.Checkbox
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.foundation.selection.toggleable
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import com.mindfulai.studentwellbeing.domain.model.ConsentPurpose
import com.mindfulai.studentwellbeing.presentation.common.MindfulBadge
import com.mindfulai.studentwellbeing.presentation.common.MindfulButton
import com.mindfulai.studentwellbeing.presentation.common.MindfulCard
import com.mindfulai.studentwellbeing.presentation.common.MindfulOutlinedButton
import com.mindfulai.studentwellbeing.presentation.common.MindfulTopBar
import com.mindfulai.studentwellbeing.presentation.theme.Spacing

@Composable
fun ConsentScreen(
    onConsentComplete: () -> Unit,
    viewModel: ConsentViewModel = hiltViewModel()
) {
    val state by viewModel.uiState.collectAsState()
    val purposes = ConsentPurpose.values().toList()

    Scaffold(
        topBar = {
            MindfulTopBar(
                title = "Privacy choices",
                actions = {
                    MindfulBadge(
                        text = "Your choice",
                        containerColor = MaterialTheme.colorScheme.primaryContainer,
                        contentColor = MaterialTheme.colorScheme.primary
                    )
                    Spacer(modifier = Modifier.padding(horizontal = Spacing.s))
                }
            )
        }
    ) { padding ->
        LazyColumn(
            modifier = Modifier.fillMaxSize().padding(padding).background(MaterialTheme.colorScheme.background).padding(horizontal = Spacing.m),
            verticalArrangement = Arrangement.spacedBy(Spacing.m)
        ) {
            item {
                Column(verticalArrangement = Arrangement.spacedBy(Spacing.s)) {
                    Text("Choose each optional cloud purpose", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
                    Text(
                        "Each choice is independent and voluntary. Declining any or all choices does not block your account or basic local features. You can change these settings later in Profile.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }
            items(purposes, key = { it.wireValue }) { purpose ->
                val checked = state.choices[purpose] == true
                MindfulCard(containerColor = MaterialTheme.colorScheme.surface, borderColor = MaterialTheme.colorScheme.outline) {
                    Column(
                        modifier = Modifier.fillMaxWidth().toggleable(
                            value = checked,
                            enabled = !state.isLoading,
                            role = Role.Checkbox,
                            onValueChange = { viewModel.setChoice(purpose, it) }
                        ).padding(Spacing.m),
                        verticalArrangement = Arrangement.spacedBy(Spacing.xs)
                    ) {
                        androidx.compose.foundation.layout.Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
                            Checkbox(checked = checked, onCheckedChange = null, enabled = !state.isLoading)
                            Text(purpose.title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                        }
                        Text(purpose.explanation, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }
            item {
                MindfulCard(containerColor = MaterialTheme.colorScheme.surfaceVariant, borderColor = MaterialTheme.colorScheme.outline) {
                    Column(modifier = Modifier.padding(Spacing.m), verticalArrangement = Arrangement.spacedBy(Spacing.xs)) {
                        Text("What is not collected", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                        Text("The app does not collect private messages, passwords, keystrokes, contact lists, or private browsing content. Usage Access and Accessibility permissions are separate Android permissions and remain optional.", style = MaterialTheme.typography.bodySmall)
                        Text("MINDFUL AI is a non-diagnostic wellbeing decision-support tool. These choices do not authorize automated outreach or app blocking based on wellbeing predictions.", style = MaterialTheme.typography.bodySmall)
                    }
                }
            }
            if (state.errorMessage != null) {
                item { Text(state.errorMessage!!, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall) }
            }
            item {
                Column(verticalArrangement = Arrangement.spacedBy(Spacing.s)) {
                    MindfulButton(
                        text = "Continue with selected choices",
                        onClick = { viewModel.continueWithSelectedChoices(onConsentComplete) },
                        isLoading = state.isLoading
                    )
                    MindfulOutlinedButton(
                        text = "Accept all",
                        onClick = { viewModel.acceptAll(onConsentComplete) },
                        enabled = !state.isLoading
                    )
                    MindfulOutlinedButton(
                        text = "Decline all",
                        onClick = { viewModel.declineAll(onConsentComplete) },
                        enabled = !state.isLoading
                    )
                    if (state.errorMessage != null) {
                        MindfulOutlinedButton(
                            text = "Continue with cloud purposes off on this device",
                            onClick = { viewModel.continueLocally(onConsentComplete) },
                            enabled = !state.isLoading
                        )
                    }
                }
                Spacer(modifier = Modifier.height(Spacing.l))
            }
        }
    }
}
