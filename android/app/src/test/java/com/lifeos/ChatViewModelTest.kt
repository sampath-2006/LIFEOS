package com.lifeos

import com.lifeos.core.network.AgentApi
import com.lifeos.core.network.AgentMessageResponseDto
import com.lifeos.core.network.ConfirmationDecisionResponseDto
import com.lifeos.core.network.PendingConfirmationDto
import com.lifeos.feature.chat.ChatViewModel
import io.mockk.coEvery
import io.mockk.mockk
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Before
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class ChatViewModelTest {
    private val testDispatcher = StandardTestDispatcher()
    private lateinit var agentApi: AgentApi

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
        agentApi = mockk()
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
    }

    @Test
    fun confirmationCardAppearsAndResolvesOnApprove() = runTest {
        val confirmation = PendingConfirmationDto(
            id = "conf-1",
            actionType = "send_email",
            payloadSummary = buildJsonObject { put("title", "Weekly report") },
            status = "pending",
            expiresAt = "2026-12-04T20:00:00Z"
        )
        coEvery { agentApi.sendMessage(any()) } returns
            AgentMessageResponseDto(
                threadId = "pa-thread-1",
                reply = "Please confirm before sending email.",
                confirmation = confirmation
            )
        coEvery { agentApi.decideConfirmation("conf-1", any()) } returns
            ConfirmationDecisionResponseDto(
                confirmationId = "conf-1",
                status = "approved",
                reply = "Confirmed 'send_email'."
            )

        val viewModel = ChatViewModel(agentApi)
        viewModel.onInputChanged("Email weekly report")
        viewModel.sendMessage()
        advanceUntilIdle()

        assertEquals("pa-thread-1", viewModel.uiState.value.threadId)
        assertEquals("conf-1", viewModel.uiState.value.pendingConfirmation?.id)

        viewModel.decideConfirmation("approve")
        advanceUntilIdle()

        assertNull(viewModel.uiState.value.pendingConfirmation)
        assertEquals(3, viewModel.uiState.value.messages.size)
    }
}
