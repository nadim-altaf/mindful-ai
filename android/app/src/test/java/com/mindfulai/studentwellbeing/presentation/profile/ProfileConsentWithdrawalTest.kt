package com.mindfulai.studentwellbeing.presentation.profile

import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.core.consent.ConsentAwareCloudAccess
import com.mindfulai.studentwellbeing.core.datastore.AppPreferences
import com.mindfulai.studentwellbeing.domain.model.PrivacyConsent
import com.mindfulai.studentwellbeing.domain.model.ConsentPurpose
import com.mindfulai.studentwellbeing.domain.model.PurposeConsentStatus
import com.mindfulai.studentwellbeing.domain.model.ConsentChoices
import com.mindfulai.studentwellbeing.domain.repository.AuthRepository
import com.mindfulai.studentwellbeing.domain.model.DataDeletionResult
import com.mindfulai.studentwellbeing.domain.usecase.DeleteMyDataUseCase
import com.mindfulai.studentwellbeing.domain.usecase.CheckConsentUseCase
import com.mindfulai.studentwellbeing.domain.usecase.LogoutUseCase
import com.mindfulai.studentwellbeing.domain.usecase.UpdateConsentPurposeUseCase
import com.mindfulai.studentwellbeing.domain.usecase.WithdrawConsentUseCase
import io.mockk.coEvery
import io.mockk.coVerify
import io.mockk.every
import io.mockk.mockk
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.After
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class ProfileConsentWithdrawalTest {
    private val dispatcher = StandardTestDispatcher()
    private lateinit var auth: AuthRepository
    private lateinit var checkConsent: CheckConsentUseCase
    private lateinit var logout: LogoutUseCase
    private lateinit var updatePurpose: UpdateConsentPurposeUseCase
    private lateinit var withdraw: WithdrawConsentUseCase
    private lateinit var preferences: AppPreferences
    private lateinit var cloudAccess: ConsentAwareCloudAccess
    private lateinit var deleteMyData: DeleteMyDataUseCase
    private lateinit var viewModel: ProfileViewModel

    @Before fun setUp() {
        Dispatchers.setMain(dispatcher)
        auth = mockk()
        checkConsent = mockk()
        logout = mockk()
        updatePurpose = mockk()
        withdraw = mockk()
        preferences = mockk()
        cloudAccess = mockk(relaxed = true)
        deleteMyData = mockk()
        every { auth.userEmail } returns flowOf("student@example.edu")
        every { auth.userRole } returns flowOf("student")
        val allChoices: ConsentChoices = ConsentPurpose.values().associateWith { true }
        every { preferences.consentChoicesFlow } returns flowOf(allChoices)
        coEvery { preferences.setConsentChoices(any()) } returns Unit
        val allStatuses = allChoices.mapValues { PurposeConsentStatus(granted = true, explicitlySet = true) }
        coEvery { checkConsent() } returns Resource.Success(PrivacyConsent(consentActive = true, purposes = allStatuses))
        viewModel = ProfileViewModel(auth, checkConsent, updatePurpose, logout, withdraw, preferences, cloudAccess, deleteMyData)
    }

    @After fun tearDown() = Dispatchers.resetMain()

    @Test fun withdrawalShowsRevokedOnlyAfterServerConfirmsAndKeepsLocalGateClosed() = runTest(dispatcher) {
        coEvery { withdraw(ConsentPurpose.WELLBEING_ASSESSMENTS) } returns Resource.Success(
            ConsentPurpose.values().associateWith { PurposeConsentStatus(granted = false, explicitlySet = true) }
        )
        advanceUntilIdle()

        viewModel.updatePurposeConsent(ConsentPurpose.WELLBEING_ASSESSMENTS, false)
        advanceUntilIdle()

        assertFalse(viewModel.uiState.value.localChoices[ConsentPurpose.WELLBEING_ASSESSMENTS] == true)
        assertFalse(viewModel.uiState.value.isWithdrawalPending)
        assertFalse(viewModel.uiState.value.privacyStatus!!.purposes[ConsentPurpose.WELLBEING_ASSESSMENTS]?.granted == true)
        assertNull(viewModel.uiState.value.withdrawalError)
        coVerify(exactly = 1) { cloudAccess.closePurposes(setOf(ConsentPurpose.WELLBEING_ASSESSMENTS)) }
    }

    @Test fun failedWithdrawalIsVisibleAndRetryCanConfirmSuccess() = runTest(dispatcher) {
        coEvery { withdraw(ConsentPurpose.WELLBEING_ASSESSMENTS) } returns Resource.Error("offline") andThen Resource.Success(
            ConsentPurpose.values().associateWith { PurposeConsentStatus(granted = false, explicitlySet = true) }
        )
        advanceUntilIdle()

        viewModel.updatePurposeConsent(ConsentPurpose.WELLBEING_ASSESSMENTS, false)
        advanceUntilIdle()
        assertNotNull(viewModel.uiState.value.withdrawalError)
        assertTrue(viewModel.uiState.value.privacyStatus!!.purposes[ConsentPurpose.WELLBEING_ASSESSMENTS]?.granted == true)
        assertFalse(viewModel.uiState.value.localChoices[ConsentPurpose.WELLBEING_ASSESSMENTS] == true)

        viewModel.retryPurposeUpdate(ConsentPurpose.WELLBEING_ASSESSMENTS)
        advanceUntilIdle()

        assertNull(viewModel.uiState.value.withdrawalError)
        assertFalse(viewModel.uiState.value.privacyStatus!!.purposes[ConsentPurpose.WELLBEING_ASSESSMENTS]?.granted == true)
        assertFalse(viewModel.uiState.value.localChoices[ConsentPurpose.WELLBEING_ASSESSMENTS] == true)
        coVerify(exactly = 2) { withdraw(ConsentPurpose.WELLBEING_ASSESSMENTS) }
    }

    @Test fun dataDeletionFailureKeepsSessionAndDoesNotNavigateAway() = runTest(dispatcher) {
        coEvery { deleteMyData() } returns Resource.Error("offline")
        advanceUntilIdle()
        var navigated = false

        viewModel.deleteMyData { navigated = true }
        advanceUntilIdle()

        assertFalse(navigated)
        assertFalse(viewModel.uiState.value.isDeletingData)
        assertNotNull(viewModel.uiState.value.deletionError)
    }

    @Test fun onlyConfirmedDeletionCompletesAndNavigates() = runTest(dispatcher) {
        coEvery { deleteMyData() } returns Resource.Success(DataDeletionResult(localCleanupComplete = true))
        advanceUntilIdle()
        var navigated = false

        viewModel.deleteMyData { navigated = true }
        advanceUntilIdle()

        assertTrue(navigated)
        assertFalse(viewModel.uiState.value.isDeletingData)
        assertNull(viewModel.uiState.value.deletionError)
        coVerify(exactly = 1) { deleteMyData() }
    }

    @Test fun confirmedServerDeletionWithPartialDeviceCleanupShowsWarningAndAllowsRecovery() = runTest(dispatcher) {
        coEvery { deleteMyData() } returns Resource.Success(DataDeletionResult(localCleanupComplete = false))
        coEvery { deleteMyData.retryLocalCleanup() } returns Resource.Success(DataDeletionResult(localCleanupComplete = true))
        advanceUntilIdle()
        var navigated = false

        viewModel.deleteMyData { navigated = true }
        advanceUntilIdle()

        assertFalse(navigated)
        assertTrue(viewModel.uiState.value.localDeletionCleanupIncomplete)
        assertNotNull(viewModel.uiState.value.deletionError)

        viewModel.retryLocalDeletionCleanup { navigated = true }
        advanceUntilIdle()

        assertTrue(navigated)
        assertFalse(viewModel.uiState.value.localDeletionCleanupIncomplete)
        assertNull(viewModel.uiState.value.deletionError)
    }

    @Test fun failedServerDeletionDoesNotOfferLocalCleanupAsIfDeletionSucceeded() = runTest(dispatcher) {
        coEvery { deleteMyData() } returns Resource.Error("offline")
        advanceUntilIdle()
        var navigated = false

        viewModel.deleteMyData { navigated = true }
        advanceUntilIdle()

        assertFalse(navigated)
        assertFalse(viewModel.uiState.value.localDeletionCleanupIncomplete)
        coVerify(exactly = 0) { deleteMyData.retryLocalCleanup() }
    }
}
