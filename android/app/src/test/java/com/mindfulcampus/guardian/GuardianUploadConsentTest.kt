package com.mindfulcampus.guardian

import android.content.Context
import com.mindfulai.studentwellbeing.core.consent.ConsentAwareCloudAccess
import com.mindfulai.studentwellbeing.core.consent.ConsentRequiredException
import com.mindfulai.studentwellbeing.core.datastore.AppPreferences
import com.mindfulai.studentwellbeing.domain.model.ConsentChoices
import com.mindfulai.studentwellbeing.domain.model.ConsentPurpose
import io.mockk.coEvery
import io.mockk.coVerify
import io.mockk.every
import io.mockk.mockk
import io.mockk.mockkObject
import io.mockk.unmockkObject
import io.mockk.verify
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.launch
import org.junit.Assert.assertFalse
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import androidx.work.ExistingPeriodicWorkPolicy

class GuardianUploadConsentTest {
    @Test fun usageQueriesAreSkippedUnlessStrictGuardianEnforcementCanAct() {
        assertFalse(GuardianPreferences.shouldQueryUsageForEnforcement(GuardianMode.OFF, true, true, true, false))
        assertFalse(GuardianPreferences.shouldQueryUsageForEnforcement(GuardianMode.FOCUS, false, true, true, false))
        assertFalse(GuardianPreferences.shouldQueryUsageForEnforcement(GuardianMode.FOCUS, true, false, true, false))
        assertFalse(GuardianPreferences.shouldQueryUsageForEnforcement(GuardianMode.FOCUS, true, true, false, false))
        assertFalse(GuardianPreferences.shouldQueryUsageForEnforcement(GuardianMode.FOCUS, true, true, true, true))
        assertTrue(GuardianPreferences.shouldQueryUsageForEnforcement(GuardianMode.FOCUS, true, true, true, false))
    }

    @Test fun disablingAccessibilityStopsEnforcementEvenWithUsageAccess() {
        val context = mockk<Context>()
        mockkObject(GuardianPreferences)
        try {
            every { GuardianPreferences.mode(context) } returns GuardianMode.FOCUS
            every { GuardianPreferences.strictMode(context) } returns true
            every { GuardianPreferences.blockedPackages(context) } returns setOf("test.app")
            every { GuardianPreferences.hasUsageAccess(context) } returns true
            every { GuardianPreferences.isDataDeletionPending(context) } returns false
            every { GuardianPreferences.hasAccessibilityServiceEnabled(context) } returnsMany listOf(true, false)
            assertTrue(GuardianPreferences.canEnforce(context, "test.app"))
            assertFalse(GuardianPreferences.canEnforce(context, "test.app"))
        } finally {
            unmockkObject(GuardianPreferences)
        }
    }

    @Test fun usageStatsRepositoryDoesNotQueryThePlatformWithoutUsageAccess() {
        val context = mockk<Context>(relaxed = true)
        mockkObject(GuardianPreferences)
        try {
            every { GuardianPreferences.hasUsageAccess(context) } returns false
            every { GuardianPreferences.isDataDeletionPending(context) } returns false

            val snapshot = UsageStatsRepository(context).today()

            assertTrue(snapshot.apps.isEmpty())
            assertEquals(0L, snapshot.totalMinutes)
            every { GuardianPreferences.hasUsageAccess(context) } returns true
            every { GuardianPreferences.isDataDeletionPending(context) } returns true
            assertTrue(UsageStatsRepository(context).today().apps.isEmpty())
            verify(exactly = 0) { context.getSystemService(Context.USAGE_STATS_SERVICE) }
        } finally {
            unmockkObject(GuardianPreferences)
        }
    }

    @Test fun usageCollectionAndSyncRequirePermissionConsentAndNoDeletionGate() {
        assertFalse(GuardianPreferences.mayReadUsage(hasUsageAccess = false, deletionPending = false))
        assertFalse(GuardianPreferences.mayReadUsage(hasUsageAccess = true, deletionPending = true))
        assertTrue(GuardianPreferences.mayReadUsage(hasUsageAccess = true, deletionPending = false))

        assertFalse(GuardianPreferences.mayRunSync(true, true, true, true, true))
        assertFalse(GuardianPreferences.mayRunSync(false, false, true, true, true))
        assertFalse(GuardianPreferences.mayRunSync(false, true, false, true, true))
        assertFalse(GuardianPreferences.mayRunSync(false, true, true, false, true))
        assertFalse(GuardianPreferences.mayRunSync(false, true, true, true, false))
        assertTrue(GuardianPreferences.mayRunSync(false, true, true, true, true))
    }

    @Test fun backgroundSchedulingRequiresBothMainSessionTokens() {
        assertFalse(hasMainAuthSession(null, null))
        assertFalse(hasMainAuthSession("encrypted-store-access-token", null))
        assertFalse(hasMainAuthSession(null, "encrypted-store-refresh-token"))
        assertTrue(hasMainAuthSession("decrypted-access-token", "decrypted-refresh-token"))
    }

    @Test fun periodicSyncRequiresExplicitGuardianEnablementAndUniqueWorkUsesOneName() {
        assertFalse(GuardianPreferences.mayScheduleSync(false, true, true, true, guardianEnabled = false))
        assertTrue(GuardianPreferences.mayScheduleSync(false, true, true, true, guardianEnabled = true))
        assertEquals("guardian-usage-sync", ConsentAwareCloudAccess.GUARDIAN_SYNC_WORK_NAME)
        assertEquals(ExistingPeriodicWorkPolicy.KEEP, GuardianPreferences.PERIODIC_SYNC_EXISTING_POLICY)
        assertEquals(6L, GuardianPreferences.PERIODIC_SYNC_INTERVAL_HOURS)
    }

    @Test fun transientRetryCountIsCappedBeforeTheNextPeriodicRun() {
        assertTrue(GuardianPreferences.shouldRetryTransientFailure(0))
        assertTrue(GuardianPreferences.shouldRetryTransientFailure(2))
        assertFalse(GuardianPreferences.shouldRetryTransientFailure(GuardianPreferences.MAX_TRANSIENT_RETRIES))
        assertFalse(GuardianPreferences.shouldRetryTransientFailure(-1))
    }

    @Test fun guardianUploadIsSkippedAfterWithdrawalAndPeriodicWorkIsCancelled() = runTest {
        val storedConsent = MutableStateFlow<ConsentChoices>(ConsentPurpose.values().associateWith { true })
        val preferences = mockk<AppPreferences>()
        io.mockk.every { preferences.consentChoicesFlow } returns storedConsent
        coEvery { preferences.deviceUsageConsentGeneration() } returns 0L
        coEvery { preferences.advanceDeviceUsageConsentGeneration() } returns Unit
        coEvery { preferences.setConsentChoices(any()) } coAnswers { storedConsent.value = args[0] as ConsentChoices }
        var periodicWorkCancelled = false
        val access = object : ConsentAwareCloudAccess(mockk<Context>(relaxed = true), preferences) {
            override fun cancelGuardianWork() { periodicWorkCancelled = true }
        }
        access.revokeLocalConsent(ConsentPurpose.DEVICE_USAGE)
        var uploadCalled = false

        try {
            access.withConsent(ConsentPurpose.DEVICE_USAGE) {
                uploadCalled = true
            }
        } catch (_: ConsentRequiredException) {
            // The worker observed withdrawal before its upload callback.
        }

        assertFalse(uploadCalled)
        assertTrue(periodicWorkCancelled)
        assertFalse(access.hasLocalConsent(ConsentPurpose.DEVICE_USAGE))
        assertTrue(storedConsent.value[ConsentPurpose.CLOUD_COMPANION] == true)
        coVerify(exactly = 1) { preferences.setConsentChoices(any()) }
    }

    @Test fun deletionPendingBlocksGuardianSyncEvenIfStaleConsentIsStillPresent() {
        assertFalse(GuardianPreferences.mayRunSync(true, true, true, true))
        assertFalse(GuardianPreferences.mayRunSync(true, false, true, true))
        assertTrue(GuardianPreferences.mayRunSync(false, true, true, true))
        assertFalse(GuardianPreferences.mayRunSync(false, false, true, true))
    }

    @Test fun deletingDataCancelsPeriodicWorkAndAnInFlightGuardianUpload() = runTest {
        val storedConsent = MutableStateFlow<ConsentChoices>(ConsentPurpose.values().associateWith { true })
        val preferences = mockk<AppPreferences>()
        io.mockk.every { preferences.consentChoicesFlow } returns storedConsent
        coEvery { preferences.deviceUsageConsentGeneration() } returns 0L
        coEvery { preferences.advanceDeviceUsageConsentGeneration() } returns Unit
        coEvery { preferences.setConsentChoices(any()) } coAnswers { storedConsent.value = args[0] as ConsentChoices }
        var periodicWorkCancelled = false
        val access = object : ConsentAwareCloudAccess(mockk<Context>(relaxed = true), preferences) {
            override fun cancelGuardianWork() { periodicWorkCancelled = true }
        }
        val uploadStarted = CompletableDeferred<Unit>()
        val upload = launch {
            access.withConsent(ConsentPurpose.DEVICE_USAGE) {
                uploadStarted.complete(Unit)
                awaitCancellation()
            }
        }
        uploadStarted.await()

        access.revokeAllLocalConsent()
        upload.join()

        assertTrue(periodicWorkCancelled)
        assertTrue(upload.isCancelled)
        assertFalse(access.hasLocalConsent(ConsentPurpose.DEVICE_USAGE))
        assertFalse(access.hasLocalConsent(ConsentPurpose.CLOUD_COMPANION))
    }
}
