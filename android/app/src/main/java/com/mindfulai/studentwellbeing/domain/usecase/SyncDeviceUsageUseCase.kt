package com.mindfulai.studentwellbeing.domain.usecase

import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.domain.model.DeviceUsageSummary
import com.mindfulai.studentwellbeing.domain.repository.UsageRepository
import javax.inject.Inject

class SyncDeviceUsageUseCase @Inject constructor(
    private val usageRepository: UsageRepository
) {
    suspend fun recordAndUpload(usage: DeviceUsageSummary): Resource<Map<String, Int>> {
        return usageRepository.uploadUsage(usage)
    }

    suspend fun syncPending(): Resource<Int> {
        return usageRepository.syncPendingUsage()
    }
}
