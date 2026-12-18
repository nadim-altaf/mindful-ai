package com.mindfulcampus.guardian

import android.content.Context
import com.mindfulai.studentwellbeing.core.consent.ConsentAwareCloudAccess
import com.mindfulai.studentwellbeing.core.consent.ConsentRequiredException
import com.mindfulai.studentwellbeing.core.datastore.AppPreferences
import com.mindfulai.studentwellbeing.domain.model.ConsentChoices
import com.mindfulai.studentwellbeing.domain.model.ConsentPurpose
import io.mockk.coEvery
import io.mockk.coVerify
import io.mockk.mockk
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.launch
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class GuardianUploadConsentTest {
    @Test fun usageQueriesAreSkippedUnlessStrictGuardianEnforcementCanAct() {
        assertFalse(GuardianPreferences.shouldQueryUsageForEnforcement(GuardianMode.OFF, true, true))
        assertFalse(GuardianPreferences.shouldQueryUsageForEnforcement(GuardianMode.FOCUS, false, true))
        assertFalse(GuardianPreferences.shouldQueryUsageForEnforcement(GuardianMode.FOCUS, true, false))
        assertTrue(GuardianPreferences.shouldQueryUsageForEnforcement(GuardianMode.FOCUS, true, true))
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
            withGuardianUploadConsent(access) {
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
        assertFalse(GuardianPreferences.mayRunSync(deletionPending = true, deviceUsageConsent = true))
        assertFalse(GuardianPreferences.mayRunSync(deletionPending = true, deviceUsageConsent = false))
        assertTrue(GuardianPreferences.mayRunSync(deletionPending = false, deviceUsageConsent = true))
        assertFalse(GuardianPreferences.mayRunSync(deletionPending = false, deviceUsageConsent = false))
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
            withGuardianUploadConsent(access) {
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
