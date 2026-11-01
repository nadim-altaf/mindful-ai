package com.mindfulcampus.guardian

import kotlinx.serialization.Serializable

@Serializable
data class LoginRequest(
    val email: String,
    val password: String
)

@Serializable
data class TokenResponse(
    val access_token: String,
    val token_type: String = "bearer",
    val role: String
)

@Serializable
data class DeviceUsagePayload(
    val captured_at: String,
    val total_minutes: Int,
    val social_minutes: Int,
    val app_breakdown: Map<String, Int>,
    val source: String = "android_usage_stats"
)

@Serializable
data class Recommendation(
    val type: String,
    val title: String,
    val message: String
)

@Serializable
data class RecommendationsResponse(
    val recommendations: List<Recommendation>,
    val usage_connected: Boolean
)
