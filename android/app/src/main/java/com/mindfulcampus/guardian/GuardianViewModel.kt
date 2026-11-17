package com.mindfulcampus.guardian

import android.app.Application
import android.app.AppOpsManager
import android.content.Context
import android.content.Intent
import android.os.Process
import android.provider.Settings
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import androidx.work.Constraints
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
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
    private val _state = MutableStateFlow(
        GuardianUiState(
            mode = GuardianPreferences.mode(context),
            strictMode = GuardianPreferences.strictMode(context),
            selectedPackages = GuardianPreferences.blockedPackages(context),
            isLoggedIn = tokenStore.get() != null
        )
    )
    val state: StateFlow<GuardianUiState> = _state

    fun refresh() {
        viewModelScope.launch(Dispatchers.IO) {
            if (!hasUsageAccess()) {
                _state.value = _state.value.copy(message = "Usage access is required before reading app time.")
                return@launch
            }
            _state.value = _state.value.copy(usage = repository.today(), message = null)
        }
    }

    fun setMode(mode: GuardianMode) {
        GuardianPreferences.setMode(context, mode)
        _state.value = _state.value.copy(mode = mode)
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
                tokenStore.save(response)
                val privacy = api.privacy()
                scheduleSync()
                _state.value = _state.value.copy(
                    isLoggedIn = true,
                    consentActive = privacy.consent_active,
                    message = if (privacy.consent_active) {
                        "Connected. Aggregate sync is enabled by your active consent."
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
            refresh?.let { runCatching { api.logout(RefreshRequest(it)) } }
        }
        tokenStore.clear()
        WorkManager.getInstance(context).cancelUniqueWork(SYNC_WORK_NAME)
        _state.value = _state.value.copy(
            isLoggedIn = false,
            consentActive = null,
            recommendations = emptyList(),
            message = "Disconnected. Device usage remains on this device."
        )
    }

    fun syncNow() {
        viewModelScope.launch(Dispatchers.IO) {
            if (tokenStore.get() == null) {
                _state.value = _state.value.copy(message = "Connect a student account before syncing.")
                return@launch
            }
            _state.value = _state.value.copy(syncing = true, message = null)
            try {
                val privacy = privacyWithRefresh()
                if (!privacy.consent_active) {
                    _state.value = _state.value.copy(
                        consentActive = false,
                        syncing = false,
                        message = "Sync is paused until active consent is given in the web platform."
                    )
                    return@launch
                }
                val snapshot = _state.value.usage ?: repository.today()
                uploadWithRefresh(snapshot)
                val recommendations = api.recommendations().recommendations
                _state.value = _state.value.copy(
                    usage = snapshot,
                    consentActive = true,
                    recommendations = recommendations,
                    syncing = false,
                    message = "Aggregate usage synced. Raw app details remain on this device."
                )
            } catch (error: HttpException) {
                val message = if (error.code() == 403) {
                    "Sync requires active wellbeing consent in the web platform."
                } else {
                    "Sync failed (${error.code()})."
                }
                _state.value = _state.value.copy(syncing = false, message = message)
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
        val manager = context.getSystemService(Context.APP_OPS_SERVICE) as AppOpsManager
        val mode = manager.checkOpNoThrow(
            AppOpsManager.OPSTR_GET_USAGE_STATS,
            Process.myUid(),
            context.packageName
        )
        return mode == AppOpsManager.MODE_ALLOWED
    }

    private suspend fun uploadWithRefresh(snapshot: UsageSnapshot) {
        try {
            api.uploadUsage(snapshot.toPayload())
        } catch (error: HttpException) {
            if (error.code() != 401) throw error
            refreshAccessToken()
            api.uploadUsage(snapshot.toPayload())
        }
    }

    private suspend fun refreshAccessToken() {
        val refresh = tokenStore.getRefresh() ?: throw IOException("Missing refresh token")
        tokenStore.save(api.refresh(RefreshRequest(refresh)))
    }

    private suspend fun privacyWithRefresh(): PrivacyResponse {
        return try {
            api.privacy()
        } catch (error: HttpException) {
            if (error.code() != 401) throw error
            refreshAccessToken()
            api.privacy()
        }
    }

    private fun scheduleSync() {
        val request = PeriodicWorkRequestBuilder<GuardianSyncWorker>(6, TimeUnit.HOURS)
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(NetworkType.CONNECTED)
                    .build()
            )
            .build()
        WorkManager.getInstance(context).enqueueUniquePeriodicWork(
            SYNC_WORK_NAME,
            ExistingPeriodicWorkPolicy.UPDATE,
            request
        )
    }

    companion object {
        private const val SYNC_WORK_NAME = "guardian-usage-sync"
    }
}
