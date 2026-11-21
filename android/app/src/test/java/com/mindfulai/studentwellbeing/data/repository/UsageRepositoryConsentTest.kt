package com.mindfulai.studentwellbeing.data.repository

import com.mindfulai.studentwellbeing.core.common.DispatcherProvider
import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.core.consent.ConsentAwareCloudAccess
import com.mindfulai.studentwellbeing.core.consent.ConsentRequiredException
import com.mindfulai.studentwellbeing.data.local.dao.DeviceUsageDao
import com.mindfulai.studentwellbeing.data.local.entity.DeviceUsageEntity
import com.mindfulai.studentwellbeing.data.remote.MindfulAiApi
import com.mindfulai.studentwellbeing.domain.model.DeviceUsageSummary
import com.mindfulai.studentwellbeing.domain.model.ConsentPurpose
import io.mockk.coVerify
import io.mockk.coEvery
import io.mockk.mockk
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertTrue
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class UsageRepositoryConsentTest {
    private val dispatcher = StandardTestDispatcher()
    private val dispatchers = object : DispatcherProvider {
        override val main: CoroutineDispatcher get() = dispatcher
        override val io: CoroutineDispatcher get() = dispatcher
        override val default: CoroutineDispatcher get() = dispatcher
        override val unconfined: CoroutineDispatcher get() = dispatcher
    }

    @Test
    fun uploadAndPendingSyncAreBlockedWithoutConsent() = runTest(dispatcher) {
        val api = mockk<MindfulAiApi>(relaxed = true)
        val dao = mockk<DeviceUsageDao>(relaxed = true)
        val cloudAccess = mockk<ConsentAwareCloudAccess>()
        coEvery { cloudAccess.hasLocalConsent(ConsentPurpose.DEVICE_USAGE) } returns false
        coEvery { cloudAccess.withConsent(ConsentPurpose.DEVICE_USAGE, any<suspend () -> Map<String, Int>>()) } throws ConsentRequiredException()
        val repository = UsageRepositoryImpl(api, dao, cloudAccess, dispatchers)
        val usage = DeviceUsageSummary(
            capturedAt = "2026-11-17T00:00:00Z",
            totalMinutes = 10,
            socialMinutes = 2,
            appBreakdown = emptyMap()
        )

        assertTrue(repository.uploadUsage(usage) is Resource.Error)
        assertTrue(repository.syncPendingUsage() is Resource.Error)
        coVerify(exactly = 0) { api.uploadUsage(any()) }
        coVerify(exactly = 0) { dao.getUnsyncedUsage() }
    }

    @Test
    fun pendingUploadStopsWhenConsentIsWithdrawnBetweenRecords() = runTest(dispatcher) {
        val api = mockk<MindfulAiApi>()
        val dao = mockk<DeviceUsageDao>()
        val cloudAccess = mockk<ConsentAwareCloudAccess>()
        val records = listOf(
            DeviceUsageEntity(id = 1, capturedAt = "2026-11-16T00:00:00Z", totalMinutes = 10, socialMinutes = 2, appBreakdown = emptyMap(), cloudConsentGeneration = 0L),
            DeviceUsageEntity(id = 2, capturedAt = "2026-11-17T00:00:00Z", totalMinutes = 12, socialMinutes = 3, appBreakdown = emptyMap(), cloudConsentGeneration = 0L)
        )
        coEvery { cloudAccess.hasLocalConsent(ConsentPurpose.DEVICE_USAGE) } returns true
        coEvery { cloudAccess.deviceUsageConsentGeneration() } returns 0L
        coEvery { dao.getUnsyncedUsage() } returns records
        coEvery { api.uploadUsage(any()) } returns mapOf("accepted" to 1)
        var checks = 0
        coEvery { cloudAccess.withConsent(ConsentPurpose.DEVICE_USAGE, any<suspend () -> Map<String, Int>>()) } coAnswers {
            checks++
            if (checks == 1) (args[1] as suspend () -> Map<String, Int>).invoke()
            else throw ConsentRequiredException()
        }
        val repository = UsageRepositoryImpl(api, dao, cloudAccess, dispatchers)

        val result = repository.syncPendingUsage()

        assertTrue(result is Resource.Error)
        coVerify(exactly = 1) { api.uploadUsage(any()) }
        coVerify(exactly = 1) { dao.markAsSynced(1) }
        coVerify(exactly = 0) { dao.markAsSynced(2) }
    }

    @Test
    fun pendingRecordFromBeforeWithdrawalIsNotUploadedAfterReconsent() = runTest(dispatcher) {
        val api = mockk<MindfulAiApi>(relaxed = true)
        val dao = mockk<DeviceUsageDao>()
        val cloudAccess = mockk<ConsentAwareCloudAccess>()
        coEvery { cloudAccess.hasLocalConsent(ConsentPurpose.DEVICE_USAGE) } returns true
        coEvery { cloudAccess.deviceUsageConsentGeneration() } returns 2L
        coEvery { dao.getUnsyncedUsage() } returns listOf(
            DeviceUsageEntity(id = 7, capturedAt = "2026-11-16T00:00:00Z", totalMinutes = 10, socialMinutes = 2, appBreakdown = emptyMap(), cloudConsentGeneration = 1L)
        )
        val repository = UsageRepositoryImpl(api, dao, cloudAccess, dispatchers)

        val result = repository.syncPendingUsage()

        assertTrue(result is Resource.Success)
        coVerify(exactly = 0) { api.uploadUsage(any()) }
        coVerify(exactly = 0) { dao.markAsSynced(any()) }
    }
}
