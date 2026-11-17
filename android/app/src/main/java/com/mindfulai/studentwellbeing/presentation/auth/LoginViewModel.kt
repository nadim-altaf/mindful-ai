package com.mindfulai.studentwellbeing.presentation.auth

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.domain.usecase.LoginUseCase
import com.mindfulai.studentwellbeing.domain.usecase.RequestPasswordResetUseCase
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
    private val requestPasswordResetUseCase: RequestPasswordResetUseCase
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
                forgotPasswordError = null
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
