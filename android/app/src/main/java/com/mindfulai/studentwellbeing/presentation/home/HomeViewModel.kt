package com.mindfulai.studentwellbeing.presentation.home

import android.content.Context
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.core.network.NetworkMonitor
import com.mindfulai.studentwellbeing.domain.model.Recommendation
import com.mindfulai.studentwellbeing.domain.repository.AuthRepository
import com.mindfulai.studentwellbeing.domain.repository.UsageRepository
import com.mindfulai.studentwellbeing.domain.usecase.GetRecommendationsUseCase
import com.mindfulcampus.guardian.GuardianMode
import com.mindfulcampus.guardian.GuardianPreferences
import com.mindfulcampus.guardian.UsageStatsRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.launchIn
import kotlinx.coroutines.flow.onEach
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class HomeUiState(
    val studentEmail: String? = null,
    val studentName: String = "Student",
    val recommendations: List<Recommendation> = emptyList(),
    val totalScreenMinutes: Long = 0L,
    val socialMinutes: Long = 0L,
    val focusGoalMinutes: Int = 120,
    val completedFocusMinutes: Int = 45,
    val guardianMode: GuardianMode = GuardianMode.OFF,
    val isStrictMode: Boolean = false,
    val isOnline: Boolean = true,
    val isLoading: Boolean = false,
    val errorMessage: String? = null
)

@HiltViewModel
class HomeViewModel @Inject constructor(
    @ApplicationContext private val context: Context,
    private val authRepository: AuthRepository,
    private val getRecommendationsUseCase: GetRecommendationsUseCase,
    private val networkMonitor: NetworkMonitor
) : ViewModel() {

    private val usageStatsRepo = UsageStatsRepository(context)

    private val _uiState = MutableStateFlow(HomeUiState())
    val uiState: StateFlow<HomeUiState> = _uiState.asStateFlow()

    init {
        observeNetwork()
        observeUserData()
        observeRecommendations()
        refreshDashboard()
    }

    private fun observeNetwork() {
        networkMonitor.isOnline.onEach { online ->
            _uiState.update { it.copy(isOnline = online) }
        }.launchIn(viewModelScope)
    }

    private fun observeUserData() {
        authRepository.userEmail.onEach { email ->
            val inferredName = email?.substringBefore("@")
                ?.replace(".", " ")
                ?.replaceFirstChar { if (it.isLowerCase()) it.titlecase() else it.toString() }
                ?: "Student"
            _uiState.update { it.copy(studentEmail = email, studentName = inferredName) }
        }.launchIn(viewModelScope)
    }

    private fun observeRecommendations() {
        getRecommendationsUseCase.cachedFlow().onEach { list ->
            _uiState.update { it.copy(recommendations = list) }
        }.launchIn(viewModelScope)
    }

    fun refreshDashboard() {
        val todayUsage = try {
            usageStatsRepo.today()
        } catch (_: Exception) {
            null
        }

        val mode = GuardianPreferences.mode(context)
        val strict = GuardianPreferences.strictMode(context)

        _uiState.update {
            it.copy(
                totalScreenMinutes = todayUsage?.totalMinutes ?: 0L,
                socialMinutes = todayUsage?.socialMinutes ?: 0L,
                guardianMode = mode,
                isStrictMode = strict,
                isLoading = true,
                errorMessage = null
            )
        }

        viewModelScope.launch {
            val result = getRecommendationsUseCase.refresh()
            if (result is Resource.Success) {
                _uiState.update { it.copy(recommendations = result.data, isLoading = false) }
            } else if (result is Resource.Error) {
                _uiState.update { it.copy(isLoading = false, errorMessage = result.message) }
            } else {
                _uiState.update { it.copy(isLoading = false) }
            }
        }
    }
}
