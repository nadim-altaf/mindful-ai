package com.mindfulai.studentwellbeing.data.repository

import com.mindfulai.studentwellbeing.core.common.DispatcherProvider
import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.core.datastore.TokenDataStore
import com.mindfulai.studentwellbeing.core.network.TokenRefreshCoordinator
import com.mindfulai.studentwellbeing.domain.model.SessionRestoreResult
import com.mindfulai.studentwellbeing.data.remote.MindfulAiApi
import com.mindfulai.studentwellbeing.data.remote.dto.LoginRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.MessageResponseDto
import com.mindfulai.studentwellbeing.data.remote.dto.MobileTokenResponseDto
import com.mindfulai.studentwellbeing.data.remote.dto.MobileRefreshRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.MobileLogoutRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.PasswordResetRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.RegisterRequestDto
import io.mockk.coEvery
import io.mockk.coVerify
import io.mockk.mockk
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import retrofit2.HttpException
import retrofit2.Response
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.ResponseBody.Companion.toResponseBody

@OptIn(ExperimentalCoroutinesApi::class)
class AuthRepositoryTest {

    private val testDispatcher = StandardTestDispatcher()
    private lateinit var api: MindfulAiApi
    private lateinit var tokenDataStore: TokenDataStore
    private lateinit var repository: AuthRepositoryImpl

    private val testDispatchers = object : DispatcherProvider {
        override val main: CoroutineDispatcher get() = testDispatcher
        override val io: CoroutineDispatcher get() = testDispatcher
        override val default: CoroutineDispatcher get() = testDispatcher
        override val unconfined: CoroutineDispatcher get() = testDispatcher
    }

    @Before
    fun setUp() {
        api = mockk()
        tokenDataStore = mockk(relaxed = true)
        coEvery { tokenDataStore.isLoggedInFlow } returns flowOf(false)
        coEvery { tokenDataStore.userEmailFlow } returns flowOf(null)
        coEvery { tokenDataStore.userRoleFlow } returns flowOf(null)

        repository = AuthRepositoryImpl(api, tokenDataStore, testDispatchers, TokenRefreshCoordinator())
    }

    @Test
    fun login_success_savesTokensAndReturnsDomainTokens() = runTest(testDispatcher) {
        val dto = MobileTokenResponseDto(
            accessToken = "access_token_abc",
            refreshToken = "refresh_token_xyz",
            role = "student"
        )
        coEvery { api.login(LoginRequestDto("student@mindfulai.edu", "pass123")) } returns dto

        val result = repository.login("student@mindfulai.edu", "pass123")

        assertTrue(result is Resource.Success)
        val tokens = (result as Resource.Success).data
        assertEquals("access_token_abc", tokens.accessToken)
        assertEquals("refresh_token_xyz", tokens.refreshToken)
        assertEquals("student", tokens.role)
        assertEquals("student@mindfulai.edu", tokens.email)

        coVerify(exactly = 1) {
            tokenDataStore.saveTokens(
                accessToken = "access_token_abc",
                refreshToken = "refresh_token_xyz",
                role = "student",
                email = "student@mindfulai.edu"
            )
        }
    }

    @Test
    fun login_failure_returnsErrorResource() = runTest(testDispatcher) {
        val errorResponse = Response.error<MobileTokenResponseDto>(
            401,
            """{"detail": "Invalid credentials"}""".toResponseBody("application/json".toMediaTypeOrNull())
        )
        coEvery {
            api.login(any())
        } throws HttpException(errorResponse)

        val result = repository.login("student@mindfulai.edu", "wrongpass")

        assertTrue(result is Resource.Error)
        assertEquals("Invalid credentials", (result as Resource.Error).message)
    }

    @Test
    fun register_savesTokensFromNativeRegistrationResponse() = runTest(testDispatcher) {
        val registerDto = MobileTokenResponseDto(
            accessToken = "native_access_token",
            refreshToken = "native_refresh_token",
            role = "student"
        )
        coEvery { api.register(RegisterRequestDto("student@mindfulai.edu", "password123", "Alex Morgan")) } returns registerDto

        val result = repository.register("student@mindfulai.edu", "password123", "Alex Morgan")

        assertTrue(result is Resource.Success)
        val regResult = (result as Resource.Success).data
        assertEquals("student@mindfulai.edu", regResult.email)
        assertTrue(regResult.autoLoginSucceeded)
        assertEquals("native_access_token", regResult.tokens?.accessToken)
        coVerify(exactly = 1) {
            tokenDataStore.saveTokens(
                accessToken = "native_access_token",
                refreshToken = "native_refresh_token",
                role = "student",
                email = "student@mindfulai.edu"
            )
        }
    }

    @Test
    fun register_failure_doesNotCreateLocalSession() = runTest(testDispatcher) {
        coEvery { api.register(any()) } throws RuntimeException("Network timeout")

        val result = repository.register("student@mindfulai.edu", "password123", "Alex Morgan")

        assertTrue(result is Resource.Error)
        coVerify(exactly = 0) { tokenDataStore.saveTokens(any(), any(), any(), any()) }
    }

    @Test
    fun register_failure_returnsErrorResource() = runTest(testDispatcher) {
        val errorResponse = Response.error<MobileTokenResponseDto>(
            409,
            """{"detail": "Email is already registered."}""".toResponseBody("application/json".toMediaTypeOrNull())
        )
        coEvery { api.register(any()) } throws HttpException(errorResponse)

        val result = repository.register("existing@mindfulai.edu", "password123", "Alex Morgan")

        assertTrue(result is Resource.Error)
        assertEquals("Email is already registered.", (result as Resource.Error).message)
    }

    @Test
    fun requestPasswordReset_success_returnsMessage() = runTest(testDispatcher) {
        coEvery {
            api.requestPasswordReset(PasswordResetRequestDto("student@mindfulai.edu"))
        } returns MessageResponseDto("If the account exists, reset instructions were sent.")

        val result = repository.requestPasswordReset("student@mindfulai.edu")

        assertTrue(result is Resource.Success)
        assertEquals("If the account exists, reset instructions were sent.", (result as Resource.Success).data)
    }

    @Test
    fun confirmPasswordReset_usesBackendConfirmationContract() = runTest(testDispatcher) {
        coEvery { api.confirmPasswordReset(any()) } returns MessageResponseDto("Password updated.")
        val result = repository.confirmPasswordReset("email-reset-token", "new-password-123")
        assertTrue(result is Resource.Success)
        assertEquals("Password updated.", (result as Resource.Success).data)
        coVerify(exactly = 1) {
            api.confirmPasswordReset(com.mindfulai.studentwellbeing.data.remote.dto.PasswordResetConfirmDto("email-reset-token", "new-password-123"))
        }
    }

    @Test
    fun logout_clearsLocalSessionEvenWhenBackendNotificationFails() = runTest(testDispatcher) {
        coEvery { tokenDataStore.refreshTokenFlow } returns flowOf("refresh-for-logout")
        coEvery { api.logout(MobileLogoutRequestDto("refresh-for-logout")) } throws java.io.IOException("offline")
        assertTrue(repository.logout() is Resource.Success)
        coVerify(exactly = 1) { tokenDataStore.clearTokens() }
    }

    @Test
    fun restoreSession_rotatesTokensWhenStoredSessionExists() = runTest(testDispatcher) {
        coEvery { tokenDataStore.accessTokenFlow } returns flowOf("old-access")
        coEvery { tokenDataStore.refreshTokenFlow } returns flowOf("old-refresh")
        coEvery { api.refresh(MobileRefreshRequestDto("old-refresh")) } returns MobileTokenResponseDto(
            accessToken = "new-access",
            refreshToken = "new-refresh",
            role = "student"
        )

        assertEquals(SessionRestoreResult.Restored, repository.restoreSession())
        coVerify(exactly = 1) {
            tokenDataStore.saveTokens("new-access", "new-refresh", "student", null)
        }
        coVerify(exactly = 0) { tokenDataStore.clearTokens() }
    }

    @Test
    fun restoreSession_clearsTokensWhenRefreshTokenIsRejected() = runTest(testDispatcher) {
        coEvery { tokenDataStore.accessTokenFlow } returns flowOf("old-access")
        coEvery { tokenDataStore.refreshTokenFlow } returns flowOf("revoked-refresh")
        val response = Response.error<MobileTokenResponseDto>(
            401,
            """{"detail":"Token is invalid or expired."}""".toResponseBody("application/json".toMediaTypeOrNull())
        )
        coEvery { api.refresh(any()) } throws HttpException(response)

        assertEquals(SessionRestoreResult.SignedOut, repository.restoreSession())
        coVerify(exactly = 1) { tokenDataStore.clearTokens() }
    }

    @Test
    fun simultaneousRefreshCallsUseSuccessiveRotatedTokens() = runTest(testDispatcher) {
        val refreshState = MutableStateFlow("refresh-one")
        coEvery { tokenDataStore.refreshTokenFlow } returns refreshState
        coEvery { tokenDataStore.userEmailFlow } returns flowOf("student@mindfulai.edu")
        coEvery { tokenDataStore.saveTokens(any(), any(), any(), any()) } coAnswers {
            refreshState.value = args[1] as String
        }
        coEvery { api.refresh(any()) } coAnswers {
            when ((args[0] as MobileRefreshRequestDto).refreshToken) {
                "refresh-one" -> MobileTokenResponseDto("access-two", "refresh-two", role = "student")
                "refresh-two" -> MobileTokenResponseDto("access-three", "refresh-three", role = "student")
                else -> error("Unexpected refresh token in test")
            }
        }

        val results = coroutineScope {
            listOf(async { repository.refreshToken() }, async { repository.refreshToken() }).map { it.await() }
        }

        assertTrue(results.all { it is Resource.Success })
        coVerify(exactly = 1) { api.refresh(MobileRefreshRequestDto("refresh-one")) }
        coVerify(exactly = 1) { api.refresh(MobileRefreshRequestDto("refresh-two")) }
        assertEquals("refresh-three", refreshState.value)
    }

    @Test
    fun restoreSession_preservesTokensWhenServerIsUnavailable() = runTest(testDispatcher) {
        coEvery { tokenDataStore.accessTokenFlow } returns flowOf("old-access")
        coEvery { tokenDataStore.refreshTokenFlow } returns flowOf("valid-refresh")
        val response = Response.error<MobileTokenResponseDto>(
            503,
            """{"detail":"Unavailable"}""".toResponseBody("application/json".toMediaTypeOrNull())
        )
        coEvery { api.refresh(any()) } throws HttpException(response)

        assertTrue(repository.restoreSession() is SessionRestoreResult.TemporarilyUnavailable)
        coVerify(exactly = 0) { tokenDataStore.clearTokens() }
    }

    @Test
    fun restoreSession_preservesTokensWhenNetworkFails() = runTest(testDispatcher) {
        coEvery { tokenDataStore.accessTokenFlow } returns flowOf("old-access")
        coEvery { tokenDataStore.refreshTokenFlow } returns flowOf("valid-refresh")
        coEvery { api.refresh(any()) } throws java.io.IOException("offline")

        assertTrue(repository.restoreSession() is SessionRestoreResult.TemporarilyUnavailable)
        coVerify(exactly = 0) { tokenDataStore.clearTokens() }
    }
}
