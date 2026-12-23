package com.mindfulcampus.guardian

import android.content.Context
import androidx.hilt.work.HiltWorker
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.core.consent.ConsentAwareCloudAccess
import com.mindfulai.studentwellbeing.core.datastore.TokenDataStore
import com.mindfulai.studentwellbeing.data.remote.MindfulAiApi
import com.mindfulai.studentwellbeing.domain.model.ConsentPurpose
import com.mindfulai.studentwellbeing.domain.model.DeviceUsageSummary
import com.mindfulai.studentwellbeing.domain.repository.UsageRepository
import dagger.assisted.Assisted
import dagger.assisted.AssistedInject
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.firstOrNull
import retrofit2.HttpException
import java.io.IOException
import java.time.Instant

/** Periodic upload using the same encrypted token store, Retrofit client and refresh policy as the app. */
@HiltWorker
class GuardianSyncWorker @AssistedInject constructor(
    @Assisted appContext: Context,
    @Assisted workerParams: WorkerParameters,
    private val api: MindfulAiApi,
    private val tokenDataStore: TokenDataStore,
    private val cloudAccess: ConsentAwareCloudAccess,
    private val usageRepository: UsageRepository
) : CoroutineWorker(appContext, workerParams) {

    override suspend fun doWork(): Result {
        if (!eligible()) return Result.success()
        return try {
            // This authenticated API call uses TokenAuthenticator; expired access
            // tokens follow the same serialized refresh-and-rotate path as foreground calls.
            val serverConsent = api.getConsentStatus()
                .purposes[ConsentPurpose.DEVICE_USAGE.wireValue]?.granted == true
            if (!serverConsent) {
                cloudAccess.revokeLocalConsent(ConsentPurpose.DEVICE_USAGE)
                return Result.success()
            }
            if (!eligible()) return Result.success()

            // Drain any pending logical records before collecting another snapshot.
            // A timeout after server acceptance therefore retries the same persisted key.
            when (val pending = usageRepository.syncPendingUsage { eligible() }) {
                is Resource.Error -> return resultFor(pending.cause)
                is Resource.Success -> if (pending.data > 0) return Result.success()
                Resource.Loading -> return transientFailure()
            }
            if (!eligible()) return Result.success()

            val snapshot = UsageStatsRepository(applicationContext).today()
            if (!eligible()) return Result.success()
            val record = DeviceUsageSummary(
                capturedAt = Instant.now().toString(),
                totalMinutes = snapshot.totalMinutes.coerceIn(0L, 1440L).toInt(),
                socialMinutes = snapshot.socialMinutes.coerceIn(0L, snapshot.totalMinutes.coerceIn(0L, 1440L)).toInt(),
                appBreakdown = snapshot.apps.take(100).associate {
                    it.packageName to it.minutes.coerceIn(0L, 1440L).toInt()
                }
            )
            when (val saved = usageRepository.recordDeviceUsage(record)) {
                is Resource.Error -> return resultFor(saved.cause)
                is Resource.Success -> Unit
                Resource.Loading -> return transientFailure()
            }
            if (!eligible()) return Result.success()
            when (val upload = usageRepository.syncPendingUsage { eligible() }) {
                is Resource.Error -> resultFor(upload.cause)
                is Resource.Success -> Result.success()
                Resource.Loading -> transientFailure()
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (error: HttpException) {
            when (error.code()) {
                401 -> Result.success() // Authenticator invalidates rejected refresh sessions.
                403 -> {
                    cloudAccess.revokeLocalConsent(ConsentPurpose.DEVICE_USAGE)
                    Result.success()
                }
                else -> if (isTransient(error.code())) transientFailure() else Result.success()
            }
        } catch (_: IOException) {
            transientFailure()
        }
    }

    private suspend fun eligible(): Boolean {
        val accessToken = tokenDataStore.accessTokenFlow.firstOrNull()
        val refreshToken = tokenDataStore.refreshTokenFlow.firstOrNull()
        return GuardianPreferences.mayRunSync(
            deletionPending = GuardianPreferences.isDataDeletionPending(applicationContext),
            deviceUsageConsent = cloudAccess.hasLocalConsent(ConsentPurpose.DEVICE_USAGE),
            hasUsageAccess = GuardianPreferences.hasUsageAccess(applicationContext),
            hasSession = hasMainAuthSession(accessToken, refreshToken),
            guardianEnabled = GuardianPreferences.mode(applicationContext) != GuardianMode.OFF
        )
    }

    private fun resultFor(cause: Throwable?): Result = when (cause) {
        is CancellationException -> throw cause
        is IOException -> transientFailure()
        is HttpException -> if (isTransient(cause.code())) transientFailure() else Result.success()
        else -> Result.success()
    }

    private fun transientFailure(): Result =
        if (GuardianPreferences.shouldRetryTransientFailure(runAttemptCount)) Result.retry() else Result.success()

    private fun isTransient(statusCode: Int): Boolean = statusCode == 408 || statusCode == 429 || statusCode >= 500
}

internal fun hasMainAuthSession(accessToken: String?, refreshToken: String?): Boolean =
    !accessToken.isNullOrBlank() && !refreshToken.isNullOrBlank()
