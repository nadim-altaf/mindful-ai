package com.mindfulcampus.guardian

import android.content.Context
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey
import kotlinx.serialization.json.Json
import okhttp3.Interceptor
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import okhttp3.MediaType.Companion.toMediaType

interface GuardianApi {
    @POST("api/auth/login")
    suspend fun login(@Body request: LoginRequest): TokenResponse

    @POST("api/me/device-usage")
    suspend fun uploadUsage(@Body payload: DeviceUsagePayload): Map<String, Int>

    @GET("api/me/recommendations")
    suspend fun recommendations(): RecommendationsResponse
}

class TokenStore(context: Context) {
    private val preferences = EncryptedSharedPreferences.create(
        context,
        "guardian_secure_session",
        MasterKey.Builder(context).setKeyScheme(MasterKey.KeyScheme.AES256_GCM).build(),
        EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
        EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM
    )

    fun get(): String? = preferences.getString("access_token", null)

    fun save(token: String) {
        preferences.edit().putString("access_token", token).apply()
    }

    fun clear() {
        preferences.edit().clear().apply()
    }
}

object GuardianApiFactory {
    fun create(context: Context): GuardianApi {
        val tokenStore = TokenStore(context)
        val authInterceptor = Interceptor { chain ->
            val request = chain.request().newBuilder()
            tokenStore.get()?.let { request.header("Authorization", "Bearer $it") }
            chain.proceed(request.build())
        }
        val client = OkHttpClient.Builder().addInterceptor(authInterceptor).build()
        val contentType = "application/json".toMediaType()
        val json = Json { ignoreUnknownKeys = true }
        return Retrofit.Builder()
            .baseUrl(BuildConfig.API_BASE_URL)
            .client(client)
            .addConverterFactory(json.asConverterFactory(contentType))
            .build()
            .create(GuardianApi::class.java)
    }
}
