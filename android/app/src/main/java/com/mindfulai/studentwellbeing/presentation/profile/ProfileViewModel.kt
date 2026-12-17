package com.mindfulai.studentwellbeing.presentation.profile

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.core.datastore.AppPreferences
import com.mindfulai.studentwellbeing.core.consent.ConsentAwareCloudAccess
import com.mindfulai.studentwellbeing.domain.model.PrivacyConsent
import com.mindfulai.studentwellbeing.domain.model.ConsentChoices
import com.mindfulai.studentwellbeing.domain.model.ConsentPurpose
import com.mindfulai.studentwellbeing.domain.repository.AuthRepository
import com.mindfulai.studentwellbeing.domain.usecase.CheckConsentUseCase
import com.mindfulai.studentwellbeing.domain.usecase.LogoutUseCase
import com.mindfulai.studentwellbeing.domain.usecase.WithdrawConsentUseCase
import com.mindfulai.studentwellbeing.domain.usecase.UpdateConsentPurposeUseCase
import com.mindfulai.studentwellbeing.domain.usecase.DeleteMyDataUseCase
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.launchIn
import kotlinx.coroutines.flow.onEach
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch
import javax.inject.Inject

data class ProfileUiState(
    val email: String? = null,
    val role: String? = "student",
    val privacyStatus: PrivacyConsent? = null,
    val isConsentGrantedLocally: Boolean = false,
    val localChoices: ConsentChoices = ConsentPurpose.values().associateWith { false },
    val isLoading: Boolean = false,
    val message: String? = null,
    val isWithdrawalPending: Boolean = false,
    val withdrawalError: String? = null,
    val pendingPurpose: ConsentPurpose? = null,
    val pendingDesiredState: Boolean? = null,
    val isDeletingData: Boolean = false,
    val deletionError: String? = null,
    val localDeletionCleanupIncomplete: Boolean = false,
    val isRetryingLocalCleanup: Boolean = false
)

@HiltViewModel
class ProfileViewModel @Inject constructor(
    private val authRepository: AuthRepository,
    private val checkConsentUseCase: CheckConsentUseCase,
    private val updateConsentPurposeUseCase: UpdateConsentPurposeUseCase,
    private val logoutUseCase: LogoutUseCase,
    private val withdrawConsentUseCase: WithdrawConsentUseCase,
    private val appPreferences: AppPreferences,
    private val cloudAccess: ConsentAwareCloudAccess,
    private val deleteMyDataUseCase: DeleteMyDataUseCase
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
        appPreferences.consentChoicesFlow.onEach { choices ->
            _uiState.update { it.copy(localChoices = choices, isConsentGrantedLocally = choices.values.any { it }) }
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
        updatePurposeConsent(ConsentPurpose.WELLBEING_ASSESSMENTS, enabled)
    }

    fun updatePurposeConsent(purpose: ConsentPurpose, granted: Boolean) {
        updatePurposeConsentInternal(purpose, granted)
    }

    fun retryPurposeUpdate(purpose: ConsentPurpose) {
        val desired = _uiState.value.pendingDesiredState ?: return
        updatePurposeConsentInternal(purpose, desired)
    }

    private fun updatePurposeConsentInternal(purpose: ConsentPurpose, granted: Boolean) {
        if (_uiState.value.isWithdrawalPending) return
        viewModelScope.launch {
            _uiState.update { state -> state.copy(
                isConsentGrantedLocally = if (granted) state.isConsentGrantedLocally else state.localChoices.filterKeys { it != purpose }.values.any { it },
                localChoices = if (granted) state.localChoices else state.localChoices + (purpose to false),
                isWithdrawalPending = true,
                withdrawalError = null,
                message = null,
                pendingPurpose = purpose,
                pendingDesiredState = granted
            ) }
            try {
                if (!granted) cloudAccess.closePurposes(setOf(purpose))
                val result = if (!granted) {
                    withdrawConsentUseCase(purpose)
                } else {
                    updateConsentPurposeUseCase(purpose, true)
                }
                when (result) {
                    is Resource.Success -> {
                        val confirmed = result.data[purpose]?.granted == granted
                        if (confirmed) {
                            val localChoices = _uiState.value.localChoices + (purpose to granted)
                            cloudAccess.updateLocalChoices(localChoices)
                            _uiState.update {
                                it.copy(
                                    isWithdrawalPending = false,
                                    privacyStatus = it.privacyStatus?.copy(
                                        consentActive = result.data.values.any { status -> status.granted },
                                        purposes = result.data
                                    ),
                                    localChoices = localChoices,
                                    isConsentGrantedLocally = localChoices.values.any { it },
                                    message = if (granted) "${purpose.title} consent was recorded by the server." else "${purpose.title} consent withdrawal was confirmed by the server.",
                                    pendingPurpose = null,
                                    pendingDesiredState = null
                                )
                            }
                        } else {
                            _uiState.update {
                                it.copy(
                                    isWithdrawalPending = false,
                                    withdrawalError = "The server did not confirm the ${purpose.title} choice. This purpose remains disabled on this device. Retry when online."
                                )
                            }
                        }
                    }
                    is Resource.Error -> _uiState.update {
                        it.copy(
                            isWithdrawalPending = false,
                            withdrawalError = "Server could not confirm the ${purpose.title} choice. This purpose remains disabled on this device. Retry when online."
                        )
                    }
                    is Resource.Loading -> _uiState.update {
                        it.copy(
                            isWithdrawalPending = false,
                            withdrawalError = "Server has not confirmed the ${purpose.title} choice. This purpose remains disabled on this device. Retry when ready."
                        )
                    }
                }
            } catch (error: CancellationException) {
                _uiState.update {
                    it.copy(
                        isWithdrawalPending = false,
                        withdrawalError = "The ${purpose.title} update was interrupted. This purpose remains disabled on this device. Retry when ready."
                    )
                }
                throw error
            } catch (error: Exception) {
                _uiState.update {
                    it.copy(
                        isWithdrawalPending = false,
                        withdrawalError = "Server could not confirm the ${purpose.title} choice. This purpose remains disabled on this device. Retry when online."
                    )
                }
            }
        }
    }

    fun logout(onLoggedOut: () -> Unit) {
        viewModelScope.launch {
            logoutUseCase()
            onLoggedOut()
        }
    }

    fun deleteMyData(onDeleted: () -> Unit) {
        if (_uiState.value.isDeletingData) return
        viewModelScope.launch {
            _uiState.update { it.copy(isDeletingData = true, deletionError = null) }
            when (val result = deleteMyDataUseCase()) {
                is Resource.Success -> {
                    if (result.data.localCleanupComplete) {
                        _uiState.update { it.copy(isDeletingData = false, deletionError = null, localDeletionCleanupIncomplete = false) }
                        onDeleted()
                    } else {
                        _uiState.update {
                            it.copy(
                                isDeletingData = false,
                                localDeletionCleanupIncomplete = true,
                                deletionError = "The server confirmed deletion, but some data or session cleanup on this device did not complete. The server will reject further uploads because consent was removed. Guardian work may remain scheduled if device cleanup failed. Retry cleanup, or sign out and clear MINDFUL AI app storage in Android Settings."
                            )
                        }
                    }
                }
                is Resource.Error -> _uiState.update {
                    it.copy(
                        isDeletingData = false,
                        deletionError = "The server did not confirm deletion. Your local data and session were kept. ${result.message} Retry when ready."
                    )
                }
                is Resource.Loading -> _uiState.update {
                    it.copy(
                        isDeletingData = false,
                        deletionError = "Deletion has not been confirmed. Your local data and session were kept. Retry when ready."
                    )
                }
            }
        }
    }

    fun retryLocalDeletionCleanup(onDeleted: () -> Unit) {
        if (_uiState.value.isRetryingLocalCleanup) return
        viewModelScope.launch {
            _uiState.update { it.copy(isRetryingLocalCleanup = true, deletionError = null) }
            when (val result = deleteMyDataUseCase.retryLocalCleanup()) {
                is Resource.Success -> {
                    if (result.data.localCleanupComplete) {
                        _uiState.update { it.copy(isRetryingLocalCleanup = false, localDeletionCleanupIncomplete = false, deletionError = null) }
                        onDeleted()
                    } else {
                        _uiState.update { it.copy(
                            isRetryingLocalCleanup = false,
                            localDeletionCleanupIncomplete = true,
                            deletionError = "Server deletion is complete, but device cleanup is still incomplete. The server will reject uploads; Guardian work may remain scheduled. Retry again or sign out and clear app storage in Android Settings."
                        ) }
                    }
                }
                is Resource.Error -> _uiState.update { it.copy(
                    isRetryingLocalCleanup = false,
                    localDeletionCleanupIncomplete = true,
                    deletionError = result.message
                ) }
                is Resource.Loading -> _uiState.update { it.copy(
                    isRetryingLocalCleanup = false,
                    localDeletionCleanupIncomplete = true,
                    deletionError = "Local cleanup remains incomplete. Retry when ready."
                ) }
            }
        }
    }
}
