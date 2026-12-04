package com.lifeos.core.network

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class IntegrationStatusItemDto(
    val provider: String,
    @SerialName("health_status") val healthStatus: String,
    @SerialName("granted_scopes") val grantedScopes: List<String> = emptyList(),
    @SerialName("selected_calendars") val selectedCalendars: List<String> = emptyList(),
    @SerialName("supported_operations") val supportedOperations: List<String> = emptyList(),
    @SerialName("last_sync_at") val lastSyncAt: String? = null,
    @SerialName("last_error") val lastError: String? = null,
    @SerialName("last_operation") val lastOperation: String? = null,
    @SerialName("last_http_method") val lastHttpMethod: String? = null,
    @SerialName("last_http_status") val lastHttpStatus: Int? = null,
    @SerialName("last_latency_ms") val lastLatencyMs: Int? = null
)

@Serializable
data class IntegrationStatusResponseDto(val integrations: List<IntegrationStatusItemDto>)

@Serializable
data class OAuthConnectResponseDto(
    val provider: String,
    @SerialName("authorization_url") val authorizationUrl: String,
    val state: String
)

@Serializable
data class WhatsAppLinkRequestDto(
    @SerialName("wa_phone_number") val waPhoneNumber: String,
    @SerialName("display_name") val displayName: String? = null
)

@Serializable
data class WhatsAppLinkResponseDto(
    val id: String,
    @SerialName("wa_phone_number") val waPhoneNumber: String,
    @SerialName("display_name") val displayName: String? = null,
    @SerialName("is_verified") val isVerified: Boolean
)
