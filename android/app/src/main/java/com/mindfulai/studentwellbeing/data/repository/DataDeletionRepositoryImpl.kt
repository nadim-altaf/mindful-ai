package com.mindfulai.studentwellbeing.data.repository

import android.content.Context
import com.mindfulcampus.guardian.GuardianPreferences
import com.mindfulcampus.guardian.TokenStore
import com.mindfulai.studentwellbeing.core.common.AppLogger
import com.mindfulai.studentwellbeing.core.common.DispatcherProvider
import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.core.consent.ConsentAwareCloudAccess
import com.mindfulai.studentwellbeing.core.datastore.TokenDataStore
import com.mindfulai.studentwellbeing.core.database.AppDatabase
import com.mindfulai.studentwellbeing.core.network.ErrorHandler
import com.mindfulai.studentwellbeing.data.remote.MindfulAiApi
import com.mindfulai.studentwellbeing.domain.model.DataDeletionResult
import com.mindfulai.studentwellbeing.domain.repository.DataDeletionRepository
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.withContext
import javax.inject.Inject
import javax.inject.Singleton

@Singleton
class LocalAccountDataCleaner @Inject constructor(
    @ApplicationContext private val context: Context,
    private val cloudAccess: ConsentAwareCloudAccess,
    private val database: AppDatabase,
    private val tokenDataStore: TokenDataStore
) {
    suspend fun clearAfterServerConfirmation(): Boolean {
        var complete = true
        suspend fun attempt(action: suspend () -> Unit) {
            try {
                action()
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (_: Exception) {
                complete = false
            }
        }

        attempt { cloudAccess.revokeAllLocalConsent() }
        attempt { database.deviceUsageDao().deleteAll() }
        attempt { database.recommendationDao().clearAll() }
        attempt { GuardianPreferences.resetAfterDataDeletion(context) }
        attempt { TokenStore(context).clear() }
        attempt { tokenDataStore.clearTokens() }
        return complete
    }
}

@Singleton
class DataDeletionRepositoryImpl @Inject constructor(
    private val api: MindfulAiApi,
    private val localCleaner: LocalAccountDataCleaner,
    private val dispatchers: DispatcherProvider
) : DataDeletionRepository {
    override suspend fun deleteMyData(): Resource<DataDeletionResult> = withContext(dispatchers.io) {
        try {
            val response = api.deleteMyData()
            if (!response.deleted) {
                return@withContext Resource.Error("The server did not confirm deletion. Your local data and session were kept.")
            }
            val localCleanupComplete = withContext(NonCancellable) {
                localCleaner.clearAfterServerConfirmation()
            }
            Resource.Success(DataDeletionResult(localCleanupComplete))
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (error: Exception) {
            AppLogger.w("DataDeletionRepository", "The server did not confirm the personal-data deletion request.")
            Resource.Error(ErrorHandler.parseError(error), error)
        }
    }
}
