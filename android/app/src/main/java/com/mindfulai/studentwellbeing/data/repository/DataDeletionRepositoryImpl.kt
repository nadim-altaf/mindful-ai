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
class GuardianSessionCleaner @Inject constructor(
    @ApplicationContext private val context: Context
) {
    fun clear() = TokenStore(context).clear()
}

@Singleton
class LocalAccountDataCleaner @Inject constructor(
    @ApplicationContext private val context: Context,
    private val cloudAccess: ConsentAwareCloudAccess,
    private val database: AppDatabase,
    private val tokenDataStore: TokenDataStore,
    private val guardianSessionCleaner: GuardianSessionCleaner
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

        // Close the in-process gate and cancel in-flight work before touching stores.
        attempt { cloudAccess.revokeAllLocalConsent() }
        // Persist a worker gate before any best-effort cleanup. Leave it set if
        // any cleanup step fails so queued work cannot resume after this screen exits.
        attempt { GuardianPreferences.markDataDeletionPending(context) }
        attempt { database.deviceUsageDao().deleteAll() }
        attempt { database.recommendationDao().clearAll() }
        attempt { guardianSessionCleaner.clear() }
        attempt { tokenDataStore.clearTokens() }
        if (complete) attempt { GuardianPreferences.resetAfterDataDeletion(context) }
        return complete
    }
}

@Singleton
class DataDeletionRepositoryImpl @Inject constructor(
    private val api: MindfulAiApi,
    private val localCleaner: LocalAccountDataCleaner,
    private val dispatchers: DispatcherProvider
) : DataDeletionRepository {
    override suspend fun retryLocalCleanup(): Resource<DataDeletionResult> = withContext(dispatchers.io) {
        try {
            val complete = withContext(NonCancellable) { localCleaner.clearAfterServerConfirmation() }
            Resource.Success(DataDeletionResult(localCleanupComplete = complete))
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (error: Exception) {
            AppLogger.w("DataDeletionRepository", "Local cleanup retry did not complete after confirmed server deletion.")
            Resource.Error("Server deletion is complete, but device cleanup is still incomplete. Retry or sign out and clear app storage in Android Settings.", error)
        }
    }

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
