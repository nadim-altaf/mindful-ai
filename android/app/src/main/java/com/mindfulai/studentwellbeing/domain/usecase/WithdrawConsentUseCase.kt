package com.mindfulai.studentwellbeing.domain.usecase

import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.domain.repository.WellbeingRepository
import com.mindfulai.studentwellbeing.domain.model.ConsentPurpose
import com.mindfulai.studentwellbeing.domain.model.ConsentStatuses
import javax.inject.Inject

class WithdrawConsentUseCase @Inject constructor(
    private val wellbeingRepository: WellbeingRepository
) {
    suspend operator fun invoke(purpose: ConsentPurpose): Resource<ConsentStatuses> {
        return wellbeingRepository.updateConsentPurpose(purpose, granted = false)
    }
}
