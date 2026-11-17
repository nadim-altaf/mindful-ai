package com.mindfulai.studentwellbeing.data.mapper

import com.mindfulai.studentwellbeing.data.remote.dto.MobileTokenResponseDto
import com.mindfulai.studentwellbeing.data.remote.dto.UserResponseDto
import com.mindfulai.studentwellbeing.domain.model.AuthTokens
import com.mindfulai.studentwellbeing.domain.model.User

fun MobileTokenResponseDto.toDomain(email: String? = null): AuthTokens =
    AuthTokens(
        accessToken = accessToken,
        refreshToken = refreshToken,
        tokenType = tokenType,
        role = role,
        email = email
    )

fun UserResponseDto.toDomain(): User =
    User(
        id = id,
        email = email,
        fullName = fullName,
        role = role,
        isActive = isActive
    )
