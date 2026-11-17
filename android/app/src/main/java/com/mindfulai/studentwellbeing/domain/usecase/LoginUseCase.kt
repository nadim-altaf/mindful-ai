package com.mindfulai.studentwellbeing.domain.usecase

import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.domain.model.AuthTokens
import com.mindfulai.studentwellbeing.domain.repository.AuthRepository
import javax.inject.Inject

class LoginUseCase @Inject constructor(
    private val authRepository: AuthRepository
) {
    suspend operator fun invoke(email: String, password: String): Resource<AuthTokens> {
        val trimmedEmail = email.trim()
        if (trimmedEmail.isEmpty()) {
            return Resource.Error("Email address cannot be empty.")
        }
        if (!trimmedEmail.contains("@") || !trimmedEmail.contains(".")) {
            return Resource.Error("Please enter a valid email address.")
        }
        if (password.length < 6) {
            return Resource.Error("Password must be at least 6 characters.")
        }
        return authRepository.login(trimmedEmail, password)
    }
}
