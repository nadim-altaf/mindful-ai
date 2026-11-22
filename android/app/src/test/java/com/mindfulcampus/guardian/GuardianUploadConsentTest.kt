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
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class GuardianUploadConsentTest {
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
}
