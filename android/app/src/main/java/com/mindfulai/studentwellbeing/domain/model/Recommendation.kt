package com.mindfulai.studentwellbeing.domain.model

data class Recommendation(
    val id: Long = 0,
    val type: String,
    val title: String,
    val message: String
)

data class PrivacyConsent(
    val consentActive: Boolean,
    val consentVersion: String? = null,
    val purposes: ConsentStatuses = emptyMap(),
    val deviceUsageConnected: Boolean = false,
    val deviceUsageMessage: String = "",
    val storedData: List<String> = emptyList(),
    val controls: List<String> = emptyList()
)
