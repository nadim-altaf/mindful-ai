package com.mindfulai.studentwellbeing.data.remote.dto

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class LoginRequestDto(
    val email: String,
    val password: String
)

@Serializable
data class RegisterRequestDto(
    val email: String,
    val password: String,
    @SerialName("full_name") val fullName: String,
    val role: String = "student"
)

@Serializable
data class RegisterResponseDto(
    @SerialName("access_token") val accessToken: String,
    @SerialName("token_type") val tokenType: String = "bearer",
    val role: String
)

@Serializable
data class PasswordResetRequestDto(
    val email: String
)

@Serializable
data class PasswordResetConfirmDto(
    val token: String,
    @SerialName("new_password") val newPassword: String
)

@Serializable
data class MessageResponseDto(
    val message: String
)

@Serializable
data class ConsentResponseDto(
    @SerialName("consent_given") val consentGiven: Boolean
)

@Serializable
data class MobileTokenResponseDto(
    @SerialName("access_token") val accessToken: String,
    @SerialName("refresh_token") val refreshToken: String,
    @SerialName("token_type") val tokenType: String = "bearer",
    val role: String
)

@Serializable
data class MobileRefreshRequestDto(
    @SerialName("refresh_token") val refreshToken: String
)

@Serializable
data class MobileLogoutRequestDto(
    @SerialName("refresh_token") val refreshToken: String
)

@Serializable
data class UserResponseDto(
    val id: Long,
    val email: String,
    @SerialName("full_name") val fullName: String,
    val role: String,
    @SerialName("is_active") val isActive: Boolean
)
