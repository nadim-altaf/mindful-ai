package com.mindfulai.studentwellbeing.domain.usecase

import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.domain.repository.WellbeingRepository
import com.mindfulai.studentwellbeing.domain.model.ConsentChoices
import com.mindfulai.studentwellbeing.domain.model.ConsentStatuses
import javax.inject.Inject

class GiveConsentUseCase @Inject constructor(
    private val wellbeingRepository: WellbeingRepository
) {
    suspend operator fun invoke(choices: ConsentChoices): Resource<ConsentStatuses> {
        return wellbeingRepository.updateConsentChoices(choices)
    }
}
