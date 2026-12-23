package com.mindfulai.studentwellbeing.presentation.guardian

import com.mindfulcampus.guardian.AppUsage
import com.mindfulcampus.guardian.GuardianMode

data class GuardianUiState(
    val hasUsageAccess: Boolean = false,
    val hasAccessibilityAccess: Boolean = false,
    val activeMode: GuardianMode = GuardianMode.OFF,
    val isStrictMode: Boolean = false,
    val apps: List<AppUsage> = emptyList(),
    val totalMinutes: Long = 0L,
    val socialMinutes: Long = 0L,
    val isSyncing: Boolean = false,
    val syncMessage: String? = null,
    val errorMessage: String? = null,
    val deletionPending: Boolean = false
)
