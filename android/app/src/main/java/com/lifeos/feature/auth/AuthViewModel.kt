package com.lifeos.feature.auth

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.lifeos.core.auth.AuthRepository
import com.lifeos.core.network.UserProfileDto
import com.lifeos.core.network.toUserMessage
import dagger.hilt.android.lifecycle.HiltViewModel
import javax.inject.Inject
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class AuthUiState(
    val isRegisterMode: Boolean = false,
    val email: String = "",
    val password: String = "",
    val fullName: String = "",
    val isLoading: Boolean = false,
    val errorMessage: String? = null,
    val currentUser: UserProfileDto? = null
)

@HiltViewModel
class AuthViewModel @Inject constructor(private val authRepository: AuthRepository) : ViewModel() {
    val isAuthenticated: StateFlow<Boolean> = authRepository.isAuthenticated

    private val _uiState = MutableStateFlow(AuthUiState())
    val uiState: StateFlow<AuthUiState> = _uiState.asStateFlow()

    fun onEmailChanged(value: String) {
        _uiState.update { it.copy(email = value, errorMessage = null) }
    }

    fun onPasswordChanged(value: String) {
        _uiState.update { it.copy(password = value, errorMessage = null) }
    }

    fun onFullNameChanged(value: String) {
        _uiState.update { it.copy(fullName = value, errorMessage = null) }
    }

    fun toggleMode() {
        _uiState.update {
            it.copy(isRegisterMode = !it.isRegisterMode, errorMessage = null)
        }
    }

    fun setRegisterMode(isRegister: Boolean) {
        _uiState.update {
            it.copy(isRegisterMode = isRegister, errorMessage = null)
        }
    }

    fun submit() {
        val state = _uiState.value
        if (state.email.isBlank() || state.password.isBlank()) {
            _uiState.update { it.copy(errorMessage = "Email and password are required.") }
            return
        }
        if (state.isRegisterMode && state.fullName.isBlank()) {
            _uiState.update { it.copy(errorMessage = "Full name is required to register.") }
            return
        }
        if (state.isRegisterMode && state.password.length < MIN_PASSWORD_LENGTH) {
            _uiState.update {
                it.copy(errorMessage = "Password must be at least $MIN_PASSWORD_LENGTH characters.")
            }
            return
        }

        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }
            val result = if (state.isRegisterMode) {
                authRepository.register(state.email, state.password, state.fullName)
            } else {
                authRepository.login(state.email, state.password)
            }
            result.fold(
                onSuccess = { profile ->
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            password = "",
                            currentUser = profile,
                            errorMessage = null
                        )
                    }
                },
                onFailure = { error ->
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = error.toUserMessage("Authentication failed.")
                        )
                    }
                }
            )
        }
    }

    fun loadProfileIfNeeded() {
        if (!isAuthenticated.value || _uiState.value.currentUser != null) return
        viewModelScope.launch {
            authRepository.fetchProfile().onSuccess { profile ->
                _uiState.update { it.copy(currentUser = profile) }
            }
        }
    }

    fun setPersonalAssistantEnabled(isEnabled: Boolean) {
        _uiState.update { state ->
            val user = state.currentUser ?: return@update state
            val updatedStates = if (
                user.agentStates.any { it.agentKey == "personal_assistant" }
            ) {
                user.agentStates.map {
                    if (it.agentKey == "personal_assistant") {
                        it.copy(isEnabled = isEnabled)
                    } else {
                        it
                    }
                }
            } else {
                user.agentStates
            }
            state.copy(currentUser = user.copy(agentStates = updatedStates))
        }
    }

    fun logout() {
        viewModelScope.launch {
            authRepository.logout()
            _uiState.update { AuthUiState() }
        }
    }

    private companion object {
        const val MIN_PASSWORD_LENGTH = 8
    }
}
