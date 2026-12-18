package com.mindfulcampus.guardian

import android.app.Application
import android.content.Context
import android.content.Intent
import android.provider.Settings
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.mindfulai.studentwellbeing.core.consent.ConsentAwareCloudAccess
import com.mindfulai.studentwellbeing.core.datastore.AppPreferences
import com.mindfulai.studentwellbeing.domain.model.ConsentPurpose
import androidx.work.Constraints
import androidx.work.BackoffPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkRequest
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.CancellationException
import retrofit2.HttpException
import java.io.IOException
import java.util.concurrent.TimeUnit

data class GuardianUiState(
    val usage: UsageSnapshot? = null,
    val mode: GuardianMode = GuardianMode.OFF,
    val strictMode: Boolean = false,
    val selectedPackages: Set<String> = emptySet(),
    val message: String? = null,
    val isLoggedIn: Boolean = false,
    val consentActive: Boolean? = null,
    val syncing: Boolean = false,
    val recommendations: List<Recommendation> = emptyList()
)

class GuardianViewModel(application: Application) : AndroidViewModel(application) {
    private val context = application.applicationContext
    private val repository = UsageStatsRepository(context)
    private val api = GuardianApiFactory.create(context)
    private val tokenStore = TokenStore(context)
    private val appPreferences = AppPreferences(context)
    private val cloudAccess = ConsentAwareCloudAccess(context, appPreferences)
    private val _state = MutableStateFlow(
        GuardianUiState(
            mode = if (GuardianPreferences.isDataDeletionPending(context)) GuardianMode.OFF else GuardianPreferences.mode(context),
            strictMode = GuardianPreferences.strictMode(context),
            selectedPackages = GuardianPreferences.blockedPackages(context),
            isLoggedIn = !GuardianPreferences.isDataDeletionPending(context) && tokenStore.get() != null
        )
    )
    val state: StateFlow<GuardianUiState> = _state

    fun refresh() {
        viewModelScope.launch(Dispatchers.IO) {
            if (GuardianPreferences.isDataDeletionPending(context)) {
                WorkManager.getInstance(context).cancelUniqueWork(ConsentAwareCloudAccess.GUARDIAN_SYNC_WORK_NAME)
                _state.value = _state.value.copy(mode = GuardianMode.OFF, message = "Monitoring is disabled while confirmed deletion cleanup is incomplete.")
                return@launch
            }
            if (!hasUsageAccess()) {
                WorkManager.getInstance(context).cancelUniqueWork(ConsentAwareCloudAccess.GUARDIAN_SYNC_WORK_NAME)
                _state.value = _state.value.copy(message = "Usage access is required before reading app time.")
                return@launch
            }
            _state.value = _state.value.copy(usage = repository.today(), message = null)
        }
    }

    fun setMode(mode: GuardianMode) {
        if (GuardianPreferences.isDataDeletionPending(context)) {
            _state.value = _state.value.copy(mode = GuardianMode.OFF, message = "Monitoring is disabled while confirmed deletion cleanup is incomplete.")
            return
        }
        if (mode != GuardianMode.OFF && !hasUsageAccess()) {
            _state.value = _state.value.copy(message = "Grant Usage Access in Android Settings before enabling Guardian monitoring.")
            return
        }
        GuardianPreferences.setMode(context, mode)
        _state.value = _state.value.copy(mode = mode)
        if (mode == GuardianMode.OFF) {
            WorkManager.getInstance(context).cancelUniqueWork(ConsentAwareCloudAccess.GUARDIAN_SYNC_WORK_NAME)
        } else if (_state.value.consentActive == true && hasUsageAccess()) {
            viewModelScope.launch(Dispatchers.IO) { scheduleSync(consentGranted = true) }
        }
    }

    fun setStrict(enabled: Boolean) {
        GuardianPreferences.setStrictMode(context, enabled)
        _state.value = _state.value.copy(strictMode = enabled)
    }

    fun togglePackage(packageName: String) {
        val selected = _state.value.selectedPackages.toMutableSet()
        if (!selected.add(packageName)) selected.remove(packageName)
        GuardianPreferences.setBlockedPackages(context, selected)
        _state.value = _state.value.copy(selectedPackages = selected)
    }

    fun setLimit(packageName: String, minutes: Int) {
        GuardianPreferences.setLimit(context, packageName, minutes)
    }

    fun login(email: String, password: String) {
        viewModelScope.launch(Dispatchers.IO) {
            _state.value = _state.value.copy(message = null)
            try {
                val response = api.login(LoginRequest(email.trim(), password))
                if (response.role != "student") {
                    _state.value = _state.value.copy(message = "Only student accounts can connect the Guardian.")
                    return@launch
                }
                if (GuardianPreferences.isDataDeletionPending(context)) {
                    tokenStore.clear()
                    _state.value = _state.value.copy(
                        isLoggedIn = false,
                        consentActive = false,
                        message = "Device cleanup from a confirmed deletion is incomplete. Retry cleanup in MINDFUL AI or clear this app's storage in Android Settings."
                    )
                    return@launch
                }
                tokenStore.save(response)
                val deviceUsageGranted = api.consent().purposes[ConsentPurpose.DEVICE_USAGE.wireValue]?.granted == true
                val locallyConsented = cloudAccess.hasLocalConsent(ConsentPurpose.DEVICE_USAGE)
                if (deviceUsageGranted && locallyConsented && hasUsageAccess() && GuardianPreferences.mode(context) != GuardianMode.OFF) {
                    scheduleSync(consentGranted = true)
                } else {
                    WorkManager.getInstance(context).cancelUniqueWork(ConsentAwareCloudAccess.GUARDIAN_SYNC_WORK_NAME)
                    if (!deviceUsageGranted) cloudAccess.revokeLocalConsent(ConsentPurpose.DEVICE_USAGE)
                }
                _state.value = _state.value.copy(
                    isLoggedIn = true,
                    consentActive = deviceUsageGranted && locallyConsented,
                    message = if (deviceUsageGranted && locallyConsented && hasUsageAccess() && GuardianPreferences.mode(context) != GuardianMode.OFF) {
                        "Connected. Aggregate sync is enabled by your active consent."
                    } else if (!hasUsageAccess()) {
                        "Connected. Grant Usage Access and choose a Guardian mode before periodic sync can start."
                    } else if (GuardianPreferences.mode(context) == GuardianMode.OFF) {
                        "Connected. Choose a Guardian mode to enable periodic sync; manual local use remains available."
                    } else {
                        "Connected. Give consent in the web platform before syncing usage."
                    }
                )
            } catch (error: HttpException) {
                _state.value = _state.value.copy(message = "Sign-in failed (${error.code()}). Check your account and API address.")
            } catch (_: IOException) {
                _state.value = _state.value.copy(message = "The wellbeing service could not be reached.")
            }
        }
    }

    fun logout() {
        val refresh = tokenStore.getRefresh()
        viewModelScope.launch(Dispatchers.IO) {
            cloudAccess.revokeAllLocalConsent()
            refresh?.let { runCatching { api.logout(RefreshRequest(it)) } }
            tokenStore.clear()
            _state.value = _state.value.copy(
                isLoggedIn = false,
                consentActive = null,
                recommendations = emptyList(),
                message = "Disconnected. Device usage remains on this device."
            )
        }
        WorkManager.getInstance(context).cancelUniqueWork(ConsentAwareCloudAccess.GUARDIAN_SYNC_WORK_NAME)
    }

    fun syncNow() {
        viewModelScope.launch(Dispatchers.IO) {
            if (GuardianPreferences.isDataDeletionPending(context)) {
                _state.value = _state.value.copy(
                    mode = GuardianMode.OFF,
                    consentActive = false,
                    syncing = false,
                    message = "Sync is blocked while confirmed deletion cleanup is incomplete."
                )
                return@launch
            }
            if (tokenStore.get() == null) {
                _state.value = _state.value.copy(message = "Connect a student account before syncing.")
                return@launch
            }
            if (!cloudAccess.hasLocalConsent(ConsentPurpose.DEVICE_USAGE)) {
                _state.value = _state.value.copy(
                    consentActive = false,
                    syncing = false,
                    message = "Sync is paused until informed consent is given in MINDFUL AI."
                )
                cloudAccess.revokeLocalConsent(ConsentPurpose.DEVICE_USAGE)
                return@launch
            }
            _state.value = _state.value.copy(syncing = true, message = null)
            try {
                val deviceUsageGranted = privacyWithRefresh().purposes[ConsentPurpose.DEVICE_USAGE.wireValue]?.granted == true
                if (!deviceUsageGranted) {
                    cloudAccess.revokeLocalConsent(ConsentPurpose.DEVICE_USAGE)
                    _state.value = _state.value.copy(
                        consentActive = false,
                        syncing = false,
                        message = "Sync is paused until active consent is given in the web platform."
                    )
                    return@launch
                }
                val snapshot = _state.value.usage ?: repository.today()
                uploadWithRefresh(snapshot)
                val recommendations = cloudAccess.withConsent(ConsentPurpose.DEVICE_USAGE) {
                    api.recommendations().recommendations
                }
                _state.value = _state.value.copy(
                    usage = snapshot,
                    consentActive = true,
                    recommendations = recommendations,
                    syncing = false,
                    message = "Aggregate usage synced. Raw app details remain on this device."
                )
            } catch (error: HttpException) {
                if (error.code() == 403) cloudAccess.revokeLocalConsent(ConsentPurpose.DEVICE_USAGE)
                val message = if (error.code() == 403) {
                    "Sync requires active wellbeing consent in the web platform."
                } else {
                    "Sync failed (${error.code()})."
                }
                _state.value = _state.value.copy(syncing = false, message = message)
            } catch (error: CancellationException) {
                _state.value = _state.value.copy(syncing = false, message = "Sync was stopped because consent is no longer active.")
                throw error
            } catch (_: IOException) {
                _state.value = _state.value.copy(syncing = false, message = "The wellbeing service could not be reached.")
            }
        }
    }

    fun usageAccessIntent(): Intent =
        Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS)

    fun accessibilityIntent(): Intent =
        Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)

    private fun hasUsageAccess(): Boolean {
        return GuardianPreferences.hasUsageAccess(context)
    }

    private suspend fun uploadWithRefresh(snapshot: UsageSnapshot) {
        cloudAccess.withConsent(ConsentPurpose.DEVICE_USAGE) {
            try {
                api.uploadUsage(snapshot.toPayload())
            } catch (error: HttpException) {
                if (error.code() != 401) throw error
                refreshAccessToken()
                if (!cloudAccess.hasLocalConsent(ConsentPurpose.DEVICE_USAGE)) throw java.util.concurrent.CancellationException("Consent was withdrawn during token refresh.")
                api.uploadUsage(snapshot.toPayload())
            }
        }
    }

    private suspend fun refreshAccessToken() {
        val refresh = tokenStore.getRefresh() ?: throw IOException("Missing refresh token")
        tokenStore.save(api.refresh(RefreshRequest(refresh)))
    }

    private suspend fun privacyWithRefresh(): ConsentStatusResponse {
        return try {
            api.consent()
        } catch (error: HttpException) {
            if (error.code() != 401) throw error
            refreshAccessToken()
            api.consent()
        }
    }

    private suspend fun scheduleSync(consentGranted: Boolean) {
        if (!GuardianPreferences.mayScheduleSync(
                deletionPending = GuardianPreferences.isDataDeletionPending(context),
                deviceUsageConsent = consentGranted && cloudAccess.hasLocalConsent(ConsentPurpose.DEVICE_USAGE),
                hasUsageAccess = hasUsageAccess(),
                hasSession = tokenStore.get() != null,
                guardianEnabled = GuardianPreferences.mode(context) != GuardianMode.OFF
            )) return
        val request = PeriodicWorkRequestBuilder<GuardianSyncWorker>(GuardianPreferences.PERIODIC_SYNC_INTERVAL_HOURS, TimeUnit.HOURS)
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(NetworkType.CONNECTED)
                    .build()
            )
            .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, WorkRequest.MIN_BACKOFF_MILLIS, TimeUnit.MILLISECONDS)
            .build()
        WorkManager.getInstance(context).enqueueUniquePeriodicWork(
            ConsentAwareCloudAccess.GUARDIAN_SYNC_WORK_NAME,
            GuardianPreferences.PERIODIC_SYNC_EXISTING_POLICY,
            request
        )
    }

}
