package com.mindfulai.studentwellbeing.presentation.profile

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ExitToApp
import androidx.compose.material.icons.outlined.AccountCircle
import androidx.compose.material.icons.outlined.Lock
import androidx.compose.material.icons.outlined.Security
import androidx.compose.material.icons.outlined.Storage
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.hilt.navigation.compose.hiltViewModel
import com.mindfulai.studentwellbeing.BuildConfig
import com.mindfulai.studentwellbeing.domain.model.ConsentPurpose
import com.mindfulai.studentwellbeing.presentation.common.MindfulBadge
import com.mindfulai.studentwellbeing.presentation.common.MindfulButton
import com.mindfulai.studentwellbeing.presentation.common.MindfulCard
import com.mindfulai.studentwellbeing.presentation.common.MindfulOutlinedButton
import com.mindfulai.studentwellbeing.presentation.common.MindfulTopBar
import com.mindfulai.studentwellbeing.presentation.theme.Spacing

@Composable
fun ProfileScreen(
    onLogout: () -> Unit,
    onRequestConsent: () -> Unit,
    viewModel: ProfileViewModel = hiltViewModel()
) {
    val state by viewModel.uiState.collectAsState()
    val privacyStatus = state.privacyStatus
    var showDeleteConfirmation by remember { mutableStateOf(false) }

    LaunchedEffect(state.localDeletionCleanupIncomplete) {
        if (state.localDeletionCleanupIncomplete) showDeleteConfirmation = false
    }

    Scaffold(
        topBar = {
            MindfulTopBar(title = "Account & Settings")
        }
    ) { padding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .background(MaterialTheme.colorScheme.background)
                .padding(horizontal = Spacing.m),
            verticalArrangement = Arrangement.spacedBy(Spacing.m)
        ) {
            item {
                Spacer(modifier = Modifier.height(Spacing.xs))
                StudentIdentityCard(
                    email = state.email ?: "student@campus.edu",
                    role = state.role ?: "student"
                )
            }

            // Privacy & Consent Controls Card
            item {
                MindfulCard(containerColor = MaterialTheme.colorScheme.surface) {
                    Column(modifier = Modifier.padding(Spacing.m)) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Text(
                                text = "Privacy & Consent",
                                style = MaterialTheme.typography.titleSmall,
                                fontWeight = FontWeight.Bold
                            )
                            MindfulBadge(
                                text = when {
                                    state.isWithdrawalPending -> "Updating"
                                    privacyStatus == null -> "Status unavailable"
                                    privacyStatus.purposes.values.any { it.granted } -> "Choices saved"
                                    else -> "All optional choices off"
                                },
                                containerColor = if (privacyStatus?.purposes?.values?.any { it.granted } == true && state.isConsentGrantedLocally)
                                    MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surfaceVariant,
                                contentColor = if (privacyStatus?.purposes?.values?.any { it.granted } == true && state.isConsentGrantedLocally)
                                    MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }

                        Spacer(modifier = Modifier.height(Spacing.s))

                        Text(
                            text = "Each optional purpose is independent. Companion messages are sent to the backend only when that purpose is active. Local-only account access remains available without optional choices.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )

                        if (state.withdrawalError != null) {
                            Spacer(modifier = Modifier.height(Spacing.xs))
                            Text(
                                text = state.withdrawalError!!,
                                color = MaterialTheme.colorScheme.error,
                                style = MaterialTheme.typography.bodySmall
                            )
                            state.pendingPurpose?.let { purpose ->
                                MindfulOutlinedButton(
                                    text = if (state.isWithdrawalPending) "Retrying…" else "Retry ${purpose.title} update",
                                    onClick = { viewModel.retryPurposeUpdate(purpose) },
                                    enabled = !state.isWithdrawalPending
                                )
                            }
                        } else if (state.message != null) {
                            Spacer(modifier = Modifier.height(Spacing.xs))
                            Text(
                                text = state.message!!,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                style = MaterialTheme.typography.bodySmall
                            )
                        }

                        Spacer(modifier = Modifier.height(Spacing.m))

                        ConsentPurpose.values().forEach { purpose ->
                            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                            Row(
                                modifier = Modifier.fillMaxWidth().padding(vertical = Spacing.xs),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Column(modifier = Modifier.weight(1f).padding(end = Spacing.s)) {
                                    Text(purpose.title, style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.SemiBold)
                                    Text(purpose.explanation, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                    val serverGranted = privacyStatus?.purposes?.get(purpose)?.granted == true
                                    val localGranted = state.localChoices[purpose] == true
                                    Text(
                                        when {
                                            privacyStatus == null -> "Status unavailable"
                                            serverGranted && localGranted -> "Active on server and this device"
                                            serverGranted -> "Server active; cloud access is disabled on this device"
                                            else -> "Not granted"
                                        },
                                        style = MaterialTheme.typography.labelSmall,
                                        color = MaterialTheme.colorScheme.primary
                                    )
                                }

                                Switch(
                                    checked = privacyStatus?.purposes?.get(purpose)?.granted == true && state.localChoices[purpose] == true,
                                    onCheckedChange = { enabled -> viewModel.updatePurposeConsent(purpose, enabled) },
                                    enabled = !state.isWithdrawalPending,
                                    colors = SwitchDefaults.colors(checkedThumbColor = MaterialTheme.colorScheme.primary)
                                )
                            }
                        }

                        HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                        Text(
                            text = "Delete my stored data",
                            style = MaterialTheme.typography.titleSmall,
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.error
                        )
                        Text(
                            text = "Removes your saved check-ins, predictions, journal and lifestyle records, focus and usage history, goals, planner data, consent records, and active counselor assignments. Your login account and basic identity remain, and you may sign in again with all optional consent off. Deletion audit details and revoked assignment history may be retained for accountability.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        Text(
                            text = "Android Usage Access is a system permission. After deletion, Guardian monitoring is turned off; if you also want to revoke that system permission, remove it in Android Settings.",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        state.deletionError?.let { message ->
                            Text(message, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
                        }
                        if (state.localDeletionCleanupIncomplete) {
                            MindfulOutlinedButton(
                                text = if (state.isRetryingLocalCleanup) "Retrying device cleanup…" else "Retry device cleanup",
                                onClick = { viewModel.retryLocalDeletionCleanup(onLogout) },
                                enabled = !state.isRetryingLocalCleanup
                            )
                            TextButton(onClick = onLogout, enabled = !state.isRetryingLocalCleanup) {
                                Text("Sign out anyway")
                            }
                        }
                        OutlinedButton(
                            onClick = { showDeleteConfirmation = true },
                            enabled = !state.isDeletingData,
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Text(if (state.isDeletingData) "Requesting deletion…" else "Delete my data")
                        }
                    }
                }
            }

            item { SupportResources() }

            // Connection Info
            item {
                MindfulCard(containerColor = MaterialTheme.colorScheme.surface) {
                    Column(
                        modifier = Modifier.padding(Spacing.m),
                        verticalArrangement = Arrangement.spacedBy(Spacing.xs)
                    ) {
                        Text(
                            text = "Campus Server Connection",
                            style = MaterialTheme.typography.titleSmall,
                            fontWeight = FontWeight.Bold
                        )
                        Text(
                            text = "Connected Backend Endpoint:",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        Text(
                            text = BuildConfig.API_BASE_URL,
                            style = MaterialTheme.typography.bodySmall,
                            fontWeight = FontWeight.Medium,
                            color = MaterialTheme.colorScheme.primary
                        )
                    }
                }
            }

            // About MINDFUL AI Card
            item {
                MindfulCard(containerColor = MaterialTheme.colorScheme.surface) {
                    Column(
                        modifier = Modifier.padding(Spacing.m),
                        verticalArrangement = Arrangement.spacedBy(Spacing.xs)
                    ) {
                        Text(
                            text = "MINDFUL AI v1.0",
                            style = MaterialTheme.typography.titleSmall,
                            fontWeight = FontWeight.Bold
                        )
                        Text(
                            text = "Understand Yourself. Reclaim Your Focus. Live Better.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            }

            // Logout Action
            item {
                MindfulOutlinedButton(
                    text = "Sign Out of Campus Account",
                    leadingIcon = Icons.AutoMirrored.Outlined.ExitToApp,
                    onClick = { viewModel.logout(onLogout) }
                )
            }

            item {
                Spacer(modifier = Modifier.height(Spacing.l))
            }
        }
    }

    if (showDeleteConfirmation) {
        DataDeletionConfirmationDialog(
            isDeletingData = state.isDeletingData,
            error = state.deletionError,
            onDismiss = { showDeleteConfirmation = false },
            onConfirm = { viewModel.deleteMyData { onLogout() } }
        )
    }
}

@Composable
internal fun DataDeletionConfirmationDialog(
    isDeletingData: Boolean,
    error: String?,
    onDismiss: () -> Unit,
    onConfirm: () -> Unit
) {
    AlertDialog(
        onDismissRequest = { if (!isDeletingData) onDismiss() },
        title = { Text("Confirm data deletion") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(Spacing.s)) {
                Text("This permanently deletes the saved personal and wellbeing records listed in Privacy & Consent. Your account will remain, but this action cannot be undone. The app will sign you out only after the server confirms deletion.")
                if (error != null) Text(error, color = MaterialTheme.colorScheme.error)
            }
        },
        confirmButton = {
            TextButton(
                enabled = !isDeletingData,
                onClick = onConfirm
            ) { Text(if (isDeletingData) "Deleting…" else "Permanently delete") }
        },
        dismissButton = {
            TextButton(
                enabled = !isDeletingData,
                onClick = onDismiss
            ) { Text("Cancel") }
        }
    )
}

@Composable
private fun StudentIdentityCard(email: String, role: String) {
    MindfulCard(
        containerColor = MaterialTheme.colorScheme.surface,
        elevation = 1.dp
    ) {
        Row(
            modifier = Modifier.padding(Spacing.m),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Box(
                modifier = Modifier
                    .size(54.dp)
                    .clip(CircleShape)
                    .background(MaterialTheme.colorScheme.primaryContainer),
                contentAlignment = Alignment.Center
            ) {
                Icon(
                    imageVector = Icons.Outlined.AccountCircle,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.size(36.dp)
                )
            }

            Spacer(modifier = Modifier.width(Spacing.m))

            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = email,
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold
                )
                Spacer(modifier = Modifier.height(Spacing.xxs))
                Row(verticalAlignment = Alignment.CenterVertically) {
                    MindfulBadge(
                        text = role.uppercase(),
                        containerColor = MaterialTheme.colorScheme.secondaryContainer,
                        contentColor = MaterialTheme.colorScheme.secondary
                    )
                }
            }
        }
    }
}
