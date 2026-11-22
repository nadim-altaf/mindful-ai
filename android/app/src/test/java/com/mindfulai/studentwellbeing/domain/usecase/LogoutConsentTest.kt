package com.mindfulai.studentwellbeing.domain.usecase

import android.content.Context
import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.core.consent.ConsentAwareCloudAccess
import com.mindfulai.studentwellbeing.core.datastore.AppPreferences
import com.mindfulai.studentwellbeing.domain.repository.AuthRepository
import com.mindfulai.studentwellbeing.domain.model.ConsentChoices
import com.mindfulai.studentwellbeing.domain.model.ConsentPurpose
import io.mockk.coEvery
import io.mockk.coVerify
import io.mockk.every
import io.mockk.mockk
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class LogoutConsentTest {
    @Test fun logoutDisablesConsentUntilExplicitlyGrantedAgain() = runTest {
        val storedConsent = MutableStateFlow<ConsentChoices>(ConsentPurpose.values().associateWith { true })
        val preferences = mockk<AppPreferences>()
        every { preferences.consentChoicesFlow } returns storedConsent
        coEvery { preferences.deviceUsageConsentGeneration() } returns 0L
        coEvery { preferences.advanceDeviceUsageConsentGeneration() } returns Unit
        coEvery { preferences.setConsentChoices(any()) } coAnswers { storedConsent.value = args[0] as ConsentChoices }
        val access = object : ConsentAwareCloudAccess(mockk<Context>(relaxed = true), preferences) {
            override fun cancelGuardianWork() = Unit
        }
        val auth = mockk<AuthRepository>()
        coEvery { auth.logout() } returns Resource.Success(Unit)
        val useCase = LogoutUseCase(auth, access)

        useCase()

        assertFalse(access.hasLocalConsent(ConsentPurpose.DEVICE_USAGE))
        coVerify(exactly = 1) { auth.logout() }
        assertTrue(ConsentPurpose.values().none { storedConsent.value[it] == true })
    }
}
