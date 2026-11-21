package com.mindfulai.studentwellbeing.core.network

import com.mindfulai.studentwellbeing.core.common.AppLogger
import com.mindfulai.studentwellbeing.core.datastore.TokenDataStore
import com.mindfulai.studentwellbeing.data.remote.TokenRefreshApi
import com.mindfulai.studentwellbeing.data.remote.dto.MobileRefreshRequestDto
import kotlinx.coroutines.flow.firstOrNull
import kotlinx.coroutines.runBlocking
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
    private val refreshApiProvider: Provider<TokenRefreshApi>
) : Authenticator {

    private val lock = Any()

    override fun authenticate(route: Route?, response: Response): Request? {
        // Prevent infinite retry loops
        if (responseCount(response) >= 3) {
            AppLogger.w("TokenAuthenticator", "Exceeded maximum retry attempts for 401 response.")
            return null
        }

        val requestPath = response.request.url.encodedPath
        // Prevent recursive authentication on auth endpoints
        if (requestPath.contains("/api/auth/")) {
            return null
        }

        synchronized(lock) {
            val currentAccessToken = runBlocking {
                tokenDataStore.accessTokenFlow.firstOrNull()
            }
            val currentRefreshToken = runBlocking {
                tokenDataStore.refreshTokenFlow.firstOrNull()
            }

            // If another thread already rotated the access token, retry with the updated token
            val authorizationHeader = response.request.header("Authorization")
            if (currentAccessToken != null && authorizationHeader != "Bearer $currentAccessToken") {
                return response.request.newBuilder()
                    .header("Authorization", "Bearer $currentAccessToken")
                    .build()
            }

            if (currentRefreshToken.isNullOrBlank()) {
                AppLogger.w("TokenAuthenticator", "No refresh token available, session invalidated.")
                runBlocking { tokenDataStore.clearTokens() }
                return null
            }

            // Perform token refresh using separate unauthenticated client
            try {
                val refreshApi = refreshApiProvider.get()
                val refreshCall = refreshApi.refreshSync(MobileRefreshRequestDto(refreshToken = currentRefreshToken))
                val refreshResponse = refreshCall.execute()

                if (refreshResponse.isSuccessful) {
                    val tokens = refreshResponse.body()
                    if (tokens != null) {
                        val userEmail = runBlocking { tokenDataStore.userEmailFlow.firstOrNull() }
                        // Atomically store rotated tokens
                        runBlocking {
                            tokenDataStore.saveTokens(
                                accessToken = tokens.accessToken,
                                refreshToken = tokens.refreshToken,
                                role = tokens.role,
                                email = userEmail
                            )
                        }
                        AppLogger.i("TokenAuthenticator", "Session tokens rotated successfully.")
                        return response.request.newBuilder()
                            .header("Authorization", "Bearer ${tokens.accessToken}")
                            .build()
                    }
                }

                if (refreshResponse.code() == 401) {
                    AppLogger.w("TokenAuthenticator", "Refresh token was rejected; clearing session.")
                    runBlocking { tokenDataStore.clearTokens() }
                } else {
                    AppLogger.w("TokenAuthenticator", "Refresh temporarily failed (${refreshResponse.code()}); preserving session.")
                }
                return null
            } catch (e: Exception) {
                AppLogger.e("TokenAuthenticator", "Exception during token refresh", e)
                return null
            }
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
