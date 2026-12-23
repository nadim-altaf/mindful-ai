package com.mindfulai.studentwellbeing.presentation.consent

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.mindfulai.studentwellbeing.core.common.AppLogger
import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.core.consent.ConsentAwareCloudAccess
import com.mindfulai.studentwellbeing.domain.model.ConsentChoices
import com.mindfulai.studentwellbeing.domain.model.ConsentPurpose
import com.mindfulai.studentwellbeing.domain.model.ConsentStatuses
import com.mindfulai.studentwellbeing.domain.model.PurposeConsentStatus
import com.mindfulai.studentwellbeing.domain.usecase.CheckConsentUseCase
import com.mindfulai.studentwellbeing.domain.usecase.GiveConsentUseCase
import com.mindfulcampus.guardian.GuardianSyncScheduler
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class ConsentUiState(
    val statuses: ConsentStatuses = ConsentPurpose.values().associateWith { PurposeConsentStatus() },
    val choices: ConsentChoices = ConsentPurpose.values().associateWith { false },
    val isLoading: Boolean = false,
    val errorMessage: String? = null
)

@HiltViewModel
class ConsentViewModel @Inject constructor(
    private val checkConsentUseCase: CheckConsentUseCase,
    private val giveConsentUseCase: GiveConsentUseCase,
    private val cloudAccess: ConsentAwareCloudAccess,
    private val syncScheduler: GuardianSyncScheduler
) : ViewModel() {

    private val _uiState = MutableStateFlow(ConsentUiState())
    val uiState: StateFlow<ConsentUiState> = _uiState.asStateFlow()

    init { loadConsentStatus() }

    fun loadConsentStatus() {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }
            when (val result = checkConsentUseCase()) {
                is Resource.Success -> _uiState.update {
                    it.copy(isLoading = false, statuses = result.data.purposes, choices = result.data.purposes.mapValues { entry -> entry.value.granted })
                }
                is Resource.Error -> _uiState.update {
                    it.copy(isLoading = false, errorMessage = "Consent status could not be loaded. Choices will remain disabled until the server can confirm them.")
                }
                is Resource.Loading -> _uiState.update { it.copy(isLoading = true) }
            }
        }
    }

    fun setChoice(purpose: ConsentPurpose, granted: Boolean) {
        _uiState.update { it.copy(choices = it.choices + (purpose to granted), errorMessage = null) }
    }

    fun acceptAll(onComplete: () -> Unit) = saveChoices(ConsentPurpose.values().associateWith { true }, onComplete)

    fun declineAll(onComplete: () -> Unit) = saveChoices(ConsentPurpose.values().associateWith { false }, onComplete)

    fun continueWithSelectedChoices(onComplete: () -> Unit) = saveChoices(_uiState.value.choices, onComplete)

    private fun saveChoices(choices: ConsentChoices, onComplete: () -> Unit) {
        if (_uiState.value.isLoading) return
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }
            when (val result = giveConsentUseCase(choices)) {
                is Resource.Success -> {
                    val confirmed = result.data
                    val safeChoices = ConsentPurpose.values().associateWith { purpose ->
                        choices[purpose] == true && confirmed[purpose]?.granted == true
                    }
                    cloudAccess.updateLocalChoices(safeChoices)
                    syncScheduler.reconcile()
                    val allConfirmed = ConsentPurpose.values().all { purpose ->
                        confirmed[purpose]?.granted == (choices[purpose] == true)
                    }
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            statuses = confirmed,
                            choices = if (allConfirmed) safeChoices else it.choices,
                            errorMessage = if (allConfirmed) null else "The server did not confirm every purpose choice. Unconfirmed cloud purposes remain off on this device; retry to continue."
                        )
                    }
                    if (allConfirmed) {
                        AppLogger.i("ConsentViewModel", "Purpose-specific consent choices were confirmed by the server.")
                        onComplete()
                    }
                }
                is Resource.Error -> {
                    val allDeclined = choices.values.none { it }
                    if (allDeclined) cloudAccess.revokeAllLocalConsent()
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = if (allDeclined)
                                "The server could not record your choices. Cloud use is disabled on this device; retry when online to confirm the server state."
                            else result.message
                        )
                    }
                }
                is Resource.Loading -> _uiState.update { it.copy(isLoading = true) }
            }
        }
    }

    fun continueLocally(onComplete: () -> Unit) {
        viewModelScope.launch {
            cloudAccess.revokeAllLocalConsent()
            _uiState.update { it.copy(choices = ConsentPurpose.values().associateWith { false }) }
            onComplete()
        }
    }
}
