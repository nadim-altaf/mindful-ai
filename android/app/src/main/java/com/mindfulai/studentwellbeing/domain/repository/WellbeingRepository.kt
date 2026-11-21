package com.mindfulai.studentwellbeing.domain.repository

import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.domain.model.PrivacyConsent
import com.mindfulai.studentwellbeing.domain.model.ConsentChoices
import com.mindfulai.studentwellbeing.domain.model.ConsentPurpose
import com.mindfulai.studentwellbeing.domain.model.ConsentStatuses
import com.mindfulai.studentwellbeing.domain.model.Recommendation
import kotlinx.coroutines.flow.Flow

interface WellbeingRepository {
    fun getCachedRecommendations(): Flow<List<Recommendation>>
    suspend fun refreshRecommendations(): Resource<List<Recommendation>>
    suspend fun getPrivacyStatus(): Resource<PrivacyConsent>
    suspend fun updateConsentChoices(choices: ConsentChoices): Resource<ConsentStatuses>
    suspend fun updateConsentPurpose(purpose: ConsentPurpose, granted: Boolean): Resource<ConsentStatuses>
}
