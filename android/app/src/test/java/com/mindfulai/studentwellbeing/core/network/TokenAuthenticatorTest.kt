package com.mindfulai.studentwellbeing.core.network

import com.mindfulai.studentwellbeing.core.datastore.TokenDataStore
import com.mindfulai.studentwellbeing.data.remote.TokenRefreshApi
import com.mindfulai.studentwellbeing.data.remote.dto.MobileRefreshRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.MobileTokenResponseDto
import io.mockk.coEvery
import io.mockk.coVerify
import io.mockk.every
import io.mockk.mockk
import kotlinx.coroutines.flow.flowOf
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.Protocol
import okhttp3.Request
import okhttp3.Response
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Before
import org.junit.Test
import retrofit2.Call
import javax.inject.Provider

class TokenAuthenticatorTest {

    private lateinit var tokenDataStore: TokenDataStore
    private lateinit var refreshApi: TokenRefreshApi
    private lateinit var refreshApiProvider: Provider<TokenRefreshApi>
    private lateinit var authenticator: TokenAuthenticator

    @Before
    fun setUp() {
        tokenDataStore = mockk(relaxed = true)
        refreshApi = mockk()
        refreshApiProvider = Provider { refreshApi }
        authenticator = TokenAuthenticator(tokenDataStore, refreshApiProvider, TokenRefreshCoordinator())
    }

    @Test
    fun authenticate_withValidRefreshToken_rotatesTokensAndReSignsRequest() {
        coEvery { tokenDataStore.accessTokenFlow } returns flowOf("expired_access_token")
        coEvery { tokenDataStore.refreshTokenFlow } returns flowOf("valid_refresh_token")
        coEvery { tokenDataStore.userEmailFlow } returns flowOf("student@university.edu")

        val refreshCall = mockk<Call<MobileTokenResponseDto>>()
        val mockResponse = retrofit2.Response.success(
            MobileTokenResponseDto(
                accessToken = "new_rotated_access_token",
                refreshToken = "new_rotated_refresh_token",
                role = "student"
            )
        )
        every { refreshCall.execute() } returns mockResponse
        every { refreshApi.refreshSync(MobileRefreshRequestDto("valid_refresh_token")) } returns refreshCall

        val failedRequest = Request.Builder()
            .url("https://api.mindfulai.edu/api/me/summary")
            .header("Authorization", "Bearer expired_access_token")
            .build()

        val response = Response.Builder()
            .request(failedRequest)
            .protocol(Protocol.HTTP_1_1)
            .code(401)
            .message("Unauthorized")
            .body("{}".toResponseBody("application/json".toMediaTypeOrNull()))
            .build()

        val retryRequest = authenticator.authenticate(null, response)

        assertNotNull(retryRequest)
        assertEquals("Bearer new_rotated_access_token", retryRequest!!.header("Authorization"))

        coVerify(exactly = 1) {
            tokenDataStore.saveTokens(
                accessToken = "new_rotated_access_token",
                refreshToken = "new_rotated_refresh_token",
                role = "student",
                email = "student@university.edu"
            )
        }
    }

    @Test
    fun authenticate_whenRefreshTokenFails_clearsSessionAndReturnsNull() {
        coEvery { tokenDataStore.accessTokenFlow } returns flowOf("expired_access_token")
        coEvery { tokenDataStore.refreshTokenFlow } returns flowOf("revoked_refresh_token")

        val refreshCall = mockk<Call<MobileTokenResponseDto>>()
        val mockErrorResponse = retrofit2.Response.error<MobileTokenResponseDto>(
            401,
            """{"detail":"Refresh token is invalid or expired."}""".toResponseBody("application/json".toMediaTypeOrNull())
        )
        every { refreshCall.execute() } returns mockErrorResponse
        every { refreshApi.refreshSync(any()) } returns refreshCall

        val failedRequest = Request.Builder()
            .url("https://api.mindfulai.edu/api/me/recommendations")
            .header("Authorization", "Bearer expired_access_token")
            .build()

        val response = Response.Builder()
            .request(failedRequest)
            .protocol(Protocol.HTTP_1_1)
            .code(401)
            .message("Unauthorized")
            .body("{}".toResponseBody("application/json".toMediaTypeOrNull()))
            .build()

        val retryRequest = authenticator.authenticate(null, response)

        assertNull(retryRequest)
        coVerify(exactly = 1) { tokenDataStore.clearTokens() }
    }

    @Test
    fun authenticate_whenRefreshServerUnavailable_preservesSession() {
        coEvery { tokenDataStore.accessTokenFlow } returns flowOf("expired_access_token")
        coEvery { tokenDataStore.refreshTokenFlow } returns flowOf("valid_refresh_token")
        val refreshCall = mockk<Call<MobileTokenResponseDto>>()
        every { refreshCall.execute() } returns retrofit2.Response.error(
            503,
            "unavailable".toResponseBody("application/json".toMediaTypeOrNull())
        )
        every { refreshApi.refreshSync(any()) } returns refreshCall
        val request = Request.Builder().url("https://api.mindfulai.edu/api/me/recommendations")
            .header("Authorization", "Bearer expired_access_token").build()
        val response = Response.Builder().request(request).protocol(Protocol.HTTP_1_1)
            .code(401).message("Unauthorized")
            .body("{}".toResponseBody("application/json".toMediaTypeOrNull())).build()

        assertNull(authenticator.authenticate(null, response))
        coVerify(exactly = 0) { tokenDataStore.clearTokens() }
    }

    @Test
    fun authenticate_onAuthEndpoint_returnsNullWithoutRefresh() {
        val failedRequest = Request.Builder()
            .url("https://api.mindfulai.edu/api/auth/mobile/login")
            .build()

        val response = Response.Builder()
            .request(failedRequest)
            .protocol(Protocol.HTTP_1_1)
            .code(401)
            .message("Unauthorized")
            .body("{}".toResponseBody("application/json".toMediaTypeOrNull()))
            .build()

        val retryRequest = authenticator.authenticate(null, response)

        assertNull(retryRequest)
    }
}
