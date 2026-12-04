package com.lifeos

import com.lifeos.core.network.AgentApi
import com.lifeos.core.network.AgentStateDto
import com.lifeos.core.network.IntegrationStatusItemDto
import com.lifeos.core.network.IntegrationStatusResponseDto
import com.lifeos.core.network.IntegrationsApi
import com.lifeos.core.network.OAuthConnectResponseDto
import com.lifeos.feature.integrations.IntegrationsViewModel
import io.mockk.coEvery
import io.mockk.mockk
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Before
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class IntegrationsViewModelTest {
    private val testDispatcher = StandardTestDispatcher()
    private lateinit var integrationsApi: IntegrationsApi
    private lateinit var agentApi: AgentApi

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
        integrationsApi = mockk()
        agentApi = mockk()
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
    }

    @Test
    fun refreshConnectGoogleAndToggleAgentUpdateState() = runTest {
        coEvery { integrationsApi.getStatus() } returns
            IntegrationStatusResponseDto(
                integrations = listOf(
                    IntegrationStatusItemDto(
                        provider = "google",
                        healthStatus = "disconnected"
                    )
                )
            )
        coEvery { integrationsApi.initiateConnect("google") } returns
            OAuthConnectResponseDto(
                provider = "google",
                authorizationUrl = "https://accounts.google.com/o/oauth2/v2/auth",
                state = "state-1"
            )
        coEvery { agentApi.updateAgentState(any()) } returns
            AgentStateDto(
                agentKey = "personal_assistant",
                isEnabled = false,
                updatedAt = "2026-12-04T00:00:00Z"
            )

        val viewModel = IntegrationsViewModel(integrationsApi, agentApi)
        viewModel.refresh()
        viewModel.connectGoogle()
        viewModel.toggleAgent(false)
        advanceUntilIdle()

        assertEquals(1, viewModel.uiState.value.integrations.size)
        assertEquals(
            "https://accounts.google.com/o/oauth2/v2/auth",
            viewModel.uiState.value.pendingOAuthUrl
        )
        assertFalse(viewModel.uiState.value.isAgentEnabled)
    }
}
