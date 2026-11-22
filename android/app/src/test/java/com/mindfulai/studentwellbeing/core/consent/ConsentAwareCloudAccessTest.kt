package com.mindfulai.studentwellbeing.core.consent

import android.content.Context
import com.mindfulai.studentwellbeing.core.datastore.AppPreferences
import com.mindfulai.studentwellbeing.domain.model.ConsentPurpose
import io.mockk.coEvery
import io.mockk.coVerify
import io.mockk.every
import io.mockk.mockk
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ConsentAwareCloudAccessTest {
    private fun choices(vararg granted: ConsentPurpose) =
        ConsentPurpose.values().associateWith { it in granted }

    private fun access(initial: Set<ConsentPurpose>): Pair<ConsentAwareCloudAccess, MutableStateFlow<Map<ConsentPurpose, Boolean>>> {
        val stored = MutableStateFlow(choices(*initial.toTypedArray()))
        val preferences = mockk<AppPreferences>()
        every { preferences.consentChoicesFlow } returns stored
        coEvery { preferences.deviceUsageConsentGeneration() } returns 0L
        coEvery { preferences.advanceDeviceUsageConsentGeneration() } returns Unit
        coEvery { preferences.setConsentChoices(any()) } coAnswers { stored.value = args[0] as Map<ConsentPurpose, Boolean> }
        val cloud = object : ConsentAwareCloudAccess(mockk<Context>(relaxed = true), preferences) {
            override fun cancelGuardianWork() = Unit
        }
        return cloud to stored
    }

    @Test fun purposeGateDoesNotUseAnotherPurposeAndWithdrawalClosesOnlyThatPurpose() = runTest {
        val (access, stored) = access(setOf(ConsentPurpose.DEVICE_USAGE))
        assertFalse(access.hasLocalConsent(ConsentPurpose.CLOUD_COMPANION))
        assertTrue(access.hasLocalConsent(ConsentPurpose.DEVICE_USAGE))
        access.updateLocalChoices(stored.value + (ConsentPurpose.CLOUD_COMPANION to true))
        access.revokeLocalConsent(ConsentPurpose.DEVICE_USAGE)
        assertFalse(access.hasLocalConsent(ConsentPurpose.DEVICE_USAGE))
        assertTrue(access.hasLocalConsent(ConsentPurpose.CLOUD_COMPANION))
    }

    @Test fun withdrawalCancelsAnAlreadyRunningPurposeRequest() = runTest {
        val (access, _) = access(setOf(ConsentPurpose.CLOUD_COMPANION))
        val started = CompletableDeferred<Unit>()
        val request = launch {
            access.withConsent(ConsentPurpose.CLOUD_COMPANION) {
                started.complete(Unit)
                awaitCancellation()
            }
        }
        started.await()
        access.revokeLocalConsent(ConsentPurpose.CLOUD_COMPANION)
        request.join()
        assertTrue(request.isCancelled)
        assertFalse(access.hasLocalConsent(ConsentPurpose.CLOUD_COMPANION))
    }

    @Test fun deviceUsageWithdrawalAdvancesAuthorizationGeneration() = runTest {
        val stored = MutableStateFlow(choices(ConsentPurpose.DEVICE_USAGE))
        val preferences = mockk<AppPreferences>()
        every { preferences.consentChoicesFlow } returns stored
        coEvery { preferences.deviceUsageConsentGeneration() } returns 4L
        coEvery { preferences.advanceDeviceUsageConsentGeneration() } returns Unit
        coEvery { preferences.setConsentChoices(any()) } coAnswers { stored.value = args[0] as Map<ConsentPurpose, Boolean> }
        val access = object : ConsentAwareCloudAccess(mockk<Context>(relaxed = true), preferences) {
            override fun cancelGuardianWork() = Unit
        }

        access.revokeLocalConsent(ConsentPurpose.DEVICE_USAGE)

        coVerify(exactly = 1) { preferences.advanceDeviceUsageConsentGeneration() }
        assertFalse(access.hasLocalConsent(ConsentPurpose.DEVICE_USAGE))
    }
}
