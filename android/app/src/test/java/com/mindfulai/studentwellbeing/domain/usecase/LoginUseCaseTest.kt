package com.mindfulai.studentwellbeing.domain.usecase

import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.domain.model.AuthTokens
import com.mindfulai.studentwellbeing.domain.repository.AuthRepository
import io.mockk.coEvery
import io.mockk.coVerify
import io.mockk.mockk
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

class LoginUseCaseTest {

    private lateinit var authRepository: AuthRepository
    private lateinit var loginUseCase: LoginUseCase

    @Before
    fun setUp() {
        authRepository = mockk()
        loginUseCase = LoginUseCase(authRepository)
    }

    @Test
    fun invoke_emptyEmail_returnsValidationError() = runTest {
        val result = loginUseCase("", "password123")
        assertTrue(result is Resource.Error)
        assertEquals("Email address cannot be empty.", (result as Resource.Error).message)
        coVerify(exactly = 0) { authRepository.login(any(), any()) }
    }

    @Test
    fun invoke_invalidEmailFormat_returnsValidationError() = runTest {
        val result = loginUseCase("notanemail", "password123")
        assertTrue(result is Resource.Error)
        assertEquals("Please enter a valid email address.", (result as Resource.Error).message)
        coVerify(exactly = 0) { authRepository.login(any(), any()) }
    }

    @Test
    fun invoke_shortPassword_returnsValidationError() = runTest {
        val result = loginUseCase("student@mindfulai.edu", "12345")
        assertTrue(result is Resource.Error)
        assertEquals("Password must be at least 6 characters.", (result as Resource.Error).message)
        coVerify(exactly = 0) { authRepository.login(any(), any()) }
    }

    @Test
    fun invoke_validInputs_delegatesToRepository() = runTest {
        val expectedTokens = AuthTokens(
            accessToken = "access_token_123",
            refreshToken = "refresh_token_456",
            role = "student",
            email = "student@mindfulai.edu"
        )
        coEvery {
            authRepository.login("student@mindfulai.edu", "validPassword123")
        } returns Resource.Success(expectedTokens)

        val result = loginUseCase("student@mindfulai.edu", "validPassword123")
        assertTrue(result is Resource.Success)
        assertEquals(expectedTokens, (result as Resource.Success).data)
        coVerify(exactly = 1) { authRepository.login("student@mindfulai.edu", "validPassword123") }
    }
}
