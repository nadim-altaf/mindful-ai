package com.mindfulai.studentwellbeing.domain.model

data class DeviceUsageSummary(
    val id: Long = 0,
    val capturedAt: String,
    val totalMinutes: Int,
    val socialMinutes: Int,
    val appBreakdown: Map<String, Int>,
    val isSynced: Boolean = false,
    val source: String = "android_usage_stats",
    val idempotencyKey: String? = java.util.UUID.randomUUID().toString()
)
