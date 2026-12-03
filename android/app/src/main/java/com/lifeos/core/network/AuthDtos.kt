package com.lifeos.core.network

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class RegisterRequestDto(
    val email: String,
    val password: String,
    @SerialName("full_name") val fullName: String,
    val timezone: String = "UTC",
)

@Serializable
data class LoginRequestDto(
    val email: String,
    val password: String,
    @SerialName("device_info") val deviceInfo: String? = null,
)

@Serializable
data class RefreshRequestDto(
    @SerialName("refresh_token") val refreshToken: String,
)

@Serializable
data class LogoutRequestDto(
    @SerialName("refresh_token") val refreshToken: String,
)

@Serializable
data class TokenPairDto(
    @SerialName("access_token") val accessToken: String,
    @SerialName("refresh_token") val refreshToken: String,
    @SerialName("token_type") val tokenType: String = "bearer",
    @SerialName("expires_in_seconds") val expiresInSeconds: Int,
)

@Serializable
data class AgentStateDto(
    @SerialName("agent_key") val agentKey: String,
    @SerialName("is_enabled") val isEnabled: Boolean,
    @SerialName("updated_at") val updatedAt: String,
)

@Serializable
data class UserProfileDto(
    val id: String,
    val email: String,
    @SerialName("full_name") val fullName: String,
    val timezone: String,
    @SerialName("quiet_hours_start") val quietHoursStart: String? = null,
    @SerialName("quiet_hours_end") val quietHoursEnd: String? = null,
    @SerialName("quiet_hours_urgent_bypass") val quietHoursUrgentBypass: Boolean = true,
    @SerialName("is_active") val isActive: Boolean = true,
    @SerialName("created_at") val createdAt: String,
    @SerialName("agent_states") val agentStates: List<AgentStateDto> = emptyList(),
)

@Serializable
data class AuthResponseDto(
    val tokens: TokenPairDto,
    val user: UserProfileDto,
)
