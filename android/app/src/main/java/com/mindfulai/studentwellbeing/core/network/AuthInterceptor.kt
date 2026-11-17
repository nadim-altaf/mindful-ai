package com.mindfulai.studentwellbeing.core.network

import com.mindfulai.studentwellbeing.core.datastore.TokenDataStore
import kotlinx.coroutines.flow.firstOrNull
import kotlinx.coroutines.runBlocking
import okhttp3.Interceptor
import okhttp3.Response
import javax.inject.Inject
import javax.inject.Singleton

@Singleton
class AuthInterceptor @Inject constructor(
    private val tokenDataStore: TokenDataStore
) : Interceptor {

    override fun intercept(chain: Interceptor.Chain): Response {
        val originalRequest = chain.request()
        val requestUrl = originalRequest.url.encodedPath

        // Skip auth header for authentication endpoints
        if (requestUrl.contains("/api/auth/mobile/login") ||
            requestUrl.contains("/api/auth/mobile/refresh") ||
            requestUrl.contains("/api/auth/register")
        ) {
            return chain.proceed(originalRequest)
        }

        val token = runBlocking {
            tokenDataStore.accessTokenFlow.firstOrNull()
        }

        val requestBuilder = originalRequest.newBuilder()
        if (!token.isNullOrBlank()) {
            requestBuilder.header("Authorization", "Bearer $token")
        }

        return chain.proceed(requestBuilder.build())
    }
}
