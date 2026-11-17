package com.mindfulai.studentwellbeing.data.repository

import com.mindfulai.studentwellbeing.core.common.AppLogger
import com.mindfulai.studentwellbeing.core.common.DispatcherProvider
import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.core.network.ErrorHandler
import com.mindfulai.studentwellbeing.data.local.dao.DeviceUsageDao
import com.mindfulai.studentwellbeing.data.mapper.toDomain
import com.mindfulai.studentwellbeing.data.mapper.toDto
import com.mindfulai.studentwellbeing.data.mapper.toEntity
import com.mindfulai.studentwellbeing.data.remote.MindfulAiApi
import com.mindfulai.studentwellbeing.domain.model.DeviceUsageSummary
import com.mindfulai.studentwellbeing.domain.repository.UsageRepository
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.withContext
import javax.inject.Inject
import javax.inject.Singleton

@Singleton
class UsageRepositoryImpl @Inject constructor(
    private val api: MindfulAiApi,
    private val dao: DeviceUsageDao,
    private val dispatchers: DispatcherProvider
) : UsageRepository {

    override fun getLocalUsageFlow(): Flow<List<DeviceUsageSummary>> {
        return dao.getAllUsage().map { list -> list.map { it.toDomain() } }
    }

    override suspend fun recordDeviceUsage(usage: DeviceUsageSummary): Resource<Long> =
        withContext(dispatchers.io) {
            try {
                val insertedId = dao.insertUsage(usage.toEntity(isSynced = false))
                Resource.Success(insertedId)
            } catch (e: Exception) {
                AppLogger.e("UsageRepository", "Failed to save local usage", e)
                Resource.Error(e.message ?: "Failed to save local usage", e)
            }
        }

    override suspend fun syncPendingUsage(): Resource<Int> =
        withContext(dispatchers.io) {
            try {
                val pending = dao.getUnsyncedUsage()
                var syncedCount = 0
                for (record in pending) {
                    val domain = record.toDomain()
                    api.uploadUsage(domain.toDto())
                    dao.markAsSynced(record.id)
                    syncedCount++
                }
                AppLogger.i("UsageRepository", "Synced $syncedCount pending usage records to server.")
                Resource.Success(syncedCount)
            } catch (e: Exception) {
                AppLogger.e("UsageRepository", "Error syncing pending usage", e)
                Resource.Error(ErrorHandler.parseError(e), e)
            }
        }

    override suspend fun uploadUsage(usage: DeviceUsageSummary): Resource<Map<String, Int>> =
        withContext(dispatchers.io) {
            try {
                val result = api.uploadUsage(usage.toDto())
                if (usage.id > 0) {
                    dao.markAsSynced(usage.id)
                } else {
                    dao.insertUsage(usage.toEntity(isSynced = true))
                }
                Resource.Success(result)
            } catch (e: Exception) {
                AppLogger.e("UsageRepository", "Direct upload of usage failed", e)
                Resource.Error(ErrorHandler.parseError(e), e)
            }
        }
}
