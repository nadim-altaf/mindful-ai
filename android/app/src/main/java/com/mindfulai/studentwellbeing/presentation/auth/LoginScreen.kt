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
import androidx.compose.material3.AlertDialog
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
fun LoginScreen(
    onLoginSuccess: () -> Unit,
    onConsentRequired: () -> Unit = {},
    onNavigateToRegister: () -> Unit = {},
    viewModel: LoginViewModel = hiltViewModel()
) {
    val state by viewModel.uiState.collectAsState()

    LaunchedEffect(state.isSuccess, state.requiresConsent) {
        if (state.isSuccess) {
            if (state.requiresConsent) onConsentRequired() else onLoginSuccess()
        }
    }

    LoginScreenContent(
        state = state,
        onNavigateToRegister = onNavigateToRegister,
        onEmailChanged = viewModel::onEmailChanged,
        onPasswordChanged = viewModel::onPasswordChanged,
        onForgotPassword = viewModel::openForgotPasswordDialog,
        onDismissForgotPassword = viewModel::dismissForgotPasswordDialog,
        onForgotPasswordEmailChanged = viewModel::onForgotPasswordEmailChanged,
        onResetTokenChanged = viewModel::onResetTokenChanged,
        onResetPasswordChanged = viewModel::onResetPasswordChanged,
        onSubmitPasswordReset = viewModel::submitPasswordReset,
        onConfirmPasswordReset = viewModel::confirmPasswordReset,
        onLogin = viewModel::login
    )
}

@Composable
internal fun LoginScreenContent(
    state: LoginUiState,
    onNavigateToRegister: () -> Unit,
    onEmailChanged: (String) -> Unit,
    onPasswordChanged: (String) -> Unit,
    onForgotPassword: () -> Unit,
    onDismissForgotPassword: () -> Unit,
    onForgotPasswordEmailChanged: (String) -> Unit,
    onResetTokenChanged: (String) -> Unit,
    onResetPasswordChanged: (String) -> Unit,
    onSubmitPasswordReset: () -> Unit,
    onConfirmPasswordReset: () -> Unit,
    onLogin: () -> Unit
) {

    Scaffold(
        topBar = {
            MindfulTopBar(title = "Sign In")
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
                        text = "Student Portal Login",
                        style = MaterialTheme.typography.headlineSmall,
                        color = MaterialTheme.colorScheme.primary,
                        fontWeight = FontWeight.Bold
                    )

                    Text(
                        text = "Sign in with your campus credentials to access personalized mental health guidance and digital guardian controls.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        textAlign = TextAlign.Center
                    )

                    Spacer(modifier = Modifier.height(Spacing.xs))

                    MindfulTextField(
                        value = state.email,
                        onValueChange = onEmailChanged,
                        label = "Campus Email",
                        placeholder = "student@university.edu",
                        isError = state.errorMessage != null && state.errorMessage!!.contains("email", ignoreCase = true),
                        errorMessage = state.errorMessage
                    )

                    MindfulTextField(
                        value = state.password,
                        onValueChange = onPasswordChanged,
                        label = "Password",
                        isPassword = true,
                        isError = state.errorMessage != null && state.errorMessage!!.contains("password", ignoreCase = true),
                        errorMessage = state.errorMessage
                    )

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.End
                    ) {
                        TextButton(onClick = onForgotPassword) {
                            Text(
                                text = "Forgot password?",
                                style = MaterialTheme.typography.labelMedium,
                                color = MaterialTheme.colorScheme.primary
                            )
                        }
                    }

                    if (state.errorMessage != null &&
                        !state.errorMessage!!.contains("email", ignoreCase = true) &&
                        !state.errorMessage!!.contains("password", ignoreCase = true)
                    ) {
                        Text(
                            text = state.errorMessage!!,
                            color = MaterialTheme.colorScheme.error,
                            style = MaterialTheme.typography.bodySmall,
                            textAlign = TextAlign.Center
                        )
                    }

                    MindfulButton(
                        text = "Sign In",
                        onClick = onLogin,
                        isLoading = state.isLoading
                    )

                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.Center,
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text(
                            text = "New student?",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        TextButton(onClick = onNavigateToRegister) {
                            Text(
                                text = "Create Account",
                                style = MaterialTheme.typography.labelLarge,
                                fontWeight = FontWeight.Bold,
                                color = MaterialTheme.colorScheme.primary
                            )
                        }
                    }
                }
            }

            if (state.isForgotPasswordDialogOpen) {
                AlertDialog(
                    onDismissRequest = onDismissForgotPassword,
                    title = {
                        Text(
                            text = "Reset Password",
                            style = MaterialTheme.typography.titleLarge,
                            fontWeight = FontWeight.Bold
                        )
                    },
                    text = {
                        Column(verticalArrangement = Arrangement.spacedBy(Spacing.s)) {
                            Text(
                                text = "Enter your registered campus email address to receive password reset instructions.",
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )

                            MindfulTextField(
                                value = state.forgotPasswordEmail,
                                onValueChange = onForgotPasswordEmailChanged,
                                label = "Campus Email",
                                placeholder = "student@university.edu",
                                isError = state.forgotPasswordError != null,
                                errorMessage = state.forgotPasswordError
                            )

                            if (state.forgotPasswordMessage != null && !state.resetComplete) {
                                MindfulTextField(
                                    value = state.resetToken,
                                    onValueChange = onResetTokenChanged,
                                    label = "Reset Token",
                                    placeholder = "Paste the token from your email"
                                )
                                MindfulTextField(
                                    value = state.resetPassword,
                                    onValueChange = onResetPasswordChanged,
                                    label = "New Password",
                                    placeholder = "At least 8 characters",
                                    isPassword = true,
                                    isError = state.forgotPasswordError != null,
                                    errorMessage = state.forgotPasswordError
                                )
                            }

                            if (state.forgotPasswordMessage != null && !state.resetComplete) {
                                Text(
                                    text = state.forgotPasswordMessage!!,
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.secondary,
                                    fontWeight = FontWeight.Medium
                                )
                            }
                        }
                    },
                    confirmButton = {
                        Column {
                            TextButton(onClick = onSubmitPasswordReset, enabled = !state.isForgotPasswordLoading) {
                                Text(if (state.isForgotPasswordLoading) "Sending..." else "Send Instructions")
                            }
                            if (state.forgotPasswordMessage != null) {
                                TextButton(onClick = onConfirmPasswordReset, enabled = !state.isForgotPasswordLoading) {
                                    Text(if (state.isForgotPasswordLoading) "Updating..." else "Set New Password")
                                }
                            }
                        }
                    },
                    dismissButton = {
                        TextButton(onClick = onDismissForgotPassword) {
                            Text("Close")
                        }
                    }
                )
            }
        }
    }
}
