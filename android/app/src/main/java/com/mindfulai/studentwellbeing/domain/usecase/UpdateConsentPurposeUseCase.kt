package com.mindfulai.studentwellbeing.domain.usecase

import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.domain.model.ConsentPurpose
import com.mindfulai.studentwellbeing.domain.model.ConsentStatuses
import com.mindfulai.studentwellbeing.domain.repository.WellbeingRepository
import javax.inject.Inject

class UpdateConsentPurposeUseCase @Inject constructor(
    private val wellbeingRepository: WellbeingRepository
) {
    suspend operator fun invoke(purpose: ConsentPurpose, granted: Boolean): Resource<ConsentStatuses> =
        wellbeingRepository.updateConsentPurpose(purpose, granted)
}
