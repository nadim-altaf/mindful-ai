package com.mindfulai.studentwellbeing.presentation.dashboard

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.core.network.NetworkMonitor
import com.mindfulai.studentwellbeing.domain.repository.AuthRepository
import com.mindfulai.studentwellbeing.domain.usecase.CheckConsentUseCase
import com.mindfulai.studentwellbeing.domain.usecase.GetRecommendationsUseCase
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

@HiltViewModel
class DashboardViewModel @Inject constructor(
    private val authRepository: AuthRepository,
    private val getRecommendationsUseCase: GetRecommendationsUseCase,
    private val checkConsentUseCase: CheckConsentUseCase,
    private val logoutUseCase: LogoutUseCase,
    private val networkMonitor: NetworkMonitor
) : ViewModel() {

    private val _uiState = MutableStateFlow(DashboardUiState())
    val uiState: StateFlow<DashboardUiState> = _uiState.asStateFlow()

    init {
        observeNetwork()
        observeUserEmail()
        observeCachedRecommendations()
        loadData()
    }

    private fun observeNetwork() {
        networkMonitor.isOnline.onEach { online ->
            _uiState.update { it.copy(isOnline = online) }
        }.launchIn(viewModelScope)
    }

    private fun observeUserEmail() {
        authRepository.userEmail.onEach { email ->
            _uiState.update { it.copy(userEmail = email) }
        }.launchIn(viewModelScope)
    }

    private fun observeCachedRecommendations() {
        getRecommendationsUseCase.cachedFlow().onEach { cached ->
            _uiState.update { it.copy(recommendations = cached) }
        }.launchIn(viewModelScope)
    }

    fun loadData() {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }
            val consentResult = checkConsentUseCase()
            if (consentResult is Resource.Success) {
                _uiState.update { it.copy(privacyStatus = consentResult.data) }
            }

            val recResult = getRecommendationsUseCase.refresh()
            if (recResult is Resource.Success) {
                _uiState.update { it.copy(recommendations = recResult.data, isLoading = false) }
            } else if (recResult is Resource.Error) {
                _uiState.update { it.copy(isLoading = false, errorMessage = recResult.message) }
            } else {
                _uiState.update { it.copy(isLoading = false) }
            }
        }
    }

    fun logout(onLoggedOut: () -> Unit) {
        viewModelScope.launch {
            logoutUseCase()
            onLoggedOut()
        }
    }
}
