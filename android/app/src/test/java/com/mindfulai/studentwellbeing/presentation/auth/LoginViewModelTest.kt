package com.mindfulai.studentwellbeing.presentation.auth

import app.cash.turbine.test
import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.domain.model.AuthTokens
import com.mindfulai.studentwellbeing.domain.usecase.LoginUseCase
import com.mindfulai.studentwellbeing.domain.usecase.RequestPasswordResetUseCase
import com.mindfulai.studentwellbeing.domain.usecase.ConfirmPasswordResetUseCase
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
class LoginViewModelTest {

    private val testDispatcher = StandardTestDispatcher()
    private lateinit var loginUseCase: LoginUseCase
    private lateinit var requestPasswordResetUseCase: RequestPasswordResetUseCase
    private lateinit var confirmPasswordResetUseCase: ConfirmPasswordResetUseCase
    private lateinit var viewModel: LoginViewModel

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
        loginUseCase = mockk()
        requestPasswordResetUseCase = mockk()
        confirmPasswordResetUseCase = mockk()
        viewModel = LoginViewModel(loginUseCase, requestPasswordResetUseCase, confirmPasswordResetUseCase)
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
    }

    @Test
    fun initialState_isDefault() {
        val state = viewModel.uiState.value
        assertEquals("", state.email)
        assertEquals("", state.password)
        assertFalse(state.isLoading)
        assertFalse(state.isSuccess)
        assertFalse(state.isForgotPasswordDialogOpen)
        assertNull(state.errorMessage)
    }

    @Test
    fun onEmailAndPasswordChanged_updatesState() {
        viewModel.onEmailChanged("student@mindfulai.edu")
        viewModel.onPasswordChanged("securePassword123")

        val state = viewModel.uiState.value
        assertEquals("student@mindfulai.edu", state.email)
        assertEquals("securePassword123", state.password)
    }

    @Test
    fun login_success_updatesUiStateToSuccess() = runTest {
        val tokens = AuthTokens(
            accessToken = "token_abc",
            refreshToken = "refresh_xyz",
            role = "student"
        )
        coEvery { loginUseCase("student@mindfulai.edu", "password123") } returns Resource.Success(tokens)

        viewModel.onEmailChanged("student@mindfulai.edu")
        viewModel.onPasswordChanged("password123")

        viewModel.login()
        testDispatcher.scheduler.advanceUntilIdle()

        val state = viewModel.uiState.value
        assertFalse(state.isLoading)
        assertTrue(state.isSuccess)
        assertEquals("student", state.userRole)
        assertNull(state.errorMessage)
    }

    @Test
    fun login_error_updatesUiStateWithError() = runTest {
        coEvery {
            loginUseCase("student@mindfulai.edu", "wrong")
        } returns Resource.Error("Incorrect credentials")

        viewModel.onEmailChanged("student@mindfulai.edu")
        viewModel.onPasswordChanged("wrong")

        viewModel.login()
        testDispatcher.scheduler.advanceUntilIdle()

        val state = viewModel.uiState.value
        assertFalse(state.isLoading)
        assertFalse(state.isSuccess)
        assertEquals("Incorrect credentials", state.errorMessage)
    }

    @Test
    fun openForgotPasswordDialog_opensDialogAndPrefillsEmail() {
        viewModel.onEmailChanged("student@mindfulai.edu")
        viewModel.openForgotPasswordDialog()

        val state = viewModel.uiState.value
        assertTrue(state.isForgotPasswordDialogOpen)
        assertEquals("student@mindfulai.edu", state.forgotPasswordEmail)
        assertNull(state.forgotPasswordMessage)
    }

    @Test
    fun submitPasswordReset_success_updatesMessage() = runTest {
        coEvery {
            requestPasswordResetUseCase("student@mindfulai.edu")
        } returns Resource.Success("If the account exists, reset instructions were sent.")

        viewModel.openForgotPasswordDialog()
        viewModel.onForgotPasswordEmailChanged("student@mindfulai.edu")
        viewModel.submitPasswordReset()
        testDispatcher.scheduler.advanceUntilIdle()

        val state = viewModel.uiState.value
        assertFalse(state.isForgotPasswordLoading)
        assertEquals("If the account exists, reset instructions were sent.", state.forgotPasswordMessage)
        assertNull(state.forgotPasswordError)
    }
}
