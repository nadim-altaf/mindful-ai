package com.mindfulai.studentwellbeing.presentation.focus

import android.app.AppOpsManager
import android.content.Context
import android.os.Process
import android.provider.Settings
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.domain.model.DeviceUsageSummary
import com.mindfulai.studentwellbeing.domain.repository.UsageRepository
import com.mindfulcampus.guardian.AppUsage
import com.mindfulcampus.guardian.GuardianAccessibilityService
import com.mindfulcampus.guardian.GuardianMode
import com.mindfulcampus.guardian.GuardianPreferences
import com.mindfulcampus.guardian.UsageStatsRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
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
    val errorMessage: String? = null
)

@HiltViewModel
class FocusViewModel @Inject constructor(
    @ApplicationContext private val context: Context,
    private val usageRepository: UsageRepository
) : ViewModel() {

    private val usageStatsRepo = UsageStatsRepository(context)

    private val _uiState = MutableStateFlow(FocusUiState())
    val uiState: StateFlow<FocusUiState> = _uiState.asStateFlow()

    init {
        refresh()
    }

    fun refresh() {
        val hasUsage = checkUsageStatsPermission()
        val hasAccessibility = checkAccessibilityPermission()
        val mode = GuardianPreferences.mode(context)
        val strict = GuardianPreferences.strictMode(context)

        if (hasUsage) {
            val usageSummary = usageStatsRepo.today()
            _uiState.update {
                it.copy(
                    hasUsageAccess = true,
                    hasAccessibilityAccess = hasAccessibility,
                    activeMode = mode,
                    isStrictMode = strict,
                    monitoredApps = usageSummary.apps,
                    totalMinutes = usageSummary.totalMinutes,
                    socialMinutes = usageSummary.socialMinutes
                )
            }
        } else {
            _uiState.update {
                it.copy(
                    hasUsageAccess = false,
                    hasAccessibilityAccess = hasAccessibility,
                    activeMode = mode,
                    isStrictMode = strict,
                    monitoredApps = emptyList(),
                    totalMinutes = 0L,
                    socialMinutes = 0L
                )
            }
        }
    }

    fun setMode(mode: GuardianMode) {
        GuardianPreferences.setMode(context, mode)
        _uiState.update { it.copy(activeMode = mode) }
    }

    fun setStrictMode(enabled: Boolean) {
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
        if (!state.hasUsageAccess) {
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

    private fun checkUsageStatsPermission(): Boolean {
        val appOps = context.getSystemService(Context.APP_OPS_SERVICE) as? AppOpsManager ?: return false
        val mode = appOps.checkOpNoThrow(
            AppOpsManager.OPSTR_GET_USAGE_STATS,
            Process.myUid(),
            context.packageName
        )
        return mode == AppOpsManager.MODE_ALLOWED
    }

    private fun checkAccessibilityPermission(): Boolean {
        val enabledServices = Settings.Secure.getString(
            context.contentResolver,
            Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES
        ) ?: return false
        return enabledServices.contains(context.packageName) &&
                enabledServices.contains(GuardianAccessibilityService::class.java.simpleName)
    }
}
