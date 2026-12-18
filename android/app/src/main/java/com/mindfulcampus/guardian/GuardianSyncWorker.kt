package com.mindfulcampus.guardian

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import java.time.Instant
import com.mindfulai.studentwellbeing.core.datastore.AppPreferences
import com.mindfulai.studentwellbeing.core.consent.ConsentAwareCloudAccess
import com.mindfulai.studentwellbeing.core.consent.ConsentRequiredException
import com.mindfulai.studentwellbeing.domain.model.ConsentPurpose
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive

class GuardianSyncWorker(
    appContext: Context,
    workerParams: WorkerParameters
) : CoroutineWorker(appContext, workerParams) {
    override suspend fun doWork(): Result {
        val appPreferences = AppPreferences(applicationContext)
        val cloudAccess = ConsentAwareCloudAccess(applicationContext, appPreferences)
        val tokenStore = TokenStore(applicationContext)
        if (!mayRunGuardianSync(cloudAccess, tokenStore.get() != null)) return Result.success()

        return try {
            val api = GuardianApiFactory.create(applicationContext)
            val consent = try {
                api.consent()
            } catch (error: retrofit2.HttpException) {
                if (error.code() != 401) throw error
                val refresh = tokenStore.getRefresh() ?: return Result.success()
                tokenStore.save(api.refresh(RefreshRequest(refresh)))
                api.consent()
            }
            if (consent.purposes[ConsentPurpose.DEVICE_USAGE.wireValue]?.granted != true) {
                cloudAccess.revokeLocalConsent(ConsentPurpose.DEVICE_USAGE)
                return Result.success()
            }
            // Consent and runtime permissions are rechecked before local usage is queried.
            if (!mayRunGuardianSync(cloudAccess, tokenStore.get() != null)) return Result.success()
            val snapshot = UsageStatsRepository(applicationContext).today()
            withGuardianUploadConsent(cloudAccess) {
                if (!mayRunGuardianSync(cloudAccess, tokenStore.get() != null)) {
                    throw ConsentRequiredException()
                }
                try {
                    api.uploadUsage(snapshot.toPayload())
                } catch (error: retrofit2.HttpException) {
                    if (error.code() != 401) throw error
                    val refresh = tokenStore.getRefresh() ?: return@withGuardianUploadConsent
                    tokenStore.save(api.refresh(RefreshRequest(refresh)))
                    if (!mayRunGuardianSync(cloudAccess, tokenStore.get() != null)) return@withGuardianUploadConsent
                    currentCoroutineContext().ensureActive()
                    api.uploadUsage(snapshot.toPayload())
                }
            }
            Result.success()
        } catch (error: retrofit2.HttpException) {
            when {
                error.code() == 401 -> {
                    tokenStore.clear()
                    Result.success()
                }
                error.code() in 400..499 -> Result.success()
                else -> if (GuardianPreferences.shouldRetryTransientFailure(runAttemptCount)) Result.retry() else Result.success()
            }
        } catch (_: java.io.IOException) {
            if (GuardianPreferences.shouldRetryTransientFailure(runAttemptCount)) Result.retry() else Result.success()
        } catch (_: ConsentRequiredException) {
            // Consent was withdrawn after the initial check; do not retry or upload.
            Result.success()
        } catch (error: CancellationException) {
            throw error
        }
    }
}

private suspend fun GuardianSyncWorker.mayRunGuardianSync(
    cloudAccess: ConsentAwareCloudAccess,
    hasSession: Boolean
): Boolean = GuardianPreferences.mayRunSync(
    deletionPending = GuardianPreferences.isDataDeletionPending(applicationContext),
    deviceUsageConsent = cloudAccess.hasLocalConsent(ConsentPurpose.DEVICE_USAGE),
    hasUsageAccess = GuardianPreferences.hasUsageAccess(applicationContext),
    hasSession = hasSession,
    guardianEnabled = GuardianPreferences.mode(applicationContext) != GuardianMode.OFF
)

internal suspend fun <T> withGuardianUploadConsent(
    cloudAccess: ConsentAwareCloudAccess,
    upload: suspend () -> T
): T = cloudAccess.withConsent(ConsentPurpose.DEVICE_USAGE) {
    currentCoroutineContext().ensureActive()
    upload()
}

fun UsageSnapshot.toPayload(): DeviceUsagePayload = DeviceUsagePayload(
    captured_at = Instant.now().toString(),
    total_minutes = totalMinutes.coerceAtMost(1440).toInt(),
    social_minutes = socialMinutes.coerceAtMost(totalMinutes).coerceAtMost(1440).toInt(),
    app_breakdown = apps
        .take(100)
        .associate { it.packageName to it.minutes.coerceAtMost(1440).toInt() }
)
