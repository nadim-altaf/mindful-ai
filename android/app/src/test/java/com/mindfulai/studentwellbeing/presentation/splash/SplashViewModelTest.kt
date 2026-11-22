package com.mindfulai.studentwellbeing.presentation.splash

import com.mindfulai.studentwellbeing.domain.model.SessionRestoreResult
import com.mindfulai.studentwellbeing.domain.repository.AuthRepository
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
import org.junit.Before
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class SplashViewModelTest {
    private val dispatcher = StandardTestDispatcher()
    private val authRepository = mockk<AuthRepository>()

    @Before
    fun setUp() {
        Dispatchers.setMain(dispatcher)
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
    }

    @Test
    fun restoreSession_routesToAuthenticatedState() = runTest(dispatcher) {
        coEvery { authRepository.restoreSession() } returns SessionRestoreResult.Restored
        val viewModel = SplashViewModel(authRepository)

        viewModel.restoreSession()
        advanceUntilIdle()

        assertEquals(SessionRestoreResult.Restored, viewModel.uiState.value.result)
        assertEquals(false, viewModel.uiState.value.isLoading)
    }

    @Test
    fun restoreSession_retainsRetryableStateWhenServerIsUnavailable() = runTest(dispatcher) {
        val unavailable = SessionRestoreResult.TemporarilyUnavailable("Try again")
        coEvery { authRepository.restoreSession() } returns unavailable
        val viewModel = SplashViewModel(authRepository)

        viewModel.restoreSession()
        advanceUntilIdle()

        assertEquals(unavailable, viewModel.uiState.value.result)
        coVerify(exactly = 1) { authRepository.restoreSession() }
    }
}
