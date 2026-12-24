package com.mindfulai.studentwellbeing.data.repository

import android.content.Context
import com.mindfulcampus.guardian.GuardianPreferences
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
import io.mockk.every
import io.mockk.mockk
import io.mockk.mockkObject
import io.mockk.unmockkObject
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertTrue
import org.junit.After
import org.junit.Before
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class UsageRepositoryConsentTest {
    private val context = mockk<Context>(relaxed = true)
    private val dispatcher = StandardTestDispatcher()
    private val dispatchers = object : DispatcherProvider {
        override val main: CoroutineDispatcher get() = dispatcher
        override val io: CoroutineDispatcher get() = dispatcher
        override val default: CoroutineDispatcher get() = dispatcher
        override val unconfined: CoroutineDispatcher get() = dispatcher
    }

    @Before
    fun setUp() {
        mockkObject(GuardianPreferences)
        every { GuardianPreferences.isDataDeletionPending(context) } returns false
        every { GuardianPreferences.hasUsageAccess(context) } returns true
    }

    @After
    fun tearDown() {
        unmockkObject(GuardianPreferences)
    }

    @Test
    fun uploadAndPendingSyncAreBlockedWithoutConsent() = runTest(dispatcher) {
        val api = mockk<MindfulAiApi>(relaxed = true)
        val dao = mockk<DeviceUsageDao>(relaxed = true)
        val cloudAccess = mockk<ConsentAwareCloudAccess>()
        coEvery { cloudAccess.hasLocalConsent(ConsentPurpose.DEVICE_USAGE) } returns false
        coEvery { cloudAccess.withConsent(ConsentPurpose.DEVICE_USAGE, any<suspend () -> Map<String, Int>>()) } throws ConsentRequiredException()
        val repository = UsageRepositoryImpl(context, api, dao, cloudAccess, dispatchers)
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
        coEvery { dao.getUsageById(1) } returns records[0]
        coEvery { dao.getUsageById(2) } returns records[1]
        coEvery { api.uploadUsage(any()) } returns mapOf("accepted" to 1)
        var checks = 0
        coEvery { cloudAccess.withConsent(ConsentPurpose.DEVICE_USAGE, any<suspend () -> Map<String, Int>>()) } coAnswers {
            checks++
            if (checks == 1) (args[1] as suspend () -> Map<String, Int>).invoke()
            else throw ConsentRequiredException()
        }
        val repository = UsageRepositoryImpl(context, api, dao, cloudAccess, dispatchers)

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
        val repository = UsageRepositoryImpl(context, api, dao, cloudAccess, dispatchers)

        val result = repository.syncPendingUsage()

        assertTrue(result is Resource.Success)
        coVerify(exactly = 0) { api.uploadUsage(any()) }
        coVerify(exactly = 0) { dao.markAsSynced(any()) }
    }

    @Test
    fun guardianGateIsRecheckedBeforeEachPendingUpload() = runTest(dispatcher) {
        val api = mockk<MindfulAiApi>()
        val dao = mockk<DeviceUsageDao>(relaxed = true)
        val cloud = mockk<ConsentAwareCloudAccess>()
        val records = (1L..2L).map {
            DeviceUsageEntity(id = it, capturedAt = "2026-12-18T00:00:00Z",
                totalMinutes = 10, socialMinutes = 2, appBreakdown = emptyMap(), cloudConsentGeneration = 4L)
        }
        coEvery { cloud.hasLocalConsent(ConsentPurpose.DEVICE_USAGE) } returns true
        coEvery { cloud.deviceUsageConsentGeneration() } returns 4L
        coEvery { dao.getUnsyncedUsage() } returns records
        coEvery { dao.getUsageById(any()) } answers {
            val id = args[0] as Long
            records.first { it.id == id }
        }
        coEvery { cloud.withConsent(ConsentPurpose.DEVICE_USAGE, any<suspend () -> Map<String, Int>>()) } coAnswers {
            (args[1] as suspend () -> Map<String, Int>).invoke()
        }
        coEvery { api.uploadUsage(any()) } returns mapOf("id" to 1)
        var checks = 0
        val repository = UsageRepositoryImpl(context, api, dao, cloud, dispatchers)
        val result = repository.syncPendingUsage { ++checks == 1 }
        assertTrue(result is Resource.Error)
        coVerify(exactly = 1) { api.uploadUsage(any()) }
        coVerify(exactly = 1) { dao.markAsSynced(1) }
        coVerify(exactly = 0) { dao.markAsSynced(2) }
    }

    @Test
    fun deletionPendingBlocksLocalCollectionAndCloudUploadBeforeRepositoryAccess() = runTest(dispatcher) {
        every { GuardianPreferences.isDataDeletionPending(context) } returns true
        val api = mockk<MindfulAiApi>(relaxed = true)
        val dao = mockk<DeviceUsageDao>(relaxed = true)
        val cloudAccess = mockk<ConsentAwareCloudAccess>(relaxed = true)
        val repository = UsageRepositoryImpl(context, api, dao, cloudAccess, dispatchers)
        val usage = DeviceUsageSummary(
            capturedAt = "2026-12-18T00:00:00Z",
            totalMinutes = 10,
            socialMinutes = 2,
            appBreakdown = emptyMap()
        )

        assertTrue(repository.recordDeviceUsage(usage) is Resource.Error)
        assertTrue(repository.syncPendingUsage() is Resource.Error)
        assertTrue(repository.uploadUsage(usage) is Resource.Error)
        coVerify(exactly = 0) { dao.insertUsage(any()) }
        coVerify(exactly = 0) { dao.getUnsyncedUsage() }
        coVerify(exactly = 0) { api.uploadUsage(any()) }
    }

    @Test
    fun localUsageCollectionIsBlockedWithoutAndroidUsageAccess() = runTest(dispatcher) {
        every { GuardianPreferences.isDataDeletionPending(context) } returns false
        every { GuardianPreferences.hasUsageAccess(context) } returns false
        val api = mockk<MindfulAiApi>(relaxed = true)
        val dao = mockk<DeviceUsageDao>(relaxed = true)
        val repository = UsageRepositoryImpl(context, api, dao, mockk(relaxed = true), dispatchers)
        val usage = DeviceUsageSummary(
            capturedAt = "2026-12-18T00:00:00Z",
            totalMinutes = 10,
            socialMinutes = 2,
            appBreakdown = emptyMap()
        )

        assertTrue(repository.recordDeviceUsage(usage) is Resource.Error)
        assertTrue(repository.uploadUsage(usage) is Resource.Error)
        assertTrue(repository.syncPendingUsage() is Resource.Error)
        coVerify(exactly = 0) { api.uploadUsage(any()) }
        coVerify(exactly = 0) { dao.insertUsage(any()) }
    }

    @Test
    fun revocationDuringLookupStopsDirectUpload() = verifyGateChangeDuringLookup(deleting = false)

    @Test
    fun deletionDuringLookupStopsDirectUpload() = verifyGateChangeDuringLookup(deleting = true)

    private fun verifyGateChangeDuringLookup(deleting: Boolean) = runTest(dispatcher) {
        val api = mockk<MindfulAiApi>(relaxed = true)
        val dao = mockk<DeviceUsageDao>(relaxed = true)
        val cloud = mockk<ConsentAwareCloudAccess>()
        val usage = DeviceUsageSummary(1L, "2026-12-18T00:00:00Z", 12, 4, emptyMap())
        var lookedUp = false
        every { GuardianPreferences.hasUsageAccess(context) } answers { deleting || !lookedUp }
        every { GuardianPreferences.isDataDeletionPending(context) } answers { deleting && lookedUp }
        coEvery { cloud.hasLocalConsent(ConsentPurpose.DEVICE_USAGE) } returns true
        coEvery { cloud.deviceUsageConsentGeneration() } returns 1L
        coEvery { dao.getUsageById(1L) } answers {
            lookedUp = true
            DeviceUsageEntity(id = 1L, capturedAt = usage.capturedAt, totalMinutes = 12,
                socialMinutes = 4, appBreakdown = emptyMap(), cloudConsentGeneration = 1L,
                idempotencyKey = usage.idempotencyKey)
        }
        coEvery { cloud.withConsent(ConsentPurpose.DEVICE_USAGE, any<suspend () -> Map<String, Int>>()) } coAnswers {
            (args[1] as suspend () -> Map<String, Int>).invoke()
        }
        val result = UsageRepositoryImpl(context, api, dao, cloud, dispatchers).uploadUsage(usage)
        assertTrue(lookedUp)
        assertTrue(result is Resource.Error && result.cause is ConsentRequiredException)
        coVerify(exactly = 0) { api.uploadUsage(any()) }
        coVerify(exactly = 0) { dao.markAsSynced(any()) }
    }

    @Test
    fun failedUploadRetryReusesPersistedIdempotencyKeyAndMarksOriginalRecordSynced() = runTest(dispatcher) {
        val api = mockk<MindfulAiApi>()
        val dao = mockk<DeviceUsageDao>()
        val cloudAccess = mockk<ConsentAwareCloudAccess>()
        var stored: DeviceUsageEntity? = null
        val sentKeys = mutableListOf<String>()
        coEvery { cloudAccess.hasLocalConsent(ConsentPurpose.DEVICE_USAGE) } returns true
        coEvery { cloudAccess.deviceUsageConsentGeneration() } returns 3L
        coEvery { dao.insertUsage(any()) } coAnswers {
            stored = (args[0] as DeviceUsageEntity).copy(id = 41)
            41L
        }
        coEvery { dao.getUsageById(41) } answers { stored }
        coEvery { dao.getUsageByIdempotencyKey(any()) } answers { stored }
        coEvery { dao.getUnsyncedUsage() } answers { listOfNotNull(stored) }
        coEvery { dao.markAsSynced(41) } coAnswers {
            stored = stored?.copy(isSynced = true)
            Unit
        }
        coEvery { api.uploadUsage(any()) } coAnswers {
            sentKeys += (args[0] as com.mindfulai.studentwellbeing.data.remote.dto.DeviceUsageSummaryRequestDto).idempotencyKey
            if (sentKeys.size == 1) throw java.io.IOException("simulated response loss")
            mapOf("id" to 8)
        }
        coEvery {
            cloudAccess.withConsent(
                ConsentPurpose.DEVICE_USAGE,
                any<suspend () -> Map<String, Int>>()
            )
        } coAnswers { (args[1] as suspend () -> Map<String, Int>).invoke() }
        val repository = UsageRepositoryImpl(context, api, dao, cloudAccess, dispatchers)
        val usage = DeviceUsageSummary(
            capturedAt = "2026-12-18T00:00:00Z",
            totalMinutes = 12,
            socialMinutes = 4,
            appBreakdown = mapOf("com.example.video" to 4),
            idempotencyKey = "0a51b174-e0d2-49db-8ce6-9c4c06cd8df9"
        )

        assertTrue(repository.uploadUsage(usage) is Resource.Error)
        // Retrying the same UI operation drains the persisted row using its original key.
        assertTrue(repository.uploadUsage(usage) is Resource.Success)
        assertTrue(sentKeys.size == 2 && sentKeys[0] == sentKeys[1])
        coVerify(exactly = 1) { dao.insertUsage(any()) }
        coVerify(exactly = 1) { dao.markAsSynced(41) }
    }
}
