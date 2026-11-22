package com.mindfulai.studentwellbeing.presentation.companion

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.mindfulai.studentwellbeing.core.consent.ConsentAwareCloudAccess
import com.mindfulai.studentwellbeing.core.consent.ConsentRequiredException
import com.mindfulai.studentwellbeing.core.network.ErrorHandler
import com.mindfulai.studentwellbeing.domain.model.ConsentPurpose
import com.mindfulai.studentwellbeing.data.remote.MindfulAiApi
import com.mindfulai.studentwellbeing.data.remote.dto.AssistantRequestDto
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.CancellationException
import javax.inject.Inject

data class ChatMessage(
    val id: String = java.util.UUID.randomUUID().toString(),
    val text: String,
    val isUser: Boolean,
    val isSafetyEscalation: Boolean = false,
    val suggestedActions: List<String> = emptyList(),
    val timestamp: Long = System.currentTimeMillis()
)

data class CompanionUiState(
    val messages: List<ChatMessage> = listOf(
        ChatMessage(
            text = "Hello! I am your MINDFUL AI Wellbeing Companion. How are you feeling today? You can share what's on your mind, ask for study grounding techniques, or talk through academic stress.",
            isUser = false
        )
    ),
    val currentInput: String = "",
    val isLoading: Boolean = false,
    val errorMessage: String? = null
)

@HiltViewModel
class CompanionViewModel @Inject constructor(
    private val api: MindfulAiApi,
    private val cloudAccess: ConsentAwareCloudAccess
) : ViewModel() {

    private val _uiState = MutableStateFlow(CompanionUiState())
    val uiState: StateFlow<CompanionUiState> = _uiState.asStateFlow()

    fun onInputChanged(text: String) {
        _uiState.update { it.copy(currentInput = text, errorMessage = null) }
    }

    fun sendMessage(customText: String? = null) {
        val textToSend = (customText ?: _uiState.value.currentInput).trim()
        if (textToSend.isBlank() || _uiState.value.isLoading) return

        val userMessage = ChatMessage(text = textToSend, isUser = true)
        _uiState.update {
            it.copy(
                messages = it.messages + userMessage,
                currentInput = "",
                isLoading = true,
                errorMessage = null
            )
        }

        viewModelScope.launch {
            try {
                val responseDto = cloudAccess.withConsent(ConsentPurpose.CLOUD_COMPANION) {
                    api.sendAssistantMessage(AssistantRequestDto(message = textToSend))
                }
                val botMessage = ChatMessage(
                    text = responseDto.response,
                    isUser = false,
                    isSafetyEscalation = responseDto.safetyEscalation,
                    suggestedActions = responseDto.suggestedActions
                )
                _uiState.update {
                    it.copy(
                        messages = it.messages + botMessage,
                        isLoading = false
                    )
                }
            } catch (_: ConsentRequiredException) {
                _uiState.update {
                    it.copy(
                        isLoading = false,
                        errorMessage = "Cloud AI Companion requires informed consent. Your message was not sent. Give consent in Profile to use this feature."
                    )
                }
            } catch (error: CancellationException) {
                _uiState.update {
                    it.copy(isLoading = false, errorMessage = "The cloud request was stopped because consent is no longer active.")
                }
                throw error
            } catch (e: Exception) {
                val errorMsg = ErrorHandler.parseError(e)
                _uiState.update {
                    it.copy(
                        isLoading = false,
                        errorMessage = errorMsg,
                        messages = it.messages + ChatMessage(
                            text = "I am having trouble connecting to the wellness service right now. Please ensure you are logged in and your device is online.",
                            isUser = false
                        )
                    )
                }
            }
        }
    }
}
