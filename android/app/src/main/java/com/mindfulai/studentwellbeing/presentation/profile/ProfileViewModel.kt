package com.mindfulai.studentwellbeing.presentation.profile

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.core.datastore.AppPreferences
import com.mindfulai.studentwellbeing.domain.model.PrivacyConsent
import com.mindfulai.studentwellbeing.domain.repository.AuthRepository
import com.mindfulai.studentwellbeing.domain.usecase.CheckConsentUseCase
import com.mindfulai.studentwellbeing.domain.usecase.LogoutUseCase
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.launchIn
import kotlinx.coroutines.flow.onEach
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class ProfileUiState(
    val email: String? = null,
    val role: String? = "student",
    val privacyStatus: PrivacyConsent? = null,
    val isConsentGrantedLocally: Boolean = false,
    val isLoading: Boolean = false,
    val message: String? = null
)

@HiltViewModel
class ProfileViewModel @Inject constructor(
    private val authRepository: AuthRepository,
    private val checkConsentUseCase: CheckConsentUseCase,
    private val logoutUseCase: LogoutUseCase,
    private val appPreferences: AppPreferences
) : ViewModel() {

    private val _uiState = MutableStateFlow(ProfileUiState())
    val uiState: StateFlow<ProfileUiState> = _uiState.asStateFlow()

    init {
        observeUser()
        observeConsent()
        loadPrivacy()
    }

    private fun observeUser() {
        authRepository.userEmail.onEach { email ->
            _uiState.update { it.copy(email = email) }
        }.launchIn(viewModelScope)

        authRepository.userRole.onEach { role ->
            _uiState.update { it.copy(role = role ?: "student") }
        }.launchIn(viewModelScope)
    }

    private fun observeConsent() {
        appPreferences.consentGivenFlow.onEach { given ->
            _uiState.update { it.copy(isConsentGrantedLocally = given) }
        }.launchIn(viewModelScope)
    }

    fun loadPrivacy() {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true) }
            val result = checkConsentUseCase()
            if (result is Resource.Success) {
                _uiState.update { it.copy(privacyStatus = result.data, isLoading = false) }
            } else {
                _uiState.update { it.copy(isLoading = false) }
            }
        }
    }

    fun toggleConsent(enabled: Boolean) {
        viewModelScope.launch {
            appPreferences.setConsentGiven(enabled)
            _uiState.update { it.copy(isConsentGrantedLocally = enabled) }
        }
    }

    fun logout(onLoggedOut: () -> Unit) {
        viewModelScope.launch {
            logoutUseCase()
            onLoggedOut()
        }
    }
}
