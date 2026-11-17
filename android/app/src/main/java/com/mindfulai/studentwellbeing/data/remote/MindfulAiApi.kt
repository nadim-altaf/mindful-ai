package com.mindfulai.studentwellbeing.data.remote

import com.mindfulai.studentwellbeing.data.remote.dto.AssistantRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.AssistantResponseDto
import com.mindfulai.studentwellbeing.data.remote.dto.ConsentResponseDto
import com.mindfulai.studentwellbeing.data.remote.dto.DeviceUsageSummaryRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.LoginRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.MessageResponseDto
import com.mindfulai.studentwellbeing.data.remote.dto.MobileLogoutRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.MobileRefreshRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.MobileTokenResponseDto
import com.mindfulai.studentwellbeing.data.remote.dto.PasswordResetRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.PrivacyResponseDto
import com.mindfulai.studentwellbeing.data.remote.dto.RecommendationsResponseDto
import com.mindfulai.studentwellbeing.data.remote.dto.RegisterRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.RegisterResponseDto
import com.mindfulai.studentwellbeing.data.remote.dto.UserResponseDto
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.DELETE
import retrofit2.http.GET
import retrofit2.http.POST

interface MindfulAiApi {

    @POST("api/auth/mobile/login")
    suspend fun login(
        @Body request: LoginRequestDto
    ): MobileTokenResponseDto

    @POST("api/auth/register")
    suspend fun register(
        @Body request: RegisterRequestDto
    ): RegisterResponseDto

    @POST("api/auth/mobile/refresh")
    suspend fun refresh(
        @Body request: MobileRefreshRequestDto
    ): MobileTokenResponseDto

    @POST("api/auth/mobile/logout")
    suspend fun logout(
        @Body request: MobileLogoutRequestDto
    ): Response<Unit>

    @POST("api/auth/password-reset/request")
    suspend fun requestPasswordReset(
        @Body request: PasswordResetRequestDto
    ): MessageResponseDto

    @POST("api/consent")
    suspend fun giveConsent(): ConsentResponseDto

    @DELETE("api/consent")
    suspend fun withdrawConsent(): ConsentResponseDto

    @GET("api/me/privacy")
    suspend fun getPrivacy(): PrivacyResponseDto

    @POST("api/me/device-usage")
    suspend fun uploadUsage(
        @Body payload: DeviceUsageSummaryRequestDto
    ): Map<String, Int>

    @GET("api/me/recommendations")
    suspend fun getRecommendations(): RecommendationsResponseDto

    @POST("api/me/assistant")
    suspend fun sendAssistantMessage(
        @Body request: AssistantRequestDto
    ): AssistantResponseDto
}
