package com.lifeos.feature.settings

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.lifeos.core.network.AgentApi
import com.lifeos.core.network.AgentStateUpdateRequestDto
import com.lifeos.core.network.toUserMessage
import dagger.hilt.android.lifecycle.HiltViewModel
import javax.inject.Inject
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class SettingsUiState(
    val isAgentEnabled: Boolean = true,
    val isSaving: Boolean = false,
    val statusMessage: String? = null
)

@HiltViewModel
class SettingsViewModel @Inject constructor(private val agentApi: AgentApi) : ViewModel() {
    private val _uiState = MutableStateFlow(SettingsUiState())
    val uiState: StateFlow<SettingsUiState> = _uiState.asStateFlow()

    fun syncInitialState(isEnabled: Boolean) {
        _uiState.update { it.copy(isAgentEnabled = isEnabled) }
    }

    fun toggleAgent(enabled: Boolean, onUpdated: (Boolean) -> Unit = {}) {
        viewModelScope.launch {
            _uiState.update { it.copy(isSaving = true, statusMessage = null) }
            runCatching {
                agentApi.updateAgentState(AgentStateUpdateRequestDto(isEnabled = enabled))
            }.fold(
                onSuccess = { state ->
                    onUpdated(state.isEnabled)
                    _uiState.update {
                        it.copy(
                            isAgentEnabled = state.isEnabled,
                            isSaving = false,
                            statusMessage = if (state.isEnabled) {
                                "Personal Assistant enabled."
                            } else {
                                "Personal Assistant disabled."
                            }
                        )
                    }
                },
                onFailure = { error ->
                    _uiState.update {
                        it.copy(
                            isSaving = false,
                            statusMessage = error.toUserMessage("Failed to update agent state.")
                        )
                    }
                }
            )
        }
    }
}
