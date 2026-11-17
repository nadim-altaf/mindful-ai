package com.mindfulai.studentwellbeing.domain.usecase

import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.domain.model.Recommendation
import com.mindfulai.studentwellbeing.domain.repository.WellbeingRepository
import kotlinx.coroutines.flow.Flow
import javax.inject.Inject

class GetRecommendationsUseCase @Inject constructor(
    private val wellbeingRepository: WellbeingRepository
) {
    fun cachedFlow(): Flow<List<Recommendation>> {
        return wellbeingRepository.getCachedRecommendations()
    }

    suspend fun refresh(): Resource<List<Recommendation>> {
        return wellbeingRepository.refreshRecommendations()
    }
}
