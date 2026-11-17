package com.mindfulcampus.guardian

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import java.time.Instant

class GuardianSyncWorker(
    appContext: Context,
    workerParams: WorkerParameters
) : CoroutineWorker(appContext, workerParams) {
    override suspend fun doWork(): Result {
        val tokenStore = TokenStore(applicationContext)
        if (tokenStore.get() == null) return Result.success()

        return try {
            val snapshot = UsageStatsRepository(applicationContext).today()
            val api = GuardianApiFactory.create(applicationContext)
            val privacy = try {
                api.privacy()
            } catch (error: retrofit2.HttpException) {
                if (error.code() != 401) throw error
                val refresh = tokenStore.getRefresh() ?: return Result.success()
                tokenStore.save(api.refresh(RefreshRequest(refresh)))
                api.privacy()
            }
            if (!privacy.consent_active) return Result.success()
            try {
                api.uploadUsage(snapshot.toPayload())
            } catch (error: retrofit2.HttpException) {
                if (error.code() != 401) throw error
                val refresh = tokenStore.getRefresh() ?: return Result.success()
                tokenStore.save(api.refresh(RefreshRequest(refresh)))
                api.uploadUsage(snapshot.toPayload())
            }
            Result.success()
        } catch (error: retrofit2.HttpException) {
            when {
                error.code() == 401 -> {
                    tokenStore.clear()
                    Result.success()
                }
                error.code() in 400..499 -> Result.success()
                else -> Result.retry()
            }
        } catch (_: java.io.IOException) {
            Result.retry()
        }
    }
}

fun UsageSnapshot.toPayload(): DeviceUsagePayload = DeviceUsagePayload(
    captured_at = Instant.now().toString(),
    total_minutes = totalMinutes.coerceAtMost(1440).toInt(),
    social_minutes = socialMinutes.coerceAtMost(totalMinutes).coerceAtMost(1440).toInt(),
    app_breakdown = apps
        .take(100)
        .associate { it.packageName to it.minutes.coerceAtMost(1440).toInt() }
)
