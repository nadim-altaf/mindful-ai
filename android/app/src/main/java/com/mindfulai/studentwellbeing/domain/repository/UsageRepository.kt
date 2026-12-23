package com.mindfulai.studentwellbeing.domain.repository

import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.domain.model.DeviceUsageSummary
import kotlinx.coroutines.flow.Flow

interface UsageRepository {
    fun getLocalUsageFlow(): Flow<List<DeviceUsageSummary>>
    suspend fun recordDeviceUsage(usage: DeviceUsageSummary): Resource<Long>
    suspend fun syncPendingUsage(guardianGate: (suspend () -> Boolean)? = null): Resource<Int>
    suspend fun uploadUsage(usage: DeviceUsageSummary): Resource<Map<String, Int>>
}
