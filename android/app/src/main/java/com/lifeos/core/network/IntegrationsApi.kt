package com.lifeos.core.network

import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.DELETE
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.Path

interface IntegrationsApi {
    @GET("api/v1/integrations/status")
    suspend fun getStatus(): IntegrationStatusResponseDto

    @POST("api/v1/integrations/{provider}/connect")
    suspend fun initiateConnect(@Path("provider") provider: String): OAuthConnectResponseDto

    @DELETE("api/v1/integrations/{provider}/connect")
    suspend fun disconnect(@Path("provider") provider: String): Response<Unit>

    @POST("api/v1/integrations/whatsapp/link")
    suspend fun linkWhatsApp(@Body body: WhatsAppLinkRequestDto): WhatsAppLinkResponseDto
}
