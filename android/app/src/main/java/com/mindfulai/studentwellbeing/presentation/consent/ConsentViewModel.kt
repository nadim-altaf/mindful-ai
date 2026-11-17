package com.mindfulai.studentwellbeing.presentation.consent

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.mindfulai.studentwellbeing.core.common.AppLogger
import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.core.datastore.AppPreferences
import com.mindfulai.studentwellbeing.domain.usecase.CheckConsentUseCase
import com.mindfulai.studentwellbeing.domain.usecase.GiveConsentUseCase
import com.mindfulai.studentwellbeing.domain.usecase.WithdrawConsentUseCase
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class ConsentUiState(
    val isConsentActive: Boolean = false,
    val consentVersion: String? = null,
    val isLoading: Boolean = false,
    val errorMessage: String? = null,
    val isConsentRecorded: Boolean = false
)

@HiltViewModel
class ConsentViewModel @Inject constructor(
    private val checkConsentUseCase: CheckConsentUseCase,
    private val giveConsentUseCase: GiveConsentUseCase,
    private val withdrawConsentUseCase: WithdrawConsentUseCase,
    private val appPreferences: AppPreferences
) : ViewModel() {

    private val _uiState = MutableStateFlow(ConsentUiState())
    val uiState: StateFlow<ConsentUiState> = _uiState.asStateFlow()

    init {
        loadConsentStatus()
    }

    fun loadConsentStatus() {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }
            when (val result = checkConsentUseCase()) {
                is Resource.Success -> {
                    val consent = result.data
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            isConsentActive = consent.consentActive,
                            consentVersion = consent.consentVersion
                        )
                    }
                }
                is Resource.Error -> {
                    _uiState.update { it.copy(isLoading = false) }
                }
                is Resource.Loading -> {
                    _uiState.update { it.copy(isLoading = true) }
                }
            }
        }
    }

    fun giveConsent(onSuccess: () -> Unit) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }
            when (val result = giveConsentUseCase()) {
                is Resource.Success -> {
                    AppLogger.i("ConsentViewModel", "Informed consent given successfully.")
                    appPreferences.setConsentGiven(true)
                    _uiState.update { it.copy(isLoading = false, isConsentActive = true, isConsentRecorded = true) }
                    onSuccess()
                }
                is Resource.Error -> {
                    _uiState.update { it.copy(isLoading = false, errorMessage = result.message) }
                }
                is Resource.Loading -> {
                    _uiState.update { it.copy(isLoading = true) }
                }
            }
        }
    }

    fun skipConsent(onContinue: () -> Unit) {
        viewModelScope.launch {
            // Student explicitly declines or defers optional cloud consent
            appPreferences.setConsentGiven(false)
            AppLogger.i("ConsentViewModel", "Optional cloud consent skipped; local-only mode engaged.")
            onContinue()
        }
    }
}
