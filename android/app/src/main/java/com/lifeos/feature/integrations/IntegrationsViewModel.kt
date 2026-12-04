package com.lifeos.feature.integrations

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.lifeos.core.network.AgentApi
import com.lifeos.core.network.AgentStateUpdateRequestDto
import com.lifeos.core.network.IntegrationStatusItemDto
import com.lifeos.core.network.IntegrationsApi
import com.lifeos.core.network.WhatsAppLinkRequestDto
import dagger.hilt.android.lifecycle.HiltViewModel
import javax.inject.Inject
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class IntegrationsUiState(
    val isAgentEnabled: Boolean = true,
    val integrations: List<IntegrationStatusItemDto> = emptyList(),
    val whatsAppPhone: String = "",
    val pendingOAuthUrl: String? = null,
    val isLoading: Boolean = false,
    val statusMessage: String? = null
)

@HiltViewModel
class IntegrationsViewModel @Inject constructor(
    private val integrationsApi: IntegrationsApi,
    private val agentApi: AgentApi
) : ViewModel() {
    private val _uiState = MutableStateFlow(IntegrationsUiState())
    val uiState: StateFlow<IntegrationsUiState> = _uiState.asStateFlow()

    fun syncAgentState(isEnabled: Boolean) {
        _uiState.update { it.copy(isAgentEnabled = isEnabled) }
    }

    fun refresh() {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, statusMessage = null) }
            runCatching { integrationsApi.getStatus() }.fold(
                onSuccess = { resp ->
                    _uiState.update {
                        it.copy(integrations = resp.integrations, isLoading = false)
                    }
                },
                onFailure = { error ->
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            statusMessage = error.message ?: "Could not load integration status."
                        )
                    }
                }
            )
        }
    }

    fun toggleAgent(enabled: Boolean) {
        viewModelScope.launch {
            runCatching {
                agentApi.updateAgentState(AgentStateUpdateRequestDto(isEnabled = enabled))
            }.onSuccess { updated ->
                _uiState.update {
                    it.copy(
                        isAgentEnabled = updated.isEnabled,
                        statusMessage = if (updated.isEnabled) {
                            "Personal Assistant activated."
                        } else {
                            "Personal Assistant paused."
                        }
                    )
                }
            }.onFailure { error ->
                _uiState.update { it.copy(statusMessage = error.message) }
            }
        }
    }

    fun connectGoogle() {
        viewModelScope.launch {
            runCatching { integrationsApi.initiateConnect("google") }.fold(
                onSuccess = { resp ->
                    _uiState.update { it.copy(pendingOAuthUrl = resp.authorizationUrl) }
                },
                onFailure = { error ->
                    _uiState.update {
                        it.copy(statusMessage = error.message ?: "Google OAuth unavailable.")
                    }
                }
            )
        }
    }

    fun clearPendingOAuthUrl() {
        _uiState.update { it.copy(pendingOAuthUrl = null) }
    }

    fun disconnectProvider(provider: String) {
        viewModelScope.launch {
            runCatching { integrationsApi.disconnect(provider) }.onSuccess {
                _uiState.update { it.copy(statusMessage = "Disconnected $provider.") }
                refresh()
            }
        }
    }

    fun onWhatsAppPhoneChanged(value: String) {
        _uiState.update { it.copy(whatsAppPhone = value, statusMessage = null) }
    }

    fun linkWhatsApp() {
        val phone = _uiState.value.whatsAppPhone.trim()
        if (phone.isEmpty()) return
        viewModelScope.launch {
            runCatching {
                integrationsApi.linkWhatsApp(WhatsAppLinkRequestDto(waPhoneNumber = phone))
            }.fold(
                onSuccess = { linked ->
                    _uiState.update {
                        it.copy(
                            whatsAppPhone = "",
                            statusMessage = "Linked WhatsApp ${linked.waPhoneNumber}."
                        )
                    }
                    refresh()
                },
                onFailure = { error ->
                    _uiState.update {
                        it.copy(statusMessage = error.message ?: "Could not link WhatsApp.")
                    }
                }
            )
        }
    }
}
