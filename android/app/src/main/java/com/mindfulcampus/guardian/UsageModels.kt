package com.mindfulcampus.guardian

data class AppUsage(
    val packageName: String,
    val label: String,
    val minutes: Long,
    val category: UsageCategory
)

enum class UsageCategory { SOCIAL, VIDEO, GAMING, PRODUCTIVITY, OTHER }

data class UsageSnapshot(
    val dayStartMillis: Long,
    val totalMinutes: Long,
    val socialMinutes: Long,
    val apps: List<AppUsage>
)

data class AppLimit(
    val packageName: String,
    val label: String,
    val dailyMinutes: Int,
    val enabled: Boolean = true
)
