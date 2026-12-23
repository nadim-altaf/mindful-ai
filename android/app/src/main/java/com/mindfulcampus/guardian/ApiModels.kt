package com.mindfulcampus.guardian

import kotlinx.serialization.Serializable
import java.time.Instant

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
data class MobileTokenResponse(
    val access_token: String,
    val refresh_token: String,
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

/** Legacy foreground-only adapter; the scheduled worker uses the main Retrofit DTO and secure session. */
internal fun UsageSnapshot.toPayload(): DeviceUsagePayload = DeviceUsagePayload(
    captured_at = Instant.now().toString(),
    total_minutes = totalMinutes.coerceAtMost(1440).toInt(),
    social_minutes = socialMinutes.coerceAtMost(totalMinutes).coerceAtMost(1440).toInt(),
    app_breakdown = apps.take(100).associate { it.packageName to it.minutes.coerceAtMost(1440).toInt() }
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

@Serializable
data class PrivacyResponse(
    val consent_active: Boolean,
    val consent_version: String? = null,
    val device_usage_connected: Boolean = false,
    val device_usage_message: String = "",
    val stored_data: List<String> = emptyList(),
    val controls: List<String> = emptyList()
)

@Serializable
data class ConsentPurposeResponse(val granted: Boolean = false)

@Serializable
data class ConsentStatusResponse(val purposes: Map<String, ConsentPurposeResponse> = emptyMap())
