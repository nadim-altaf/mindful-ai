package com.mindfulai.studentwellbeing.presentation.auth

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.domain.usecase.LoginUseCase
import com.mindfulai.studentwellbeing.domain.usecase.RequestPasswordResetUseCase
import com.mindfulai.studentwellbeing.domain.usecase.ConfirmPasswordResetUseCase
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

@HiltViewModel
class LoginViewModel @Inject constructor(
    private val loginUseCase: LoginUseCase,
    private val requestPasswordResetUseCase: RequestPasswordResetUseCase,
    private val confirmPasswordResetUseCase: ConfirmPasswordResetUseCase
) : ViewModel() {

    private val _uiState = MutableStateFlow(LoginUiState())
    val uiState: StateFlow<LoginUiState> = _uiState.asStateFlow()

    fun onEmailChanged(email: String) {
        _uiState.update { it.copy(email = email, errorMessage = null) }
    }

    fun onPasswordChanged(password: String) {
        _uiState.update { it.copy(password = password, errorMessage = null) }
    }

    fun login() {
        val currentState = _uiState.value
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }
            when (val result = loginUseCase(currentState.email, currentState.password)) {
                is Resource.Success -> {
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            isSuccess = true,
                            userRole = result.data.role,
                            requiresConsent = false,
                            errorMessage = null
                        )
                    }
                }
                is Resource.Error -> {
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = result.message,
                            isSuccess = false
                        )
                    }
                }
                is Resource.Loading -> {
                    _uiState.update { it.copy(isLoading = true) }
                }
            }
        }
    }

    fun openForgotPasswordDialog() {
        _uiState.update {
            it.copy(
                isForgotPasswordDialogOpen = true,
                forgotPasswordEmail = it.email,
                forgotPasswordMessage = null,
                forgotPasswordError = null,
                resetComplete = false
            )
        }
    }

    fun dismissForgotPasswordDialog() {
        _uiState.update {
            it.copy(
                isForgotPasswordDialogOpen = false,
                forgotPasswordMessage = null,
                forgotPasswordError = null
            )
        }
    }

    fun onForgotPasswordEmailChanged(email: String) {
        _uiState.update { it.copy(forgotPasswordEmail = email, forgotPasswordError = null) }
    }

    fun onResetTokenChanged(token: String) { _uiState.update { it.copy(resetToken = token, forgotPasswordError = null) } }
    fun onResetPasswordChanged(password: String) { _uiState.update { it.copy(resetPassword = password, forgotPasswordError = null) } }

    fun confirmPasswordReset() {
        val state = _uiState.value
        if (state.resetToken.isBlank() || state.resetPassword.length < 8) {
            _uiState.update { it.copy(forgotPasswordError = "Enter the email token and a password of at least 8 characters.") }
            return
        }
        viewModelScope.launch {
            _uiState.update { it.copy(isForgotPasswordLoading = true, forgotPasswordError = null) }
            when (val result = confirmPasswordResetUseCase(state.resetToken, state.resetPassword)) {
                is Resource.Success -> _uiState.update { it.copy(isForgotPasswordLoading = false, forgotPasswordMessage = "Password updated. You can now sign in.", resetToken = "", resetPassword = "", resetComplete = true) }
                is Resource.Error -> _uiState.update { it.copy(isForgotPasswordLoading = false, forgotPasswordError = result.message) }
                is Resource.Loading -> _uiState.update { it.copy(isForgotPasswordLoading = true) }
            }
        }
    }

    fun submitPasswordReset() {
        val email = _uiState.value.forgotPasswordEmail
        viewModelScope.launch {
            _uiState.update { it.copy(isForgotPasswordLoading = true, forgotPasswordError = null) }
            when (val result = requestPasswordResetUseCase(email)) {
                is Resource.Success -> {
                    _uiState.update {
                        it.copy(
                            isForgotPasswordLoading = false,
                            forgotPasswordMessage = result.data
                        )
                    }
                }
                is Resource.Error -> {
                    _uiState.update {
                        it.copy(
                            isForgotPasswordLoading = false,
                            forgotPasswordError = result.message
                        )
                    }
                }
                is Resource.Loading -> {
                    _uiState.update { it.copy(isForgotPasswordLoading = true) }
                }
            }
        }
    }
}
