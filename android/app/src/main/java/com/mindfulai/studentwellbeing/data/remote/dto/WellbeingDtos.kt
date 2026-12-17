package com.mindfulai.studentwellbeing.data.remote.dto

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class RecommendationDto(
    val type: String,
    val title: String,
    val message: String
)

@Serializable
data class RecommendationsResponseDto(
    val recommendations: List<RecommendationDto> = emptyList(),
    @SerialName("usage_connected") val usageConnected: Boolean = false
)

@Serializable
data class PrivacyResponseDto(
    @SerialName("consent_active") val consentActive: Boolean,
    @SerialName("consent_version") val consentVersion: String? = null,
    val purposes: Map<String, ConsentPurposeStatusDto> = emptyMap(),
    @SerialName("device_usage_connected") val deviceUsageConnected: Boolean = false,
    @SerialName("device_usage_message") val deviceUsageMessage: String = "",
    @SerialName("stored_data") val storedData: List<String> = emptyList(),
    val controls: List<String> = emptyList()
)

@kotlinx.serialization.Serializable
data class DeleteMyDataResponseDto(
    @SerialName("deleted") val deleted: Boolean
)

@Serializable
data class ConsentPurposeStatusDto(
    val granted: Boolean = false,
    @SerialName("explicitly_set") val explicitlySet: Boolean = false,
    val version: String? = null,
    @SerialName("updated_at") val updatedAt: String? = null
)

@Serializable
data class ConsentStatusDto(
    val purposes: Map<String, ConsentPurposeStatusDto> = emptyMap()
)

@Serializable
data class ConsentChoicesRequestDto(
    val purposes: Map<String, Boolean>
)

@Serializable
data class ConsentPurposeUpdateDto(val granted: Boolean)

@Serializable
data class AssistantRequestDto(
    val message: String
)

@Serializable
data class AssistantResponseDto(
    val response: String,
    @SerialName("safety_escalation") val safetyEscalation: Boolean = false,
    @SerialName("automated_outreach") val automatedOutreach: Boolean = false,
    @SerialName("suggested_actions") val suggestedActions: List<String> = emptyList()
)
