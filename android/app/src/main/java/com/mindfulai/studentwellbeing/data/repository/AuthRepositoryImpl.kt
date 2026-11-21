package com.mindfulai.studentwellbeing.data.repository

import com.mindfulai.studentwellbeing.core.common.AppLogger
import com.mindfulai.studentwellbeing.core.common.DispatcherProvider
import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.core.datastore.TokenDataStore
import com.mindfulai.studentwellbeing.core.network.ErrorHandler
import com.mindfulai.studentwellbeing.data.mapper.toDomain
import com.mindfulai.studentwellbeing.data.remote.MindfulAiApi
import com.mindfulai.studentwellbeing.data.remote.dto.LoginRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.MobileLogoutRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.MobileRefreshRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.PasswordResetRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.PasswordResetConfirmDto
import com.mindfulai.studentwellbeing.data.remote.dto.RegisterRequestDto
import com.mindfulai.studentwellbeing.domain.model.AuthTokens
import com.mindfulai.studentwellbeing.domain.model.RegistrationResult
import com.mindfulai.studentwellbeing.domain.model.SessionRestoreResult
import com.mindfulai.studentwellbeing.domain.repository.AuthRepository
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.firstOrNull
import kotlinx.coroutines.withContext
import retrofit2.HttpException
import javax.inject.Inject
import javax.inject.Singleton

@Singleton
class AuthRepositoryImpl @Inject constructor(
    private val api: MindfulAiApi,
    private val tokenDataStore: TokenDataStore,
    private val dispatchers: DispatcherProvider
) : AuthRepository {

    override val isLoggedIn: Flow<Boolean> = tokenDataStore.isLoggedInFlow
    override val userEmail: Flow<String?> = tokenDataStore.userEmailFlow
    override val userRole: Flow<String?> = tokenDataStore.userRoleFlow

    override suspend fun login(email: String, password: String): Resource<AuthTokens> =
        withContext(dispatchers.io) {
            try {
                val response = api.login(LoginRequestDto(email = email.trim(), password = password))
                tokenDataStore.saveTokens(
                    accessToken = response.accessToken,
                    refreshToken = response.refreshToken,
                    role = response.role,
                    email = email.trim()
                )
                val tokens = response.toDomain(email = email.trim())
                AppLogger.i("AuthRepository", "User logged in successfully.")
                Resource.Success(tokens)
            } catch (e: Exception) {
                AppLogger.e("AuthRepository", "Login failed", e)
                Resource.Error(ErrorHandler.parseError(e), e)
            }
        }

    override suspend fun register(email: String, password: String, fullName: String): Resource<RegistrationResult> =
        withContext(dispatchers.io) {
            try {
                // 1. Register with backend /api/auth/register
                val trimmedEmail = email.trim().lowercase()
                val trimmedName = fullName.trim()
                api.register(
                    RegisterRequestDto(
                        email = trimmedEmail,
                        password = password,
                        fullName = trimmedName
                    )
                )
                AppLogger.i("AuthRepository", "User registered successfully on campus backend.")

                // 2. Perform native login to retrieve both access and refresh tokens
                val loginResult = login(trimmedEmail, password)
                if (loginResult is Resource.Success) {
                    Resource.Success(
                        RegistrationResult(
                            email = trimmedEmail,
                            autoLoginSucceeded = true,
                            tokens = loginResult.data
                        )
                    )
                } else {
                    // Registration succeeded on backend, but auto-login failed: preserve registration success
                    AppLogger.w("AuthRepository", "Registration created account, but automatic login failed.")
                    Resource.Success(
                        RegistrationResult(
                            email = trimmedEmail,
                            autoLoginSucceeded = false,
                            tokens = null
                        )
                    )
                }
            } catch (e: Exception) {
                AppLogger.e("AuthRepository", "Registration failed", e)
                Resource.Error(ErrorHandler.parseError(e), e)
            }
        }

    override suspend fun requestPasswordReset(email: String): Resource<String> =
        withContext(dispatchers.io) {
            try {
                val response = api.requestPasswordReset(PasswordResetRequestDto(email = email.trim().lowercase()))
                Resource.Success(response.message)
            } catch (e: Exception) {
                AppLogger.e("AuthRepository", "Password reset request failed", e)
                Resource.Error(ErrorHandler.parseError(e), e)
            }
        }

    override suspend fun confirmPasswordReset(token: String, newPassword: String): Resource<String> =
        withContext(dispatchers.io) {
            try {
                Resource.Success(api.confirmPasswordReset(PasswordResetConfirmDto(token.trim(), newPassword)).message)
            } catch (e: Exception) {
                AppLogger.e("AuthRepository", "Password reset confirmation failed", e)
                Resource.Error(ErrorHandler.parseError(e), e)
            }
        }

    override suspend fun refreshToken(): Resource<AuthTokens> =
        withContext(dispatchers.io) {
            try {
                val currentRefreshToken = tokenDataStore.refreshTokenFlow.firstOrNull()
                if (currentRefreshToken.isNullOrBlank()) {
                    return@withContext Resource.Error("No refresh token available.")
                }
                val response = api.refresh(MobileRefreshRequestDto(refreshToken = currentRefreshToken))
                val email = tokenDataStore.userEmailFlow.firstOrNull()
                tokenDataStore.saveTokens(
                    accessToken = response.accessToken,
                    refreshToken = response.refreshToken,
                    role = response.role,
                    email = email
                )
                Resource.Success(response.toDomain(email = email))
            } catch (e: Exception) {
                AppLogger.e("AuthRepository", "Token refresh failed", e)
                Resource.Error(ErrorHandler.parseError(e), e)
            }
        }

    override suspend fun restoreSession(): SessionRestoreResult =
        withContext(dispatchers.io) {
            val accessToken = tokenDataStore.accessTokenFlow.firstOrNull()
            val refreshToken = tokenDataStore.refreshTokenFlow.firstOrNull()
            if (accessToken.isNullOrBlank() || refreshToken.isNullOrBlank()) {
                tokenDataStore.clearTokens()
                return@withContext SessionRestoreResult.SignedOut
            }

            when (val result = refreshToken()) {
                is Resource.Success -> SessionRestoreResult.Restored
                is Resource.Error -> {
                    if ((result.cause as? HttpException)?.code() == 401) {
                        tokenDataStore.clearTokens()
                        SessionRestoreResult.SignedOut
                    } else {
                        SessionRestoreResult.TemporarilyUnavailable(result.message)
                    }
                }
                is Resource.Loading -> SessionRestoreResult.TemporarilyUnavailable(
                    "Session restoration is still in progress."
                )
            }
        }

    override suspend fun logout(): Resource<Unit> =
        withContext(dispatchers.io) {
            try {
                val refreshToken = tokenDataStore.refreshTokenFlow.firstOrNull()
                if (!refreshToken.isNullOrBlank()) {
                    try {
                        api.logout(MobileLogoutRequestDto(refreshToken = refreshToken))
                    } catch (e: Exception) {
                        AppLogger.w("AuthRepository", "Backend logout notification failed, clearing local tokens", e)
                    }
                }
                tokenDataStore.clearTokens()
                Resource.Success(Unit)
            } catch (e: Exception) {
                tokenDataStore.clearTokens()
                Resource.Error(ErrorHandler.parseError(e), e)
            }
        }

}
