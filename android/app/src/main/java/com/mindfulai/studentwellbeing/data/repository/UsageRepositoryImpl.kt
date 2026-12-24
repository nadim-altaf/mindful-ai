package com.mindfulai.studentwellbeing.data.repository

import android.content.Context
import com.mindfulcampus.guardian.GuardianPreferences
import com.mindfulai.studentwellbeing.core.common.AppLogger
import com.mindfulai.studentwellbeing.core.common.DispatcherProvider
import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.core.consent.ConsentAwareCloudAccess
import com.mindfulai.studentwellbeing.core.consent.ConsentRequiredException
import com.mindfulai.studentwellbeing.core.network.ErrorHandler
import com.mindfulai.studentwellbeing.data.local.dao.DeviceUsageDao
import com.mindfulai.studentwellbeing.data.mapper.toDomain
import com.mindfulai.studentwellbeing.data.mapper.toDto
import com.mindfulai.studentwellbeing.data.mapper.toEntity
import com.mindfulai.studentwellbeing.data.remote.MindfulAiApi
import com.mindfulai.studentwellbeing.domain.model.DeviceUsageSummary
import com.mindfulai.studentwellbeing.domain.model.ConsentPurpose
import com.mindfulai.studentwellbeing.domain.repository.UsageRepository
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.withContext
import java.util.UUID
import javax.inject.Inject
import javax.inject.Singleton

@Singleton
class UsageRepositoryImpl @Inject constructor(
    @ApplicationContext private val context: Context,
    private val api: MindfulAiApi,
    private val dao: DeviceUsageDao,
    private val cloudAccess: ConsentAwareCloudAccess,
    private val dispatchers: DispatcherProvider
) : UsageRepository {

    override fun getLocalUsageFlow(): Flow<List<DeviceUsageSummary>> {
        return dao.getAllUsage().map { list -> list.map { it.toDomain() } }
    }

    override suspend fun recordDeviceUsage(usage: DeviceUsageSummary): Resource<Long> =
        withContext(dispatchers.io) {
            if (GuardianPreferences.isDataDeletionPending(context)) {
                return@withContext Resource.Error("Local usage collection is disabled while confirmed deletion cleanup is incomplete.")
            }
            if (!GuardianPreferences.hasUsageAccess(context)) {
                return@withContext Resource.Error("Local usage collection requires Usage Access in Android Settings.")
            }
            try {
                val generation = if (cloudAccess.hasLocalConsent(ConsentPurpose.DEVICE_USAGE)) {
                    cloudAccess.deviceUsageConsentGeneration()
                } else null
                requireUsageAccess()
                val insertedId = dao.insertUsage(usage.toEntity(isSynced = false).copy(cloudConsentGeneration = generation))
                Resource.Success(insertedId)
            } catch (e: Exception) {
                AppLogger.e("UsageRepository", "Failed to save local usage", e)
                Resource.Error(e.message ?: "Failed to save local usage", e)
            }
        }

    override suspend fun syncPendingUsage(guardianGate: (suspend () -> Boolean)?): Resource<Int> =
        withContext(dispatchers.io) {
            if (GuardianPreferences.isDataDeletionPending(context)) {
                return@withContext Resource.Error("Usage sync is disabled while confirmed deletion cleanup is incomplete.")
            }
            if (!cloudAccess.hasLocalConsent(ConsentPurpose.DEVICE_USAGE)) {
                return@withContext Resource.Error("Cloud sync requires active privacy consent.")
            }
            if (!GuardianPreferences.hasUsageAccess(context)) {
                return@withContext Resource.Error("Usage sync requires Usage Access in Android Settings.")
            }
            try {
                val pending = dao.getUnsyncedUsage()
                var syncedCount = 0
                val activeGeneration = cloudAccess.deviceUsageConsentGeneration()
                for (record in pending) {
                    if (GuardianPreferences.isDataDeletionPending(context) ||
                        !GuardianPreferences.hasUsageAccess(context) ||
                        !cloudAccess.hasLocalConsent(ConsentPurpose.DEVICE_USAGE)
                    ) throw ConsentRequiredException()
                    // Old or locally collected-only records remain available locally,
                    // but cannot ride a later consent grant into the cloud.
                    if (record.cloudConsentGeneration == null || record.cloudConsentGeneration != activeGeneration) continue
                    if (record.idempotencyKey.isNullOrBlank()) {
                        dao.assignIdempotencyKeyIfMissing(record.id, UUID.randomUUID().toString())
                    }
                    val domain = dao.getUsageById(record.id)?.toDomain()
                        ?: continue
                    cloudAccess.withConsent(ConsentPurpose.DEVICE_USAGE) {
                        if (cloudAccess.deviceUsageConsentGeneration() != activeGeneration) throw ConsentRequiredException()
                        if (guardianGate != null && !guardianGate()) throw ConsentRequiredException()
                        requireUsageAccess()
                        api.uploadUsage(domain.toDto())
                    }
                    dao.markAsSynced(record.id)
                    syncedCount++
                }
                AppLogger.i("UsageRepository", "Synced $syncedCount pending usage records to server.")
                Resource.Success(syncedCount)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                AppLogger.e("UsageRepository", "Error syncing pending usage", e)
                Resource.Error(ErrorHandler.parseError(e), e)
            }
        }

    override suspend fun uploadUsage(usage: DeviceUsageSummary): Resource<Map<String, Int>> =
        withContext(dispatchers.io) {
            if (GuardianPreferences.isDataDeletionPending(context)) {
                return@withContext Resource.Error("Usage sync is disabled while confirmed deletion cleanup is incomplete.")
            }
            if (!GuardianPreferences.hasUsageAccess(context)) {
                return@withContext Resource.Error("Usage sync requires Usage Access in Android Settings.")
            }
            try {
                if (!cloudAccess.hasLocalConsent(ConsentPurpose.DEVICE_USAGE)) throw ConsentRequiredException()
                val idempotencyKey = usage.idempotencyKey ?: UUID.randomUUID().toString()
                val generation = cloudAccess.deviceUsageConsentGeneration()
                if (usage.id <= 0) {
                    when (val pendingSync = syncPendingUsage()) {
                        is Resource.Error -> return@withContext pendingSync
                        is Resource.Success, Resource.Loading -> Unit
                    }
                    val previous = dao.getUsageByIdempotencyKey(idempotencyKey)
                    if (previous?.isSynced == true) {
                        return@withContext Resource.Success(mapOf("id" to previous.id.toInt()))
                    }
                }
                val stored = if (usage.id > 0) {
                    dao.getUsageById(usage.id)
                } else {
                    dao.getUsageByIdempotencyKey(idempotencyKey) ?: run {
                        requireUsageAccess()
                        val id = dao.insertUsage(
                            usage.copy(idempotencyKey = idempotencyKey).toEntity(isSynced = false)
                                .copy(cloudConsentGeneration = generation)
                        )
                        dao.getUsageById(id)
                    }
                }
                if (stored?.cloudConsentGeneration == null || stored.cloudConsentGeneration != generation) throw ConsentRequiredException()
                if (stored.idempotencyKey.isNullOrBlank()) dao.assignIdempotencyKeyIfMissing(stored.id, UUID.randomUUID().toString())
                val ready = dao.getUsageById(stored.id) ?: throw IllegalStateException("Usage record disappeared before upload.")
                val result = cloudAccess.withConsent(ConsentPurpose.DEVICE_USAGE) {
                    if (cloudAccess.deviceUsageConsentGeneration() != generation) throw ConsentRequiredException()
                    requireUsageAccess()
                    api.uploadUsage(ready.toDomain().toDto())
                }
                dao.markAsSynced(ready.id)
                Resource.Success(result)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                AppLogger.e("UsageRepository", "Direct upload of usage failed", e)
                Resource.Error(ErrorHandler.parseError(e), e)
            }
        }

    private fun requireUsageAccess() {
        if (GuardianPreferences.isDataDeletionPending(context) || !GuardianPreferences.hasUsageAccess(context)) {
            throw ConsentRequiredException()
        }
    }
}
