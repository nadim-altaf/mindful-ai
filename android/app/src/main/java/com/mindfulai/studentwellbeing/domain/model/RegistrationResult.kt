package com.mindfulai.studentwellbeing.domain.model

data class RegistrationResult(
    val email: String,
    val autoLoginSucceeded: Boolean,
    val tokens: AuthTokens? = null
)
