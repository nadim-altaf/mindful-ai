package com.mindfulai.studentwellbeing.domain.model

data class User(
    val id: Long,
    val email: String,
    val fullName: String,
    val role: String,
    val isActive: Boolean
)

data class AuthTokens(
    val accessToken: String,
    val refreshToken: String,
    val tokenType: String = "bearer",
    val role: String,
    val email: String? = null
)
