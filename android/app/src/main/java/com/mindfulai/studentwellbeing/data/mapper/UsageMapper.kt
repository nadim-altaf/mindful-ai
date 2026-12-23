package com.mindfulai.studentwellbeing.data.mapper

import com.mindfulai.studentwellbeing.data.local.entity.DeviceUsageEntity
import com.mindfulai.studentwellbeing.data.remote.dto.DeviceUsageSummaryRequestDto
import com.mindfulai.studentwellbeing.domain.model.DeviceUsageSummary

fun DeviceUsageSummary.toEntity(isSynced: Boolean = this.isSynced): DeviceUsageEntity =
    DeviceUsageEntity(
        id = id,
        capturedAt = capturedAt,
        totalMinutes = totalMinutes,
        socialMinutes = socialMinutes,
        appBreakdown = appBreakdown,
        isSynced = isSynced,
        source = source,
        idempotencyKey = idempotencyKey
    )

fun DeviceUsageEntity.toDomain(): DeviceUsageSummary =
    DeviceUsageSummary(
        id = id,
        capturedAt = capturedAt,
        totalMinutes = totalMinutes,
        socialMinutes = socialMinutes,
        appBreakdown = appBreakdown,
        isSynced = isSynced,
        source = source,
        idempotencyKey = idempotencyKey
    )

fun DeviceUsageSummary.toDto(): DeviceUsageSummaryRequestDto =
    DeviceUsageSummaryRequestDto(
        capturedAt = capturedAt,
        totalMinutes = totalMinutes,
        socialMinutes = socialMinutes,
        appBreakdown = appBreakdown,
        source = source,
        idempotencyKey = idempotencyKey ?: error("A persisted usage record must have an idempotency key before upload.")
    )
