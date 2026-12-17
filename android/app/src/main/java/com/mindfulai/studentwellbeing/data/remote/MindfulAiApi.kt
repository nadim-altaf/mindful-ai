package com.mindfulai.studentwellbeing.data.remote

import com.mindfulai.studentwellbeing.data.remote.dto.AssistantRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.AssistantResponseDto
import com.mindfulai.studentwellbeing.data.remote.dto.ConsentResponseDto
import com.mindfulai.studentwellbeing.data.remote.dto.ConsentStatusDto
import com.mindfulai.studentwellbeing.data.remote.dto.ConsentChoicesRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.ConsentPurposeUpdateDto
import com.mindfulai.studentwellbeing.data.remote.dto.DeviceUsageSummaryRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.DeleteMyDataResponseDto
import com.mindfulai.studentwellbeing.data.remote.dto.LoginRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.MessageResponseDto
import com.mindfulai.studentwellbeing.data.remote.dto.MobileLogoutRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.MobileRefreshRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.MobileTokenResponseDto
import com.mindfulai.studentwellbeing.data.remote.dto.PasswordResetRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.PasswordResetConfirmDto
import com.mindfulai.studentwellbeing.data.remote.dto.PrivacyResponseDto
import com.mindfulai.studentwellbeing.data.remote.dto.RecommendationsResponseDto
import com.mindfulai.studentwellbeing.data.remote.dto.RegisterRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.UserResponseDto
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.DELETE
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.PUT
import retrofit2.http.PATCH
import retrofit2.http.Path

interface MindfulAiApi {

    @POST("api/auth/mobile/login")
    suspend fun login(
        @Body request: LoginRequestDto
    ): MobileTokenResponseDto

    @POST("api/auth/mobile/register")
    suspend fun register(
        @Body request: RegisterRequestDto
    ): MobileTokenResponseDto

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

    @POST("api/auth/password-reset/confirm")
    suspend fun confirmPasswordReset(@Body request: PasswordResetConfirmDto): MessageResponseDto

    @GET("api/consent")
    suspend fun getConsentStatus(): ConsentStatusDto

    @PUT("api/consent")
    suspend fun updateConsentChoices(@Body request: ConsentChoicesRequestDto): ConsentStatusDto

    @PATCH("api/consent/{purpose}")
    suspend fun updateConsentPurpose(@Path("purpose") purpose: String, @Body request: ConsentPurposeUpdateDto): ConsentStatusDto

    @DELETE("api/consent/{purpose}")
    suspend fun withdrawConsentPurpose(@Path("purpose") purpose: String): ConsentStatusDto

    @GET("api/me/privacy")
    suspend fun getPrivacy(): PrivacyResponseDto

    @DELETE("api/me/data")
    suspend fun deleteMyData(): DeleteMyDataResponseDto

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
