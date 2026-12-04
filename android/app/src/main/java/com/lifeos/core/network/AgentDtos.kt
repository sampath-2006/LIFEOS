package com.lifeos.core.network

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject

@Serializable
data class AgentMessageRequestDto(
    @SerialName("thread_id") val threadId: String? = null,
    val message: String
)

@Serializable
data class PendingConfirmationDto(
    val id: String,
    @SerialName("action_type") val actionType: String,
    @SerialName("payload_summary") val payloadSummary: JsonObject,
    val status: String,
    @SerialName("expires_at") val expiresAt: String
)

@Serializable
data class AgentMessageResponseDto(
    @SerialName("thread_id") val threadId: String,
    val reply: String,
    @SerialName("clarification_needed") val clarificationNeeded: Boolean = false,
    val confirmation: PendingConfirmationDto? = null,
    @SerialName("actions_executed") val actionsExecuted: List<String> = emptyList()
)

@Serializable
data class ChatMessageDto(
    val id: String,
    @SerialName("thread_id") val threadId: String,
    val role: String,
    val content: String,
    @SerialName("clarification_needed") val clarificationNeeded: Boolean = false,
    @SerialName("confirmation_id") val confirmationId: String? = null,
    @SerialName("created_at") val createdAt: String
)

@Serializable
data class ConfirmationDecisionRequestDto(val decision: String)

@Serializable
data class ConfirmationDecisionResponseDto(
    @SerialName("confirmation_id") val confirmationId: String,
    val status: String,
    val reply: String,
    @SerialName("actions_executed") val actionsExecuted: List<String> = emptyList()
)

@Serializable
data class AgentStateUpdateRequestDto(@SerialName("is_enabled") val isEnabled: Boolean)
