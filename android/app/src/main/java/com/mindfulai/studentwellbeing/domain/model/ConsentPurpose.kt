package com.mindfulai.studentwellbeing.domain.model

enum class ConsentPurpose(val wireValue: String, val title: String, val explanation: String) {
    WELLBEING_ASSESSMENTS(
        "wellbeing_assessments",
        "Wellbeing assessments",
        "Share PHQ-9, GAD-7, and related self-reported assessment information with the MINDFUL AI backend for your personal wellbeing summary."
    ),
    DEVICE_USAGE(
        "device_usage",
        "Device usage data",
        "Share daily totals, categories, and app-level usage minutes with the backend for digital wellness insights. Android Usage Access is separately optional."
    ),
    JOURNAL_LIFESTYLE(
        "journal_lifestyle",
        "Mood journal and lifestyle data",
        "Store journal entries, lifestyle check-ins, and personal focus/planning records in your authenticated account."
    ),
    CLOUD_COMPANION(
        "cloud_companion",
        "Cloud AI Companion",
        "Send messages you choose to submit to the MINDFUL AI backend for a supportive response. Chat history is not stored by this endpoint."
    )
}

data class PurposeConsentStatus(
    val granted: Boolean = false,
    val explicitlySet: Boolean = false,
    val version: String? = null,
    val updatedAt: String? = null
)

typealias ConsentChoices = Map<ConsentPurpose, Boolean>
typealias ConsentStatuses = Map<ConsentPurpose, PurposeConsentStatus>
