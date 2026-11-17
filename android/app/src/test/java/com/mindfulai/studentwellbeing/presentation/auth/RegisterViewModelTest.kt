package com.mindfulai.studentwellbeing.presentation.auth

import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.domain.model.AuthTokens
import com.mindfulai.studentwellbeing.domain.model.RegistrationResult
import com.mindfulai.studentwellbeing.domain.repository.AuthRepository
import io.mockk.coEvery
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
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class RegisterViewModelTest {

    private val testDispatcher = StandardTestDispatcher()
    private lateinit var authRepository: AuthRepository
    private lateinit var viewModel: RegisterViewModel

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
        authRepository = mockk()
        viewModel = RegisterViewModel(authRepository)
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
    }

    @Test
    fun register_emptyFullName_setsValidationError() {
        viewModel.onFullNameChanged("")
        viewModel.onEmailChanged("student@university.edu")
        viewModel.onPasswordChanged("password123")
        viewModel.onConfirmPasswordChanged("password123")

        viewModel.register()

        assertEquals("Please enter your full name.", viewModel.uiState.value.errorMessage)
        assertFalse(viewModel.uiState.value.isRegistered)
    }

    @Test
    fun register_invalidEmail_setsValidationError() {
        viewModel.onFullNameChanged("Alex Morgan")
        viewModel.onEmailChanged("invalid-email")
        viewModel.onPasswordChanged("password123")
        viewModel.onConfirmPasswordChanged("password123")

        viewModel.register()

        assertEquals("Please enter a valid campus email.", viewModel.uiState.value.errorMessage)
    }

    @Test
    fun register_shortPassword_setsValidationError() {
        viewModel.onFullNameChanged("Alex Morgan")
        viewModel.onEmailChanged("student@university.edu")
        viewModel.onPasswordChanged("short")
        viewModel.onConfirmPasswordChanged("short")

        viewModel.register()

        assertEquals("Password must be at least 8 characters.", viewModel.uiState.value.errorMessage)
    }

    @Test
    fun register_mismatchedPasswords_setsValidationError() {
        viewModel.onFullNameChanged("Alex Morgan")
        viewModel.onEmailChanged("student@university.edu")
        viewModel.onPasswordChanged("password123")
        viewModel.onConfirmPasswordChanged("password456")

        viewModel.register()

        assertEquals("Passwords do not match.", viewModel.uiState.value.errorMessage)
    }

    @Test
    fun register_success_withAutoLogin_setsRegisteredAndAutoLoginTrue() = runTest(testDispatcher) {
        val regResult = RegistrationResult(
            email = "student@university.edu",
            autoLoginSucceeded = true,
            tokens = AuthTokens(
                accessToken = "access_123",
                refreshToken = "refresh_456",
                role = "student",
                email = "student@university.edu"
            )
        )
        coEvery {
            authRepository.register("student@university.edu", "password123", "Alex Morgan")
        } returns Resource.Success(regResult)

        viewModel.onFullNameChanged("Alex Morgan")
        viewModel.onEmailChanged("student@university.edu")
        viewModel.onPasswordChanged("password123")
        viewModel.onConfirmPasswordChanged("password123")

        viewModel.register()
        testDispatcher.scheduler.advanceUntilIdle()

        val state = viewModel.uiState.value
        assertFalse(state.isLoading)
        assertTrue(state.isRegistered)
        assertTrue(state.autoLoginSucceeded)
        assertNull(state.errorMessage)
    }

    @Test
    fun register_success_withoutAutoLogin_showsInfoMessage() = runTest(testDispatcher) {
        val regResult = RegistrationResult(
            email = "student@university.edu",
            autoLoginSucceeded = false,
            tokens = null
        )
        coEvery {
            authRepository.register("student@university.edu", "password123", "Alex Morgan")
        } returns Resource.Success(regResult)

        viewModel.onFullNameChanged("Alex Morgan")
        viewModel.onEmailChanged("student@university.edu")
        viewModel.onPasswordChanged("password123")
        viewModel.onConfirmPasswordChanged("password123")

        viewModel.register()
        testDispatcher.scheduler.advanceUntilIdle()

        val state = viewModel.uiState.value
        assertFalse(state.isLoading)
        assertTrue(state.isRegistered)
        assertFalse(state.autoLoginSucceeded)
        assertTrue(state.infoMessage != null && state.infoMessage!!.contains("successfully"))
    }
}
