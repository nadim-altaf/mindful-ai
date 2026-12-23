package com.mindfulai.studentwellbeing.presentation.focus

import android.content.Context
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.domain.model.DeviceUsageSummary
import com.mindfulai.studentwellbeing.domain.repository.UsageRepository
import com.mindfulcampus.guardian.AppUsage
import com.mindfulcampus.guardian.GuardianMode
import com.mindfulcampus.guardian.GuardianPreferences
import com.mindfulcampus.guardian.UsageStatsRepository
import com.mindfulcampus.guardian.GuardianSyncScheduler
import dagger.hilt.android.lifecycle.HiltViewModel
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import java.time.Instant
import javax.inject.Inject

data class FocusUiState(
    val hasUsageAccess: Boolean = false,
    val hasAccessibilityAccess: Boolean = false,
    val activeMode: GuardianMode = GuardianMode.OFF,
    val isStrictMode: Boolean = false,
    val monitoredApps: List<AppUsage> = emptyList(),
    val totalMinutes: Long = 0L,
    val socialMinutes: Long = 0L,
    val isSyncing: Boolean = false,
    val syncMessage: String? = null,
    val errorMessage: String? = null,
    val deletionPending: Boolean = false
)

@HiltViewModel
class FocusViewModel @Inject constructor(
    @ApplicationContext private val context: Context,
    private val usageRepository: UsageRepository,
    private val syncScheduler: GuardianSyncScheduler
) : ViewModel() {

    private val usageStatsRepo = UsageStatsRepository(context)

    private val _uiState = MutableStateFlow(FocusUiState())
    val uiState: StateFlow<FocusUiState> = _uiState.asStateFlow()

    init {
        refresh()
    }

    fun refresh() {
        viewModelScope.launch(Dispatchers.IO) {
            val deletionPending = GuardianPreferences.isDataDeletionPending(context)
            val hasUsage = GuardianPreferences.hasUsageAccess(context) && !deletionPending
            val hasAccessibility = checkAccessibilityPermission()
            val mode = GuardianPreferences.mode(context)
            val strict = GuardianPreferences.strictMode(context)
            val usageSummary = if (GuardianPreferences.mayReadUsage(hasUsage, deletionPending)) usageStatsRepo.today() else null

            _uiState.update {
                it.copy(
                    hasUsageAccess = hasUsage,
                    hasAccessibilityAccess = hasAccessibility,
                    activeMode = mode,
                    isStrictMode = strict,
                    monitoredApps = usageSummary?.apps.orEmpty(),
                    totalMinutes = usageSummary?.totalMinutes ?: 0L,
                    socialMinutes = usageSummary?.socialMinutes ?: 0L,
                    deletionPending = deletionPending,
                    errorMessage = if (deletionPending) "Monitoring and sync are disabled while confirmed deletion cleanup is incomplete." else null
                )
            }
            syncScheduler.reconcile()
        }
    }

    fun setMode(mode: GuardianMode) {
        if (GuardianPreferences.isDataDeletionPending(context)) {
            _uiState.update { it.copy(deletionPending = true, activeMode = GuardianMode.OFF, errorMessage = "Monitoring is disabled while confirmed deletion cleanup is incomplete.") }
            return
        }
        if (mode != GuardianMode.OFF && !GuardianPreferences.hasUsageAccess(context)) {
            _uiState.update { it.copy(hasUsageAccess = false, errorMessage = "Grant Usage Access in Android Settings before enabling Guardian monitoring.") }
            return
        }
        GuardianPreferences.setMode(context, mode)
        _uiState.update { it.copy(activeMode = mode) }
        viewModelScope.launch(Dispatchers.IO) { syncScheduler.reconcile() }
    }

    fun setStrictMode(enabled: Boolean) {
        if (enabled && (GuardianPreferences.isDataDeletionPending(context) ||
                !GuardianPreferences.hasUsageAccess(context) || !checkAccessibilityPermission() || GuardianPreferences.mode(context) == GuardianMode.OFF)) {
            _uiState.update {
                it.copy(
                    errorMessage = if (it.deletionPending || GuardianPreferences.isDataDeletionPending(context)) {
                        "Strict mode is disabled while confirmed deletion cleanup is incomplete."
                    } else {
                        "Choose a Guardian mode and enable Usage Access and the Accessibility service before enabling Strict mode."
                    }
                )
            }
            return
        }
        GuardianPreferences.setStrictMode(context, enabled)
        _uiState.update { it.copy(isStrictMode = enabled) }
    }

    fun setAppLimit(packageName: String, minutes: Int) {
        GuardianPreferences.setLimit(context, packageName, minutes)
        val blocked = GuardianPreferences.blockedPackages(context).toMutableSet()
        blocked.add(packageName)
        GuardianPreferences.setBlockedPackages(context, blocked)
        refresh()
    }

    fun syncUsageSummary() {
        val state = _uiState.value
        if (GuardianPreferences.isDataDeletionPending(context)) {
            _uiState.update { it.copy(deletionPending = true, isSyncing = false, errorMessage = "Usage sync is blocked while confirmed deletion cleanup is incomplete.") }
            return
        }
        if (!GuardianPreferences.hasUsageAccess(context) || !state.hasUsageAccess) {
            _uiState.update { it.copy(errorMessage = "Usage access permission required to capture and sync usage.") }
            return
        }

        viewModelScope.launch {
            _uiState.update { it.copy(isSyncing = true, syncMessage = null, errorMessage = null) }
            val breakdown = state.monitoredApps.associate { it.packageName to it.minutes.toInt() }
            val summary = DeviceUsageSummary(
                capturedAt = Instant.now().toString(),
                totalMinutes = state.totalMinutes.toInt(),
                socialMinutes = state.socialMinutes.toInt(),
                appBreakdown = breakdown
            )

            when (val result = usageRepository.uploadUsage(summary)) {
                is Resource.Success -> {
                    _uiState.update {
                        it.copy(
                            isSyncing = false,
                            syncMessage = "Device usage aggregate synced with campus server."
                        )
                    }
                }
                is Resource.Error -> {
                    _uiState.update {
                        it.copy(
                            isSyncing = false,
                            errorMessage = result.message
                        )
                    }
                }
                is Resource.Loading -> {
                    _uiState.update { it.copy(isSyncing = true) }
                }
            }
        }
    }

    private fun checkAccessibilityPermission(): Boolean {
        return GuardianPreferences.hasAccessibilityServiceEnabled(context)
    }
}
