package com.mindfulai.studentwellbeing.data.remote.dto

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class DeviceUsageSummaryRequestDto(
    @SerialName("captured_at") val capturedAt: String,
    @SerialName("total_minutes") val totalMinutes: Int,
    @SerialName("social_minutes") val socialMinutes: Int,
    @SerialName("app_breakdown") val appBreakdown: Map<String, Int> = emptyMap(),
    val source: String = "android_usage_stats",
    @SerialName("idempotency_key") val idempotencyKey: String
)
