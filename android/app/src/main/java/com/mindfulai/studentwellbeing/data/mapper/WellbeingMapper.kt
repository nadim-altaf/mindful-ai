package com.mindfulai.studentwellbeing.data.mapper

import com.mindfulai.studentwellbeing.data.local.entity.RecommendationEntity
import com.mindfulai.studentwellbeing.data.remote.dto.PrivacyResponseDto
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
        deviceUsageConnected = deviceUsageConnected,
        deviceUsageMessage = deviceUsageMessage,
        storedData = storedData,
        controls = controls
    )
