package com.mindfulai.studentwellbeing.data.repository

import com.mindfulai.studentwellbeing.core.common.AppLogger
import com.mindfulai.studentwellbeing.core.common.DispatcherProvider
import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.core.datastore.AppPreferences
import com.mindfulai.studentwellbeing.core.network.ErrorHandler
import com.mindfulai.studentwellbeing.data.local.dao.RecommendationDao
import com.mindfulai.studentwellbeing.data.mapper.toDomain
import com.mindfulai.studentwellbeing.data.mapper.toEntity
import com.mindfulai.studentwellbeing.data.remote.MindfulAiApi
import com.mindfulai.studentwellbeing.domain.model.PrivacyConsent
import com.mindfulai.studentwellbeing.domain.model.Recommendation
import com.mindfulai.studentwellbeing.domain.repository.WellbeingRepository
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.withContext
import javax.inject.Inject
import javax.inject.Singleton

@Singleton
class WellbeingRepositoryImpl @Inject constructor(
    private val api: MindfulAiApi,
    private val dao: RecommendationDao,
    private val appPreferences: AppPreferences,
    private val dispatchers: DispatcherProvider
) : WellbeingRepository {

    override fun getCachedRecommendations(): Flow<List<Recommendation>> {
        return dao.getCachedRecommendations().map { list -> list.map { it.toDomain() } }
    }

    override suspend fun refreshRecommendations(): Resource<List<Recommendation>> =
        withContext(dispatchers.io) {
            try {
                val response = api.getRecommendations()
                val domainList = response.recommendations.map { it.toDomain() }
                dao.clearAll()
                dao.insertAll(domainList.map { it.toEntity() })
                AppLogger.i("WellbeingRepository", "Cached ${domainList.size} recommendations.")
                Resource.Success(domainList)
            } catch (e: Exception) {
                AppLogger.e("WellbeingRepository", "Failed to refresh recommendations", e)
                Resource.Error(ErrorHandler.parseError(e), e)
            }
        }

    override suspend fun getPrivacyStatus(): Resource<PrivacyConsent> =
        withContext(dispatchers.io) {
            try {
                val response = api.getPrivacy()
                appPreferences.setConsentGiven(response.consentActive)
                Resource.Success(response.toDomain())
            } catch (e: Exception) {
                AppLogger.e("WellbeingRepository", "Failed to fetch privacy status", e)
                Resource.Error(ErrorHandler.parseError(e), e)
            }
        }

    override suspend fun giveConsent(): Resource<Boolean> =
        withContext(dispatchers.io) {
            try {
                val response = api.giveConsent()
                appPreferences.setConsentGiven(response.consentGiven)
                AppLogger.i("WellbeingRepository", "Consent granted on campus backend: ${response.consentGiven}")
                Resource.Success(response.consentGiven)
            } catch (e: Exception) {
                AppLogger.e("WellbeingRepository", "Failed to give consent", e)
                Resource.Error(ErrorHandler.parseError(e), e)
            }
        }

    override suspend fun withdrawConsent(): Resource<Boolean> =
        withContext(dispatchers.io) {
            try {
                val response = api.withdrawConsent()
                appPreferences.setConsentGiven(false)
                AppLogger.i("WellbeingRepository", "Consent withdrawn on campus backend.")
                Resource.Success(response.consentGiven)
            } catch (e: Exception) {
                AppLogger.e("WellbeingRepository", "Failed to withdraw consent", e)
                Resource.Error(ErrorHandler.parseError(e), e)
            }
        }
}
