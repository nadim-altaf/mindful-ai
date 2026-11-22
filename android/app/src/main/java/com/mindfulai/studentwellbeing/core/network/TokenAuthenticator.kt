package com.mindfulai.studentwellbeing.core.network

import com.mindfulai.studentwellbeing.core.common.AppLogger
import com.mindfulai.studentwellbeing.core.datastore.TokenDataStore
import com.mindfulai.studentwellbeing.data.remote.TokenRefreshApi
import com.mindfulai.studentwellbeing.data.remote.dto.MobileRefreshRequestDto
import kotlinx.coroutines.flow.firstOrNull
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.sync.withLock
import okhttp3.Authenticator
import okhttp3.Request
import okhttp3.Response
import okhttp3.Route
import javax.inject.Inject
import javax.inject.Provider
import javax.inject.Singleton

@Singleton
class TokenAuthenticator @Inject constructor(
    private val tokenDataStore: TokenDataStore,
    private val refreshApiProvider: Provider<TokenRefreshApi>,
    private val refreshCoordinator: TokenRefreshCoordinator,
) : Authenticator {

    override fun authenticate(route: Route?, response: Response): Request? {
        if (responseCount(response) >= 3) {
            AppLogger.w("TokenAuthenticator", "Exceeded maximum retry attempts for 401 response.")
            return null
        }
        if (response.request.url.encodedPath.contains("/api/auth/")) return null

        return runBlocking {
            refreshCoordinator.mutex.withLock { refreshAndRetry(response) }
        }
    }

    private suspend fun refreshAndRetry(response: Response): Request? {
        val currentAccessToken = tokenDataStore.accessTokenFlow.firstOrNull()
        val currentRefreshToken = tokenDataStore.refreshTokenFlow.firstOrNull()
        val authorizationHeader = response.request.header("Authorization")

        // A prior request may have completed rotation while this request waited.
        if (!currentAccessToken.isNullOrBlank() && authorizationHeader != "Bearer $currentAccessToken") {
            return response.request.newBuilder()
                .header("Authorization", "Bearer $currentAccessToken")
                .build()
        }
        if (currentRefreshToken.isNullOrBlank()) {
            AppLogger.w("TokenAuthenticator", "No refresh token available; session invalidated.")
            tokenDataStore.clearTokens()
            return null
        }

        return try {
            val refreshCall = refreshApiProvider.get()
                .refreshSync(MobileRefreshRequestDto(refreshToken = currentRefreshToken))
            val refreshResponse = refreshCall.execute()
            if (refreshResponse.isSuccessful) {
                val tokens = refreshResponse.body() ?: return null
                val userEmail = tokenDataStore.userEmailFlow.firstOrNull()
                tokenDataStore.saveTokens(
                    accessToken = tokens.accessToken,
                    refreshToken = tokens.refreshToken,
                    role = tokens.role,
                    email = userEmail,
                )
                AppLogger.i("TokenAuthenticator", "Session tokens rotated successfully.")
                response.request.newBuilder()
                    .header("Authorization", "Bearer ${tokens.accessToken}")
                    .build()
            } else {
                if (refreshResponse.code() == 401) {
                    AppLogger.w("TokenAuthenticator", "Refresh token was rejected; clearing session.")
                    tokenDataStore.clearTokens()
                } else {
                    AppLogger.w("TokenAuthenticator", "Refresh temporarily failed (${refreshResponse.code()}); preserving session.")
                }
                null
            }
        } catch (_: Exception) {
            // Never log Retrofit/OkHttp exception details on an auth path.
            AppLogger.e("TokenAuthenticator", "Exception during token refresh.")
            null
        }
    }

    private fun responseCount(response: Response): Int {
        var count = 1
        var prior = response.priorResponse
        while (prior != null) {
            count++
            prior = prior.priorResponse
        }
        return count
    }
}
