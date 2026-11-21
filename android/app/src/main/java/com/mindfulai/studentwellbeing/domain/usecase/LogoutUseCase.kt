package com.mindfulai.studentwellbeing.domain.usecase

import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.domain.repository.AuthRepository
import com.mindfulai.studentwellbeing.core.consent.ConsentAwareCloudAccess
import javax.inject.Inject

class LogoutUseCase @Inject constructor(
    private val authRepository: AuthRepository,
    private val cloudAccess: ConsentAwareCloudAccess
) {
    suspend operator fun invoke(): Resource<Unit> {
        cloudAccess.revokeAllLocalConsent()
        return authRepository.logout()
    }
}
