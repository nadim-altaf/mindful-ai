package com.mindfulai.studentwellbeing.presentation.auth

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
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.hilt.navigation.compose.hiltViewModel
import com.mindfulai.studentwellbeing.presentation.common.MindfulButton
import com.mindfulai.studentwellbeing.presentation.common.MindfulCard
import com.mindfulai.studentwellbeing.presentation.common.MindfulTextField
import com.mindfulai.studentwellbeing.presentation.common.MindfulTopBar
import com.mindfulai.studentwellbeing.presentation.theme.Spacing

@Composable
fun RegisterScreen(
    onRegisterSuccess: () -> Unit,
    onNavigateToLogin: () -> Unit,
    viewModel: RegisterViewModel = hiltViewModel()
) {
    val state by viewModel.uiState.collectAsState()

    LaunchedEffect(state.isRegistered, state.autoLoginSucceeded) {
        if (state.isRegistered && state.autoLoginSucceeded) {
            onRegisterSuccess()
        }
    }

    Scaffold(
        topBar = {
            MindfulTopBar(
                title = "Create Account"
            )
        }
    ) { padding ->
        Box(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .background(MaterialTheme.colorScheme.background),
            contentAlignment = Alignment.Center
        ) {
            MindfulCard(
                modifier = Modifier
                    .fillMaxWidth(0.92f)
                    .padding(Spacing.m)
            ) {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(Spacing.l)
                        .verticalScroll(rememberScrollState()),
                    verticalArrangement = Arrangement.spacedBy(Spacing.m),
                    horizontalAlignment = Alignment.CenterHorizontally
                ) {
                    Text(
                        text = "Join MINDFUL AI",
                        style = MaterialTheme.typography.headlineSmall,
                        color = MaterialTheme.colorScheme.primary,
                        fontWeight = FontWeight.Bold
                    )

                    Text(
                        text = "Set up your student wellbeing profile to get personal insights and digital guard controls.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        textAlign = TextAlign.Center
                    )

                    Spacer(modifier = Modifier.height(Spacing.xs))

                    MindfulTextField(
                        value = state.fullName,
                        onValueChange = viewModel::onFullNameChanged,
                        label = "Full Name",
                        placeholder = "e.g. Alex Morgan"
                    )

                    MindfulTextField(
                        value = state.email,
                        onValueChange = viewModel::onEmailChanged,
                        label = "Campus Email",
                        placeholder = "student@university.edu"
                    )

                    MindfulTextField(
                        value = state.password,
                        onValueChange = viewModel::onPasswordChanged,
                        label = "Password (min 8 chars)",
                        isPassword = true
                    )

                    MindfulTextField(
                        value = state.confirmPassword,
                        onValueChange = viewModel::onConfirmPasswordChanged,
                        label = "Confirm Password",
                        isPassword = true
                    )

                    if (state.errorMessage != null) {
                        Text(
                            text = state.errorMessage!!,
                            color = MaterialTheme.colorScheme.error,
                            style = MaterialTheme.typography.bodySmall,
                            textAlign = TextAlign.Center
                        )
                    }

                    if (state.infoMessage != null) {
                        MindfulCard(
                            containerColor = MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.5f),
                            borderColor = MaterialTheme.colorScheme.primary.copy(alpha = 0.3f)
                        ) {
                            Column(
                                modifier = Modifier.padding(Spacing.m),
                                horizontalAlignment = Alignment.CenterHorizontally
                            ) {
                                Text(
                                    text = state.infoMessage!!,
                                    color = MaterialTheme.colorScheme.primary,
                                    style = MaterialTheme.typography.bodyMedium,
                                    textAlign = TextAlign.Center
                                )
                                Spacer(modifier = Modifier.height(Spacing.xs))
                                MindfulButton(
                                    text = "Sign In Now",
                                    onClick = onNavigateToLogin
                                )
                            }
                        }
                    }

                    Spacer(modifier = Modifier.height(Spacing.xs))

                    MindfulButton(
                        text = "Create Account",
                        onClick = viewModel::register,
                        isLoading = state.isLoading
                    )

                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.Center,
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text(
                            text = "Already have an account?",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        TextButton(onClick = onNavigateToLogin) {
                            Text(
                                text = "Sign In",
                                style = MaterialTheme.typography.labelLarge,
                                fontWeight = FontWeight.Bold,
                                color = MaterialTheme.colorScheme.primary
                            )
                        }
                    }
                }
            }
        }
    }
}
