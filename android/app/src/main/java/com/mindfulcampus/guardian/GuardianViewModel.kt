package com.mindfulcampus.guardian

import android.app.Application
import android.app.AppOpsManager
import android.content.Context
import android.content.Intent
import android.os.Process
import android.provider.Settings
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch

data class GuardianUiState(
    val usage: UsageSnapshot? = null,
    val mode: GuardianMode = GuardianMode.OFF,
    val strictMode: Boolean = false,
    val selectedPackages: Set<String> = emptySet(),
    val message: String? = null
)

class GuardianViewModel(application: Application) : AndroidViewModel(application) {
    private val context = application.applicationContext
    private val repository = UsageStatsRepository(context)
    private val _state = MutableStateFlow(
        GuardianUiState(
            mode = GuardianPreferences.mode(context),
            strictMode = GuardianPreferences.strictMode(context),
            selectedPackages = GuardianPreferences.blockedPackages(context)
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
}
