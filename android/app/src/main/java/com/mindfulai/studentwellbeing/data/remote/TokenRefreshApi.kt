package com.mindfulai.studentwellbeing.data.remote

import com.mindfulai.studentwellbeing.data.remote.dto.MobileRefreshRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.MobileTokenResponseDto
import retrofit2.Call
import retrofit2.http.Body
import retrofit2.http.POST

interface TokenRefreshApi {

    @POST("api/auth/mobile/refresh")
    fun refreshSync(
        @Body request: MobileRefreshRequestDto
    ): Call<MobileTokenResponseDto>
}
