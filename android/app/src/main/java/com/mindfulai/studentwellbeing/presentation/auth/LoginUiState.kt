package com.mindfulai.studentwellbeing.presentation.auth

data class LoginUiState(
    val email: String = "",
    val password: String = "",
    val isLoading: Boolean = false,
    val errorMessage: String? = null,
    val isSuccess: Boolean = false,
    val userRole: String? = null,
    val isForgotPasswordDialogOpen: Boolean = false,
    val forgotPasswordEmail: String = "",
    val isForgotPasswordLoading: Boolean = false,
    val forgotPasswordMessage: String? = null,
    val forgotPasswordError: String? = null
)
