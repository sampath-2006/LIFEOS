package com.lifeos.feature.chat

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.lifeos.core.network.AgentApi
import com.lifeos.core.network.AgentMessageRequestDto
import com.lifeos.core.network.ConfirmationDecisionRequestDto
import com.lifeos.core.network.PendingConfirmationDto
import com.lifeos.core.network.toUserMessage
import dagger.hilt.android.lifecycle.HiltViewModel
import java.util.UUID
import javax.inject.Inject
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class UiChatMessage(
    val id: String,
    val role: String,
    val text: String,
    val clarificationNeeded: Boolean = false
)

data class ChatUiState(
    val threadId: String? = null,
    val inputText: String = "",
    val messages: List<UiChatMessage> = emptyList(),
    val pendingConfirmation: PendingConfirmationDto? = null,
    val isSending: Boolean = false,
    val isListening: Boolean = false,
    val ttsEnabled: Boolean = true,
    val lastSpokenMessageId: String? = null,
    val errorMessage: String? = null
)

@HiltViewModel
class ChatViewModel @Inject constructor(private val agentApi: AgentApi) : ViewModel() {
    private val _uiState = MutableStateFlow(ChatUiState())
    val uiState: StateFlow<ChatUiState> = _uiState.asStateFlow()

    fun onInputChanged(text: String) {
        _uiState.update { it.copy(inputText = text, errorMessage = null) }
    }

    fun onListeningChanged(listening: Boolean) {
        _uiState.update { it.copy(isListening = listening) }
    }

    fun onVoiceError(message: String) {
        _uiState.update { it.copy(errorMessage = message) }
    }

    fun toggleTts() {
        _uiState.update { it.copy(ttsEnabled = !it.ttsEnabled) }
    }

    fun sendVoiceTranscript(transcript: String) {
        _uiState.update { it.copy(inputText = transcript) }
        sendMessage()
    }

    fun sendMessage() {
        val text = _uiState.value.inputText.trim()
        if (text.isEmpty() || _uiState.value.isSending) return

        val optimisticMsg = UiChatMessage(
            id = UUID.randomUUID().toString(),
            role = "user",
            text = text
        )
        _uiState.update {
            it.copy(
                inputText = "",
                isSending = true,
                errorMessage = null,
                messages = it.messages + optimisticMsg
            )
        }

        viewModelScope.launch {
            runCatching {
                agentApi.sendMessage(
                    AgentMessageRequestDto(
                        threadId = _uiState.value.threadId,
                        message = text
                    )
                )
            }.fold(
                onSuccess = { response ->
                    val replyMsg = UiChatMessage(
                        id = UUID.randomUUID().toString(),
                        role = "assistant",
                        text = response.reply,
                        clarificationNeeded = response.clarificationNeeded
                    )
                    _uiState.update {
                        it.copy(
                            threadId = response.threadId,
                            isSending = false,
                            pendingConfirmation = response.confirmation,
                            messages = it.messages + replyMsg
                        )
                    }
                },
                onFailure = { error ->
                    _uiState.update {
                        it.copy(
                            isSending = false,
                            errorMessage = error.toUserMessage(
                                "Failed to reach Personal Assistant."
                            )
                        )
                    }
                }
            )
        }
    }

    fun decideConfirmation(decision: String) {
        val pending = _uiState.value.pendingConfirmation ?: return
        viewModelScope.launch {
            _uiState.update { it.copy(isSending = true, errorMessage = null) }
            runCatching {
                agentApi.decideConfirmation(
                    confirmationId = pending.id,
                    body = ConfirmationDecisionRequestDto(decision = decision)
                )
            }.fold(
                onSuccess = { result ->
                    val msg = UiChatMessage(
                        id = UUID.randomUUID().toString(),
                        role = "assistant",
                        text = result.reply
                    )
                    _uiState.update {
                        it.copy(
                            isSending = false,
                            pendingConfirmation = null,
                            messages = it.messages + msg
                        )
                    }
                },
                onFailure = { error ->
                    _uiState.update {
                        it.copy(
                            isSending = false,
                            errorMessage = error.toUserMessage("Confirmation request failed.")
                        )
                    }
                }
            )
        }
    }

    fun markMessageSpoken(messageId: String) {
        _uiState.update { it.copy(lastSpokenMessageId = messageId) }
    }
}
