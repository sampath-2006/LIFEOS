package com.lifeos

import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.unit.Density
import com.lifeos.core.auth.AuthRepository
import com.lifeos.core.network.AgentApi
import com.lifeos.core.network.AgentMessageResponseDto
import com.lifeos.core.network.CalendarApi
import com.lifeos.core.network.CalendarEventDto
import com.lifeos.core.network.CalendarInfoDto
import com.lifeos.core.network.IntegrationStatusItemDto
import com.lifeos.core.network.IntegrationStatusResponseDto
import com.lifeos.core.network.IntegrationsApi
import com.lifeos.core.network.PendingConfirmationDto
import com.lifeos.core.network.TaskDto
import com.lifeos.core.network.TasksApi
import com.lifeos.core.network.UserProfileDto
import com.lifeos.feature.auth.AuthScreen
import com.lifeos.feature.auth.AuthViewModel
import com.lifeos.feature.auth.WelcomeScreen
import com.lifeos.feature.calendar.CalendarScreen
import com.lifeos.feature.calendar.CalendarViewModel
import com.lifeos.feature.chat.ChatScreen
import com.lifeos.feature.chat.ChatViewModel
import com.lifeos.feature.integrations.IntegrationsScreen
import com.lifeos.feature.integrations.IntegrationsViewModel
import com.lifeos.feature.settings.SettingsScreen
import com.lifeos.feature.settings.SettingsViewModel
import com.lifeos.feature.tasks.TasksScreen
import com.lifeos.feature.tasks.TasksViewModel
import com.lifeos.ui.theme.LifeOsTheme
import io.mockk.coEvery
import io.mockk.every
import io.mockk.mockk
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class LifeOsComposeUiTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    @Config(qualifiers = "w320dp-h568dp-mdpi")
    fun welcomeScreenRendersOnSmallPhone() {
        composeRule.setContent {
            LifeOsTheme {
                WelcomeScreen(onGetStarted = {}, onLogin = {})
            }
        }
        composeRule.onNodeWithText("LIFEOS").assertIsDisplayed()
        composeRule.onNodeWithText("Your Life, Organized.").assertIsDisplayed()
        composeRule.onNodeWithText("Get Started").performScrollTo().assertIsDisplayed()
        composeRule.onNodeWithText("Log In").performScrollTo().assertIsDisplayed()
    }

    @Test
    @Config(qualifiers = "w320dp-h568dp-mdpi")
    fun authScreenTogglesModeOnSmallPhone() {
        val repo = mockk<AuthRepository>(relaxed = true)
        every { repo.isAuthenticated } returns MutableStateFlow(false)
        val viewModel = AuthViewModel(repo)

        composeRule.setContent {
            LifeOsTheme {
                AuthScreen(viewModel = viewModel, onBackToWelcome = {})
            }
        }
        composeRule.onNodeWithText("Welcome Back").assertIsDisplayed()
        composeRule.onNodeWithText("Don't have an account? Sign Up")
            .performScrollTo()
            .performClick()
        composeRule.onNodeWithText("Create Account").assertIsDisplayed()
        composeRule.onNodeWithText("Sign Up").performScrollTo().assertIsDisplayed()
    }

    @Test
    @Config(qualifiers = "w800dp-h360dp-land-xhdpi")
    fun settingsWorksInLandscapeAndLargeFontScale() {
        val agentApi = mockk<AgentApi>(relaxed = true)
        val settingsVm = SettingsViewModel(agentApi)
        val profile = UserProfileDto(
            id = "u-1",
            email = "sampath@example.com",
            fullName = "Sampath Kumar",
            timezone = "Asia/Kolkata",
            createdAt = "2026-12-04T00:00:00Z"
        )

        composeRule.setContent {
            CompositionLocalProvider(
                LocalDensity provides Density(density = 2.0f, fontScale = 1.5f)
            ) {
                LifeOsTheme {
                    SettingsScreen(
                        user = profile,
                        viewModel = settingsVm,
                        onLogout = {}
                    )
                }
            }
        }
        composeRule.onNodeWithText("Sampath Kumar").assertIsDisplayed()
        composeRule.onNodeWithText("Personal Assistant (Agent 1)")
            .performScrollTo()
            .assertIsDisplayed()
        composeRule.onNodeWithText("Sign Out").performScrollTo().assertIsDisplayed()
    }

    @Test
    @Config(qualifiers = "w411dp-h891dp-xxhdpi")
    fun chatDisplaysMessagesAndConfirmationCardOnStandardPhone() {
        val agentApi = mockk<AgentApi>()
        coEvery { agentApi.sendMessage(any()) } returns
            AgentMessageResponseDto(
                threadId = "t-1",
                reply = "Please confirm before sending email.",
                confirmation = PendingConfirmationDto(
                    id = "c-1",
                    actionType = "send_email",
                    payloadSummary = buildJsonObject { put("recipient", "team@example.com") },
                    status = "pending",
                    expiresAt = "2026-12-04T23:00:00Z"
                )
            )

        val chatVm = ChatViewModel(agentApi)
        composeRule.setContent {
            LifeOsTheme {
                ChatScreen(viewModel = chatVm, isAgentEnabled = true)
            }
        }
        composeRule.onNodeWithText("Personal Assistant").assertIsDisplayed()
        composeRule.onNodeWithText("Active").assertIsDisplayed()
        composeRule.onNodeWithContentDescription("Message input")
            .performTextInput("Send email to team")
        composeRule.onNodeWithContentDescription("Send message").performClick()

        composeRule.waitForIdle()
        composeRule.onNodeWithText("Confirmation Required: send_email").assertIsDisplayed()
        composeRule.onNodeWithText("Approve").assertIsDisplayed()
        composeRule.onNodeWithText("Reject").assertIsDisplayed()
    }

    @Test
    @Config(qualifiers = "w480dp-h960dp-xxxhdpi")
    fun tasksScreenRendersOnLargePhone() {
        val tasksApi = mockk<TasksApi>(relaxed = true)
        coEvery { tasksApi.listTasks() } returns
            listOf(
                TaskDto(
                    id = "task-1",
                    title = "Verify Android layout",
                    priority = "high",
                    status = "todo",
                    createdAt = "2026-12-04T00:00:00Z"
                )
            )
        coEvery { tasksApi.listReminders() } returns emptyList()
        val tasksVm = TasksViewModel(tasksApi)

        composeRule.setContent {
            LifeOsTheme {
                TasksScreen(viewModel = tasksVm)
            }
        }
        composeRule.waitForIdle()
        composeRule.onNodeWithText("Verify Android layout").assertIsDisplayed()
    }

    @Test
    @Config(qualifiers = "w480dp-h960dp-xxxhdpi")
    fun calendarScreenRendersOnLargePhone() {
        val calendarApi = mockk<CalendarApi>(relaxed = true)
        coEvery { calendarApi.listCalendars() } returns
            listOf(CalendarInfoDto("primary", "Personal", primary = true, selected = true))
        coEvery { calendarApi.listEvents(any()) } returns
            listOf(
                CalendarEventDto(
                    id = "ev-1",
                    provider = "google",
                    providerCalendarId = "primary",
                    providerEventId = "g-1",
                    title = "Design Review",
                    startAt = "2026-12-05T10:00:00Z",
                    endAt = "2026-12-05T11:00:00Z",
                    timezone = "UTC",
                    syncState = "synced"
                )
            )
        val calVm = CalendarViewModel(calendarApi)

        composeRule.setContent {
            LifeOsTheme {
                CalendarScreen(viewModel = calVm)
            }
        }
        composeRule.waitForIdle()
        composeRule.onNodeWithText("Design Review").assertIsDisplayed()
    }

    @Test
    @Config(qualifiers = "w480dp-h960dp-xxxhdpi")
    fun integrationsScreenRendersOnLargePhone() {
        val integrationsApi = mockk<IntegrationsApi>(relaxed = true)
        val agentApi = mockk<AgentApi>(relaxed = true)
        coEvery { integrationsApi.getStatus() } returns
            IntegrationStatusResponseDto(
                integrations = listOf(
                    IntegrationStatusItemDto(
                        provider = "google",
                        healthStatus = "disconnected"
                    )
                )
            )
        val intVm = IntegrationsViewModel(integrationsApi, agentApi)

        composeRule.setContent {
            LifeOsTheme {
                IntegrationsScreen(user = null, viewModel = intVm)
            }
        }
        composeRule.waitForIdle()
        composeRule.onNodeWithText("Activated Agents").assertIsDisplayed()
        composeRule.onNodeWithText("Connect Google Account").performScrollTo().assertIsDisplayed()
    }
}
