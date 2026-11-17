package com.mindfulai.studentwellbeing.domain.usecase

import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.domain.repository.WellbeingRepository
import javax.inject.Inject

class WithdrawConsentUseCase @Inject constructor(
    private val wellbeingRepository: WellbeingRepository
) {
    suspend operator fun invoke(): Resource<Boolean> {
        return wellbeingRepository.withdrawConsent()
    }
}
