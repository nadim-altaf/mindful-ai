package com.mindfulcampus.guardian

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkRequest
import com.mindfulai.studentwellbeing.core.consent.ConsentAwareCloudAccess
import com.mindfulai.studentwellbeing.core.datastore.TokenDataStore
import com.mindfulai.studentwellbeing.domain.model.ConsentPurpose
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.flow.firstOrNull
import java.util.concurrent.TimeUnit
import javax.inject.Inject
import javax.inject.Singleton

/** Owns the one unique Guardian periodic job; no auth material is stored in WorkManager input. */
@Singleton
class GuardianSyncScheduler @Inject constructor(
    @ApplicationContext private val context: Context,
    private val tokens: TokenDataStore,
    private val cloudAccess: ConsentAwareCloudAccess
) {
    suspend fun reconcile() {
        val access = tokens.accessTokenFlow.firstOrNull()
        val refresh = tokens.refreshTokenFlow.firstOrNull()
        val shouldSchedule = GuardianPreferences.mayScheduleSync(
            deletionPending = GuardianPreferences.isDataDeletionPending(context),
            deviceUsageConsent = cloudAccess.hasLocalConsent(ConsentPurpose.DEVICE_USAGE),
            hasUsageAccess = GuardianPreferences.hasUsageAccess(context),
            hasSession = hasMainAuthSession(access, refresh),
            guardianEnabled = GuardianPreferences.mode(context) != GuardianMode.OFF
        )
        if (!shouldSchedule) {
            cancel()
            return
        }
        val request = PeriodicWorkRequestBuilder<GuardianSyncWorker>(
            GuardianPreferences.PERIODIC_SYNC_INTERVAL_HOURS,
            TimeUnit.HOURS
        ).setConstraints(
            Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()
        ).setBackoffCriteria(
            BackoffPolicy.EXPONENTIAL,
            WorkRequest.MIN_BACKOFF_MILLIS,
            TimeUnit.MILLISECONDS
        ).build()
        WorkManager.getInstance(context).enqueueUniquePeriodicWork(
            ConsentAwareCloudAccess.GUARDIAN_SYNC_WORK_NAME,
            GuardianPreferences.PERIODIC_SYNC_EXISTING_POLICY,
            request
        )
    }

    fun cancel() {
        WorkManager.getInstance(context).cancelUniqueWork(ConsentAwareCloudAccess.GUARDIAN_SYNC_WORK_NAME)
    }
}
