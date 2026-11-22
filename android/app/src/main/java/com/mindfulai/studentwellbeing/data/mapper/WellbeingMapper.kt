package com.mindfulai.studentwellbeing.data.mapper

import com.mindfulai.studentwellbeing.data.local.entity.RecommendationEntity
import com.mindfulai.studentwellbeing.data.remote.dto.PrivacyResponseDto
import com.mindfulai.studentwellbeing.data.remote.dto.ConsentStatusDto
import com.mindfulai.studentwellbeing.domain.model.ConsentPurpose
import com.mindfulai.studentwellbeing.domain.model.PurposeConsentStatus
import com.mindfulai.studentwellbeing.data.remote.dto.RecommendationDto
import com.mindfulai.studentwellbeing.domain.model.PrivacyConsent
import com.mindfulai.studentwellbeing.domain.model.Recommendation

fun RecommendationDto.toDomain(): Recommendation =
    Recommendation(
        type = type,
        title = title,
        message = message
    )

fun RecommendationEntity.toDomain(): Recommendation =
    Recommendation(
        id = id,
        type = type,
        title = title,
        message = message
    )

fun Recommendation.toEntity(): RecommendationEntity =
    RecommendationEntity(
        id = id,
        type = type,
        title = title,
        message = message
    )

fun PrivacyResponseDto.toDomain(): PrivacyConsent =
    PrivacyConsent(
        consentActive = consentActive,
        consentVersion = consentVersion,
        purposes = purposes.toDomain(),
        deviceUsageConnected = deviceUsageConnected,
        deviceUsageMessage = deviceUsageMessage,
        storedData = storedData,
        controls = controls
    )

fun ConsentStatusDto.toDomain() = purposes.toDomain()

private fun Map<String, com.mindfulai.studentwellbeing.data.remote.dto.ConsentPurposeStatusDto>.toDomain() =
    ConsentPurpose.values().associateWith { purpose ->
        val value = this[purpose.wireValue]
        PurposeConsentStatus(
            granted = value?.granted == true,
            explicitlySet = value?.explicitlySet == true,
            version = value?.version,
            updatedAt = value?.updatedAt
        )
    }
