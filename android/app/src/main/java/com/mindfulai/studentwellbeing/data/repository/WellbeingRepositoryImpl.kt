package com.mindfulai.studentwellbeing.data.repository

import com.mindfulai.studentwellbeing.core.common.AppLogger
import com.mindfulai.studentwellbeing.core.common.DispatcherProvider
import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.core.consent.ConsentAwareCloudAccess
import com.mindfulai.studentwellbeing.core.network.ErrorHandler
import com.mindfulai.studentwellbeing.data.local.dao.RecommendationDao
import com.mindfulai.studentwellbeing.data.mapper.toDomain
import com.mindfulai.studentwellbeing.data.mapper.toEntity
import com.mindfulai.studentwellbeing.data.remote.MindfulAiApi
import com.mindfulai.studentwellbeing.data.remote.dto.ConsentChoicesRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.ConsentPurposeUpdateDto
import com.mindfulai.studentwellbeing.domain.model.ConsentChoices
import com.mindfulai.studentwellbeing.domain.model.ConsentPurpose
import com.mindfulai.studentwellbeing.domain.model.ConsentStatuses
import com.mindfulai.studentwellbeing.domain.model.PrivacyConsent
import com.mindfulai.studentwellbeing.domain.model.Recommendation
import com.mindfulai.studentwellbeing.domain.repository.WellbeingRepository
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.withContext
import javax.inject.Inject
import javax.inject.Singleton

@Singleton
class WellbeingRepositoryImpl @Inject constructor(
    private val api: MindfulAiApi,
    private val dao: RecommendationDao,
    private val cloudAccess: ConsentAwareCloudAccess,
    private val dispatchers: DispatcherProvider
) : WellbeingRepository {

    override fun getCachedRecommendations(): Flow<List<Recommendation>> {
        return dao.getCachedRecommendations().map { list -> list.map { it.toDomain() } }
    }

    override suspend fun refreshRecommendations(): Resource<List<Recommendation>> =
        withContext(dispatchers.io) {
            try {
                val response = cloudAccess.withAnyConsent(setOf(ConsentPurpose.WELLBEING_ASSESSMENTS, ConsentPurpose.DEVICE_USAGE)) { api.getRecommendations() }
                val domainList = response.recommendations.map { it.toDomain() }
                dao.clearAll()
                dao.insertAll(domainList.map { it.toEntity() })
                AppLogger.i("WellbeingRepository", "Cached ${domainList.size} recommendations.")
                Resource.Success(domainList)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                AppLogger.e("WellbeingRepository", "Failed to refresh recommendations", e)
                Resource.Error(ErrorHandler.parseError(e), e)
            }
        }

    override suspend fun getPrivacyStatus(): Resource<PrivacyConsent> =
        withContext(dispatchers.io) {
            try {
                val response = api.getPrivacy()
                Resource.Success(response.toDomain())
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                AppLogger.e("WellbeingRepository", "Failed to fetch privacy status", e)
                Resource.Error(ErrorHandler.parseError(e), e)
            }
        }

    override suspend fun updateConsentChoices(choices: ConsentChoices): Resource<ConsentStatuses> =
        withContext(dispatchers.io) {
            try {
                val current = cloudAccess.localChoices()
                val withdrawals = ConsentPurpose.values().filter { current[it] == true && choices[it] != true }.toSet()
                if (withdrawals.isNotEmpty()) cloudAccess.closePurposes(withdrawals)
                val response = api.updateConsentChoices(ConsentChoicesRequestDto(
                    purposes = ConsentPurpose.values().associate { it.wireValue to (choices[it] == true) }
                ))
                val statuses = response.toDomain()
                cloudAccess.updateLocalChoices(statuses.mapValues { it.value.granted })
                Resource.Success(statuses)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                AppLogger.e("WellbeingRepository", "Failed to save purpose-specific consent", e)
                Resource.Error(ErrorHandler.parseError(e), e)
            }
        }

    override suspend fun updateConsentPurpose(purpose: ConsentPurpose, granted: Boolean): Resource<ConsentStatuses> =
        withContext(dispatchers.io) {
            if (!granted) cloudAccess.closePurposes(setOf(purpose))
            try {
                val response = if (granted) {
                    api.updateConsentPurpose(purpose.wireValue, ConsentPurposeUpdateDto(true))
                } else {
                    api.withdrawConsentPurpose(purpose.wireValue)
                }
                val statuses = response.toDomain()
                val locallyConfirmed = statuses[purpose]?.granted == granted
                val localChoices = cloudAccess.localChoices() + (purpose to (granted && locallyConfirmed))
                cloudAccess.updateLocalChoices(localChoices)
                Resource.Success(statuses)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                AppLogger.e("WellbeingRepository", "Failed to update purpose-specific consent", e)
                Resource.Error(ErrorHandler.parseError(e), e)
            }
        }
}
