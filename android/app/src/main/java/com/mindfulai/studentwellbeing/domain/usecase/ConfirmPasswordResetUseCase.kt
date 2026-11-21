package com.mindfulai.studentwellbeing.domain.usecase

import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.domain.repository.AuthRepository
import javax.inject.Inject

class ConfirmPasswordResetUseCase @Inject constructor(
    private val authRepository: AuthRepository
) {
    suspend operator fun invoke(token: String, newPassword: String): Resource<String> =
        authRepository.confirmPasswordReset(token, newPassword)
}
