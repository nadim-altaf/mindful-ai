package com.mindfulai.studentwellbeing.presentation.consent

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
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.DeleteForever
import androidx.compose.material.icons.outlined.HealthAndSafety
import androidx.compose.material.icons.outlined.Lock
import androidx.compose.material.icons.outlined.Security
import androidx.compose.material.icons.outlined.Shield
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.hilt.navigation.compose.hiltViewModel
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

    Scaffold(
        topBar = {
            MindfulTopBar(
                title = "Informed Consent",
                actions = {
                    MindfulBadge(
                        text = "Student First",
                        containerColor = MaterialTheme.colorScheme.primaryContainer,
                        contentColor = MaterialTheme.colorScheme.primary
                    )
                    Spacer(modifier = Modifier.width(Spacing.m))
                }
            )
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
                ConsentHeader()
            }

            // 1. What We Collect
            item {
                ConsentSectionCard(
                    icon = Icons.Outlined.CheckCircle,
                    title = "What We Collect (Only With Consent)",
                    description = "• Standardized PHQ-9 (mood) and GAD-7 (anxiety) questionnaire responses to personalize your wellness plan.\n" +
                            "• Daily aggregate screen and category minutes (e.g. social media, study tools) to identify digital burnout patterns.\n" +
                            "• Voluntary study session goals and focus mode durations."
                )
            }

            // 2. What We NEVER Collect
            item {
                ConsentSectionCard(
                    icon = Icons.Outlined.Lock,
                    title = "What We Never Collect",
                    description = "• Zero surveillance: Raw chat messages, passwords, keystrokes, contact lists, and browsing history are NEVER accessed or transmitted.\n" +
                            "• Device Usage Access and Accessibility permissions are completely voluntary and not required for basic account creation."
                )
            }

            // 3. Non-Clinical Nature
            item {
                ConsentSectionCard(
                    icon = Icons.Outlined.HealthAndSafety,
                    title = "Non-Clinical Purpose & Safety",
                    description = "• MINDFUL AI is an educational and digital wellness tool. It does NOT provide clinical diagnoses or replace medical treatment.\n" +
                            "• Screening scores reflect self-reported trends and are not psychiatric evaluations.\n" +
                            "• In emergency or crisis situations, please reach out directly to campus safety, a crisis hotline, or emergency medical services."
                )
            }

            // 4. Your Rights & Data Deletion
            item {
                ConsentSectionCard(
                    icon = Icons.Outlined.DeleteForever,
                    title = "Your Rights & Deletion Controls",
                    description = "• You can withdraw consent at any time in Profile & Settings. Withdrawing immediately halts all future synchronization.\n" +
                            "• You retain the right to permanently hard-delete all stored personal records from the campus database via the 'Delete My Data' setting."
                )
            }

            if (state.errorMessage != null) {
                item {
                    Text(
                        text = state.errorMessage!!,
                        color = MaterialTheme.colorScheme.error,
                        style = MaterialTheme.typography.bodySmall,
                        modifier = Modifier.padding(horizontal = Spacing.xs)
                    )
                }
            }

            // Action Buttons
            item {
                Spacer(modifier = Modifier.height(Spacing.xs))
                Column(verticalArrangement = Arrangement.spacedBy(Spacing.s)) {
                    MindfulButton(
                        text = "I Understand & Give Consent",
                        onClick = { viewModel.giveConsent(onConsentComplete) },
                        isLoading = state.isLoading
                    )

                    MindfulOutlinedButton(
                        text = "Continue Without Cloud Sync (Local Only)",
                        onClick = { viewModel.skipConsent(onConsentComplete) },
                        enabled = !state.isLoading
                    )
                }
                Spacer(modifier = Modifier.height(Spacing.l))
            }
        }
    }
}

@Composable
private fun ConsentHeader() {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        modifier = Modifier.fillMaxWidth()
    ) {
        Box(
            modifier = Modifier
                .size(48.dp)
                .clip(CircleShape)
                .background(MaterialTheme.colorScheme.primaryContainer),
            contentAlignment = Alignment.Center
        ) {
            Icon(
                imageVector = Icons.Outlined.Shield,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.primary,
                modifier = Modifier.size(26.dp)
            )
        }

        Spacer(modifier = Modifier.width(Spacing.m))

        Column {
            Text(
                text = "Your Privacy, In Writing",
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.Bold,
                color = MaterialTheme.colorScheme.onSurface
            )
            Text(
                text = "Transparent wellness data governance for students.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}

@Composable
private fun ConsentSectionCard(
    icon: ImageVector,
    title: String,
    description: String
) {
    MindfulCard(
        containerColor = MaterialTheme.colorScheme.surface,
        borderColor = MaterialTheme.colorScheme.outline
    ) {
        Row(
            modifier = Modifier.padding(Spacing.m),
            verticalAlignment = Alignment.Top
        ) {
            Icon(
                imageVector = icon,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.primary,
                modifier = Modifier.size(22.dp)
            )

            Spacer(modifier = Modifier.width(Spacing.s))

            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = title,
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.Bold,
                    color = MaterialTheme.colorScheme.onSurface
                )
                Spacer(modifier = Modifier.height(Spacing.xxs))
                Text(
                    text = description,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    lineHeight = 18.sp
                )
            }
        }
    }
}
