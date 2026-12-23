package com.mindfulai.studentwellbeing.presentation.consent

import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.core.consent.ConsentAwareCloudAccess
import com.mindfulai.studentwellbeing.domain.model.ConsentPurpose
import com.mindfulai.studentwellbeing.domain.model.ConsentStatuses
import com.mindfulai.studentwellbeing.domain.model.PrivacyConsent
import com.mindfulai.studentwellbeing.domain.model.PurposeConsentStatus
import com.mindfulai.studentwellbeing.domain.usecase.CheckConsentUseCase
import com.mindfulai.studentwellbeing.domain.usecase.GiveConsentUseCase
import com.mindfulcampus.guardian.GuardianSyncScheduler
import io.mockk.coEvery
import io.mockk.coVerify
import io.mockk.mockk
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class ConsentViewModelTest {
    private val dispatcher = StandardTestDispatcher()
    private lateinit var check: CheckConsentUseCase
    private lateinit var give: GiveConsentUseCase
    private lateinit var access: ConsentAwareCloudAccess
    private lateinit var viewModel: ConsentViewModel

    @Before fun setUp() {
        Dispatchers.setMain(dispatcher)
        check = mockk()
        give = mockk()
        access = mockk(relaxed = true)
        val statuses: ConsentStatuses = ConsentPurpose.values().associateWith { PurposeConsentStatus() }
        coEvery { check() } returns Resource.Success(PrivacyConsent(consentActive = false, purposes = statuses))
        viewModel = ConsentViewModel(check, give, access, mockk(relaxed = true))
    }

    @After fun tearDown() = Dispatchers.resetMain()

    @Test fun selectiveChoicesAreSavedOnlyAfterServerConfirms() = runTest(dispatcher) {
        advanceUntilIdle()
        val choices = ConsentPurpose.values().associateWith { it == ConsentPurpose.CLOUD_COMPANION }
        val confirmed = choices.mapValues { PurposeConsentStatus(granted = it.value, explicitlySet = true) }
        coEvery { give(choices) } returns Resource.Success(confirmed)
        var continued = false
        viewModel.setChoice(ConsentPurpose.CLOUD_COMPANION, true)
        viewModel.continueWithSelectedChoices { continued = true }
        advanceUntilIdle()
        assertTrue(continued)
        assertEquals(choices, viewModel.uiState.value.choices)
        coVerify(exactly = 1) { access.updateLocalChoices(choices) }
    }

    @Test fun failedDeclineKeepsAllCloudPurposesDisabledAndShowsFailure() = runTest(dispatcher) {
        advanceUntilIdle()
        coEvery { give(any()) } returns Resource.Error("offline")
        var continued = false
        viewModel.declineAll { continued = true }
        advanceUntilIdle()
        assertFalse(continued)
        assertTrue(viewModel.uiState.value.errorMessage.orEmpty().contains("server could not record"))
        coVerify(exactly = 1) { access.revokeAllLocalConsent() }
    }

    @Test fun serverResponseThatDoesNotMatchChoicesDoesNotContinueOrEnablePurposes() = runTest(dispatcher) {
        advanceUntilIdle()
        val selected = ConsentPurpose.values().associateWith { it == ConsentPurpose.CLOUD_COMPANION }
        val declined = ConsentPurpose.values().associateWith { false }
        coEvery { give(selected) } returns Resource.Success(
            declined.mapValues { PurposeConsentStatus(granted = false, explicitlySet = true) }
        )
        var continued = false
        viewModel.setChoice(ConsentPurpose.CLOUD_COMPANION, true)
        viewModel.continueWithSelectedChoices { continued = true }
        advanceUntilIdle()
        assertFalse(continued)
        assertTrue(viewModel.uiState.value.errorMessage.orEmpty().contains("did not confirm"))
        coVerify(exactly = 1) { access.updateLocalChoices(declined) }
    }
}
