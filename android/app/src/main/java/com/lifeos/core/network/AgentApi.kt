package com.lifeos.core.network

import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.PATCH
import retrofit2.http.POST
import retrofit2.http.Path

interface AgentApi {
    @POST("api/v1/agents/personal-assistant/messages")
    suspend fun sendMessage(@Body body: AgentMessageRequestDto): AgentMessageResponseDto

    @GET("api/v1/agents/personal-assistant/threads/{threadId}/messages")
    suspend fun getThreadMessages(@Path("threadId") threadId: String): List<ChatMessageDto>

    @POST("api/v1/agents/personal-assistant/confirmations/{confirmationId}")
    suspend fun decideConfirmation(
        @Path("confirmationId") confirmationId: String,
        @Body body: ConfirmationDecisionRequestDto
    ): ConfirmationDecisionResponseDto

    @PATCH("api/v1/agents/personal-assistant/state")
    suspend fun updateAgentState(@Body body: AgentStateUpdateRequestDto): AgentStateDto
}
