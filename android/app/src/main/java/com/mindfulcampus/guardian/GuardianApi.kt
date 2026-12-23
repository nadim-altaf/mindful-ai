package com.mindfulcampus.guardian

import com.mindfulai.studentwellbeing.BuildConfig

import android.content.Context
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey
import kotlinx.serialization.json.Json
import okhttp3.Interceptor
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import retrofit2.http.Body
import retrofit2.http.POST
import retrofit2.http.GET
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import okhttp3.MediaType.Companion.toMediaType

interface GuardianApi {
    @POST("api/auth/mobile/login")
    suspend fun login(@Body request: LoginRequest): MobileTokenResponse

    @POST("api/auth/mobile/refresh")
    suspend fun refresh(@Body request: RefreshRequest): MobileTokenResponse

    @POST("api/auth/mobile/logout")
    suspend fun logout(@Body request: RefreshRequest)

    @POST("api/me/device-usage")
    suspend fun uploadUsage(@Body payload: DeviceUsagePayload): Map<String, Int>

    @GET("api/me/recommendations")
    suspend fun recommendations(): RecommendationsResponse

    @GET("api/me/privacy")
    suspend fun privacy(): PrivacyResponse

    @GET("api/consent")
    suspend fun consent(): ConsentStatusResponse
}

internal fun guardianApiJson(): Json = Json { ignoreUnknownKeys = true }

@kotlinx.serialization.Serializable
data class RefreshRequest(val refresh_token: String)

class TokenStore(context: Context) {
    private val preferences = EncryptedSharedPreferences.create(
        context,
        "guardian_secure_session",
        MasterKey.Builder(context).setKeyScheme(MasterKey.KeyScheme.AES256_GCM).build(),
        EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
        EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM
    )

    fun get(): String? = preferences.getString("access_token", null)

    fun getRefresh(): String? = preferences.getString("refresh_token", null)

    fun save(response: MobileTokenResponse) {
        preferences.edit()
            .putString("access_token", response.access_token)
            .putString("refresh_token", response.refresh_token)
            .apply()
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
        return Retrofit.Builder()
            .baseUrl(BuildConfig.API_BASE_URL)
            .client(client)
            .addConverterFactory(guardianApiJson().asConverterFactory(contentType))
            .build()
            .create(GuardianApi::class.java)
    }
}
