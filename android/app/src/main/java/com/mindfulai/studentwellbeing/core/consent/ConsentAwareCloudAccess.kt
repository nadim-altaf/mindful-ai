package com.mindfulai.studentwellbeing.core.consent

import android.content.Context
import androidx.work.WorkManager
import com.mindfulai.studentwellbeing.core.datastore.AppPreferences
import com.mindfulai.studentwellbeing.domain.model.ConsentChoices
import com.mindfulai.studentwellbeing.domain.model.ConsentPurpose
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.first
import javax.inject.Inject
import javax.inject.Singleton

class ConsentRequiredException : IllegalStateException(
    "The matching purpose-specific consent is not active."
)

/** Purpose-aware local gate for cancellable requests and device-usage work. */
@Singleton
open class ConsentAwareCloudAccess @Inject constructor(
    @ApplicationContext private val context: Context,
    private val appPreferences: AppPreferences
) {
    private val activeLock = Any()
    private val activeRequests = mutableMapOf<ConsentPurpose, MutableSet<Job>>()
    private val locallyRevoked = mutableSetOf<ConsentPurpose>()

    suspend fun deviceUsageConsentGeneration(): Long = appPreferences.deviceUsageConsentGeneration()

    suspend fun hasLocalConsent(purpose: ConsentPurpose): Boolean {
        val consent = appPreferences.consentChoicesFlow.first()[purpose] == true
        return synchronized(activeLock) { consent && purpose !in locallyRevoked }
    }

    suspend fun localChoices(): ConsentChoices = appPreferences.consentChoicesFlow.first()

    suspend fun <T> withConsent(purpose: ConsentPurpose, request: suspend () -> T): T =
        withPurposes(setOf(purpose), requireAll = true, request = request)

    suspend fun <T> withAnyConsent(purposes: Set<ConsentPurpose>, request: suspend () -> T): T =
        withPurposes(purposes, requireAll = false, request = request)

    private suspend fun <T> withPurposes(
        purposes: Set<ConsentPurpose>,
        requireAll: Boolean,
        request: suspend () -> T
    ): T {
        val observed = appPreferences.consentChoicesFlow.first()
        val allowed = synchronized(activeLock) {
            purposes.filter { observed[it] == true && it !in locallyRevoked }.toSet()
        }
        if (allowed.isEmpty() || (requireAll && allowed.size != purposes.size)) throw ConsentRequiredException()
        val job = currentCoroutineContext()[Job] ?: throw ConsentRequiredException()
        synchronized(activeLock) {
            if (allowed.any { it in locallyRevoked }) throw ConsentRequiredException()
            allowed.forEach { activeRequests.getOrPut(it) { mutableSetOf() }.add(job) }
        }
        try {
            currentCoroutineContext().ensureActive()
            return request()
        } finally {
            synchronized(activeLock) {
                allowed.forEach { purpose ->
                    activeRequests[purpose]?.let { jobs ->
                        jobs.remove(job)
                        if (jobs.isEmpty()) activeRequests.remove(purpose)
                    }
                }
            }
        }
    }

    suspend fun updateLocalChoices(choices: ConsentChoices) {
        val previous = appPreferences.consentChoicesFlow.first()
        val withdrawn = ConsentPurpose.values().filter { previous[it] == true && choices[it] != true }
        val jobs = synchronized(activeLock) {
            withdrawn.forEach { locallyRevoked.add(it) }
            withdrawn.flatMap { activeRequests[it].orEmpty() }.toSet()
        }
        jobs.forEach { it.cancel(CancellationException("A data-purpose consent was withdrawn.")) }
        if (ConsentPurpose.DEVICE_USAGE in withdrawn) cancelGuardianWork()
        if (ConsentPurpose.DEVICE_USAGE in withdrawn) appPreferences.advanceDeviceUsageConsentGeneration()

        appPreferences.setConsentChoices(choices)
        synchronized(activeLock) {
            ConsentPurpose.values().filter { choices[it] == true }.forEach { locallyRevoked.remove(it) }
        }
    }

    suspend fun closePurposes(purposes: Set<ConsentPurpose>) {
        val current = appPreferences.consentChoicesFlow.first().toMutableMap()
        val jobs = synchronized(activeLock) {
            purposes.forEach { locallyRevoked.add(it) }
            purposes.flatMap { activeRequests[it].orEmpty() }.toSet()
        }
        jobs.forEach { it.cancel(CancellationException("A data-purpose consent was withdrawn.")) }
        if (ConsentPurpose.DEVICE_USAGE in purposes) cancelGuardianWork()
        if (ConsentPurpose.DEVICE_USAGE in purposes) appPreferences.advanceDeviceUsageConsentGeneration()
        purposes.forEach { current[it] = false }
        appPreferences.setConsentChoices(current)
    }

    suspend fun revokeLocalConsent(purpose: ConsentPurpose) {
        closePurposes(setOf(purpose))
    }

    suspend fun revokeAllLocalConsent() {
        closePurposes(ConsentPurpose.values().toSet())
    }

    internal open fun cancelGuardianWork() {
        WorkManager.getInstance(context).cancelUniqueWork(GUARDIAN_SYNC_WORK_NAME)
    }

    companion object {
        const val GUARDIAN_SYNC_WORK_NAME = "guardian-usage-sync"
    }
}
