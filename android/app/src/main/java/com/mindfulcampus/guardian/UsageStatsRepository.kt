package com.mindfulcampus.guardian

import android.app.usage.UsageStatsManager
import android.content.Context
import android.content.pm.ApplicationInfo
import java.util.Calendar

class UsageStatsRepository(private val context: Context) {
    fun today(): UsageSnapshot {
        val start = Calendar.getInstance().apply {
            set(Calendar.HOUR_OF_DAY, 0)
            set(Calendar.MINUTE, 0)
            set(Calendar.SECOND, 0)
            set(Calendar.MILLISECOND, 0)
        }.timeInMillis
        val empty = UsageSnapshot(start, 0L, 0L, emptyList())
        if (!GuardianPreferences.mayReadUsage(
                hasUsageAccess = GuardianPreferences.hasUsageAccess(context),
                deletionPending = GuardianPreferences.isDataDeletionPending(context)
            )) return empty
        val usageManager = context.getSystemService(Context.USAGE_STATS_SERVICE) as? UsageStatsManager
            ?: return empty
        val stats = try {
            usageManager.queryUsageStats(
                UsageStatsManager.INTERVAL_DAILY,
                start,
                System.currentTimeMillis()
            ).orEmpty()
        } catch (_: SecurityException) {
            return empty
        }
        val apps = stats.mapNotNull { stat ->
            if (stat.totalTimeInForeground <= 0L) return@mapNotNull null
            val info = runCatching {
                context.packageManager.getApplicationInfo(stat.packageName, 0)
            }.getOrNull() ?: return@mapNotNull null
            AppUsage(
                packageName = stat.packageName,
                label = context.packageManager.getApplicationLabel(info).toString(),
                minutes = stat.totalTimeInForeground / 60_000L,
                category = categoryFor(info)
            )
        }.sortedByDescending { it.minutes }
        return UsageSnapshot(
            dayStartMillis = start,
            totalMinutes = apps.sumOf { it.minutes },
            socialMinutes = apps.filter { it.category == UsageCategory.SOCIAL }.sumOf { it.minutes },
            apps = apps
        )
    }

    private fun categoryFor(info: ApplicationInfo): UsageCategory {
        val text = "${info.packageName} ${context.packageManager.getApplicationLabel(info)}".lowercase()
        return when {
            listOf("instagram", "facebook", "tiktok", "snapchat", "twitter", "reddit").any(text::contains) -> UsageCategory.SOCIAL
            listOf("youtube", "netflix", "shorts").any(text::contains) -> UsageCategory.VIDEO
            listOf("game", "pubg", "minecraft", "roblox").any(text::contains) -> UsageCategory.GAMING
            listOf("docs", "calendar", "notion", "office").any(text::contains) -> UsageCategory.PRODUCTIVITY
            else -> UsageCategory.OTHER
        }
    }
}
