package com.mindfulai.studentwellbeing.domain.repository

import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.domain.model.AuthTokens
import com.mindfulai.studentwellbeing.domain.model.RegistrationResult
import com.mindfulai.studentwellbeing.domain.model.User
import kotlinx.coroutines.flow.Flow

interface AuthRepository {
    val isLoggedIn: Flow<Boolean>
    val userEmail: Flow<String?>
    val userRole: Flow<String?>

    suspend fun login(email: String, password: String): Resource<AuthTokens>
    suspend fun register(email: String, password: String, fullName: String): Resource<RegistrationResult>
    suspend fun refreshToken(): Resource<AuthTokens>
    suspend fun logout(): Resource<Unit>
    suspend fun getCurrentUser(): Resource<User>
    suspend fun requestPasswordReset(email: String): Resource<String>
}
