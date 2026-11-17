package com.mindfulai.studentwellbeing.presentation.dashboard

import com.mindfulai.studentwellbeing.domain.model.PrivacyConsent
import com.mindfulai.studentwellbeing.domain.model.Recommendation

data class DashboardUiState(
    val userEmail: String? = null,
    val recommendations: List<Recommendation> = emptyList(),
    val privacyStatus: PrivacyConsent? = null,
    val isOnline: Boolean = true,
    val isLoading: Boolean = false,
    val errorMessage: String? = null
)
