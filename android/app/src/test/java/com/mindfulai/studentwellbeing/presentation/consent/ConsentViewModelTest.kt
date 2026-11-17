package com.mindfulai.studentwellbeing.presentation.consent

import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.core.datastore.AppPreferences
import com.mindfulai.studentwellbeing.domain.model.PrivacyConsent
import com.mindfulai.studentwellbeing.domain.usecase.CheckConsentUseCase
import com.mindfulai.studentwellbeing.domain.usecase.GiveConsentUseCase
import com.mindfulai.studentwellbeing.domain.usecase.WithdrawConsentUseCase
import io.mockk.coEvery
import io.mockk.coVerify
import io.mockk.mockk
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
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

    private val testDispatcher = StandardTestDispatcher()
    private lateinit var checkConsentUseCase: CheckConsentUseCase
    private lateinit var giveConsentUseCase: GiveConsentUseCase
    private lateinit var withdrawConsentUseCase: WithdrawConsentUseCase
    private lateinit var appPreferences: AppPreferences
    private lateinit var viewModel: ConsentViewModel

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
        checkConsentUseCase = mockk()
        giveConsentUseCase = mockk()
        withdrawConsentUseCase = mockk()
        appPreferences = mockk(relaxed = true)

        coEvery { checkConsentUseCase() } returns Resource.Success(
            PrivacyConsent(
                consentActive = false,
                consentVersion = "1.0",
                deviceUsageConnected = false,
                deviceUsageMessage = "",
                storedData = emptyList(),
                controls = emptyList()
            )
        )

        viewModel = ConsentViewModel(
            checkConsentUseCase = checkConsentUseCase,
            giveConsentUseCase = giveConsentUseCase,
            withdrawConsentUseCase = withdrawConsentUseCase,
            appPreferences = appPreferences
        )
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
    }

    @Test
    fun loadConsentStatus_updatesUiStateWithActiveStatus() = runTest(testDispatcher) {
        testDispatcher.scheduler.advanceUntilIdle()

        val state = viewModel.uiState.value
        assertFalse(state.isConsentActive)
        assertEquals("1.0", state.consentVersion)
    }

    @Test
    fun giveConsent_success_savesLocallyAndInvokesCallback() = runTest(testDispatcher) {
        coEvery { giveConsentUseCase() } returns Resource.Success(true)
        var callbackInvoked = false

        viewModel.giveConsent { callbackInvoked = true }
        testDispatcher.scheduler.advanceUntilIdle()

        val state = viewModel.uiState.value
        assertTrue(state.isConsentActive)
        assertTrue(state.isConsentRecorded)
        assertTrue(callbackInvoked)
        coVerify(exactly = 1) { appPreferences.setConsentGiven(true) }
    }

    @Test
    fun skipConsent_setsLocalFalseAndInvokesCallback() = runTest(testDispatcher) {
        var callbackInvoked = false

        viewModel.skipConsent { callbackInvoked = true }
        testDispatcher.scheduler.advanceUntilIdle()

        assertTrue(callbackInvoked)
        coVerify(exactly = 1) { appPreferences.setConsentGiven(false) }
    }
}
