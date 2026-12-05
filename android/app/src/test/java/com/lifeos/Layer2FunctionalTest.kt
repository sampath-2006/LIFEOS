package com.lifeos

import com.lifeos.core.auth.AuthRepository
import com.lifeos.core.auth.TokenStore
import com.lifeos.core.network.AgentApi
import com.lifeos.core.network.AgentStateDto
import com.lifeos.core.network.AuthApi
import com.lifeos.core.network.AuthInterceptor
import com.lifeos.core.network.ReminderDto
import com.lifeos.core.network.TaskDto
import com.lifeos.core.network.TasksApi
import com.lifeos.core.network.TokenAuthenticator
import com.lifeos.core.network.TokenPairDto
import com.lifeos.core.network.UserProfileDto
import com.lifeos.core.network.toUserMessage
import com.lifeos.feature.auth.AuthViewModel
import com.lifeos.feature.settings.SettingsViewModel
import com.lifeos.feature.tasks.TasksViewModel
import io.mockk.coEvery
import io.mockk.every
import io.mockk.mockk
import java.io.IOException
import javax.inject.Provider
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import okhttp3.Interceptor
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.Protocol
import okhttp3.Request
import okhttp3.Response
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import retrofit2.HttpException
import retrofit2.Response as RetrofitResponse

private class FakeTokenStore(initialAccess: String? = null, initialRefresh: String? = null) :
    TokenStore {
    private var access: String? = initialAccess
    private var refresh: String? = initialRefresh
    private val authFlow = MutableStateFlow(!initialAccess.isNullOrBlank())
    override val isAuthenticated: StateFlow<Boolean> = authFlow.asStateFlow()

    override fun getAccessToken(): String? = access

    override fun getRefreshToken(): String? = refresh

    override fun saveTokens(accessToken: String, refreshToken: String) {
        access = accessToken
        refresh = refreshToken
        authFlow.value = true
    }

    override fun clearTokens() {
        access = null
        refresh = null
        authFlow.value = false
    }
}

@OptIn(ExperimentalCoroutinesApi::class)
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class Layer2FunctionalTest {
    private val testDispatcher = StandardTestDispatcher()

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
    }

    @Test
    fun apiErrorParserExtractsFastApiStringArrayAndNetworkErrors() {
        val mediaType = "application/json".toMediaType()
        val stringError = HttpException(
            RetrofitResponse.error<Any>(
                401,
                """{"detail":"Invalid email or password."}""".toResponseBody(mediaType)
            )
        )
        assertEquals("Invalid email or password.", stringError.toUserMessage("Fallback"))

        val arrayError = HttpException(
            RetrofitResponse.error<Any>(
                422,
                """{"detail":[{"msg":"Email domain is not valid"}]}""".toResponseBody(mediaType)
            )
        )
        assertEquals("Email domain is not valid", arrayError.toUserMessage("Fallback"))

        val offlineError = IOException("timeout")
        assertTrue(offlineError.toUserMessage("Fallback").contains("Cannot reach server"))
    }

    @Test
    fun authInterceptorSkipsPublicEndpointsAndAttachesBearerElsewhere() {
        val store = FakeTokenStore(initialAccess = "tok-123", initialRefresh = "ref-123")
        val interceptor = AuthInterceptor(store)

        val capturedHeaders = mutableListOf<String?>()
        fun chainFor(url: String): Interceptor.Chain {
            val req = Request.Builder().url(url).build()
            val chain = mockk<Interceptor.Chain>()
            every { chain.request() } returns req
            every { chain.proceed(any()) } answers {
                val proceeded = firstArg<Request>()
                capturedHeaders.add(proceeded.header("Authorization"))
                Response.Builder()
                    .request(proceeded)
                    .protocol(Protocol.HTTP_1_1)
                    .code(200)
                    .message("OK")
                    .build()
            }
            return chain
        }

        interceptor.intercept(chainFor("http://127.0.0.1:8000/api/v1/auth/login"))
        interceptor.intercept(chainFor("http://127.0.0.1:8000/api/v1/tasks"))

        assertNull(capturedHeaders[0])
        assertEquals("Bearer tok-123", capturedHeaders[1])
    }

    @Test
    fun tokenAuthenticatorRefreshesAndRetriesOn401() {
        val store = FakeTokenStore(initialAccess = "expired", initialRefresh = "refresh-1")
        val authApi = mockk<AuthApi>()
        coEvery { authApi.refresh(any()) } returns TokenPairDto(
            accessToken = "fresh-access",
            refreshToken = "fresh-refresh",
            expiresInSeconds = 900
        )
        val authenticator = TokenAuthenticator(store, Provider { authApi })

        val failedReq = Request.Builder()
            .url("http://127.0.0.1:8000/api/v1/tasks")
            .header("Authorization", "Bearer expired")
            .build()
        val unauthorizedResponse = Response.Builder()
            .request(failedReq)
            .protocol(Protocol.HTTP_1_1)
            .code(401)
            .message("Unauthorized")
            .build()

        val retried = authenticator.authenticate(null, unauthorizedResponse)
        assertEquals("Bearer fresh-access", retried?.header("Authorization"))
        assertEquals("fresh-access", store.getAccessToken())
        assertEquals("fresh-refresh", store.getRefreshToken())
    }

    @Test
    fun authViewModelSyncsPersonalAssistantStateAndValidatesRegisterInputs() = runTest {
        val repo = mockk<AuthRepository>(relaxed = true)
        val authState = MutableStateFlow(true)
        every { repo.isAuthenticated } returns authState
        val profile = UserProfileDto(
            id = "u-1",
            email = "user@example.com",
            fullName = "Test User",
            timezone = "Asia/Calcutta",
            createdAt = "2026-12-05T00:00:00Z",
            agentStates = listOf(
                AgentStateDto(
                    agentKey = "personal_assistant",
                    isEnabled = true,
                    updatedAt = "2026-12-05T00:00:00Z"
                )
            )
        )
        coEvery { repo.fetchProfile() } returns Result.success(profile)

        val viewModel = AuthViewModel(repo)
        viewModel.setRegisterMode(true)
        viewModel.onEmailChanged("user@example.com")
        viewModel.onPasswordChanged("short")
        viewModel.submit()
        assertEquals("Full name is required to register.", viewModel.uiState.value.errorMessage)

        viewModel.onFullNameChanged("Test User")
        viewModel.submit()
        assertEquals(
            "Password must be at least 8 characters.",
            viewModel.uiState.value.errorMessage
        )

        viewModel.loadProfileIfNeeded()
        advanceUntilIdle()
        assertTrue(viewModel.uiState.value.currentUser!!.agentStates.first().isEnabled)

        viewModel.setPersonalAssistantEnabled(false)
        assertFalse(viewModel.uiState.value.currentUser!!.agentStates.first().isEnabled)
    }

    @Test
    fun tasksViewModelCreatesUrgentReminderDeletesTaskAndSurfacesErrors() = runTest {
        val tasksApi = mockk<TasksApi>()
        val createdReminder = ReminderDto(
            id = "r-1",
            title = "Take meds",
            scheduledAt = "2026-12-05T14:00:00Z",
            channel = "fcm",
            isUrgent = true,
            status = "pending"
        )
        coEvery { tasksApi.createReminder(any()) } returns createdReminder
        coEvery { tasksApi.deleteTask("t-1") } throws HttpException(
            RetrofitResponse.error<Any>(
                404,
                """{"detail":"Task not found."}""".toResponseBody("application/json".toMediaType())
            )
        )

        val viewModel = TasksViewModel(tasksApi)
        viewModel.onNewReminderTitleChanged("Take meds")
        viewModel.onUrgentChanged(true)
        viewModel.addQuickReminder(15L)
        advanceUntilIdle()

        assertEquals(1, viewModel.uiState.value.reminders.size)
        assertTrue(viewModel.uiState.value.reminders.first().isUrgent)
        assertFalse(viewModel.uiState.value.isUrgentReminder)

        viewModel.deleteTask("t-1")
        advanceUntilIdle()
        assertEquals("Task not found.", viewModel.uiState.value.errorMessage)
    }

    @Test
    fun settingsViewModelInvokesSyncCallbackOnAgentToggle() = runTest {
        val agentApi = mockk<AgentApi>()
        coEvery { agentApi.updateAgentState(any()) } returns AgentStateDto(
            agentKey = "personal_assistant",
            isEnabled = false,
            updatedAt = "2026-12-05T00:00:00Z"
        )

        var syncedValue: Boolean? = null
        val viewModel = SettingsViewModel(agentApi)
        viewModel.toggleAgent(false) { syncedValue = it }
        advanceUntilIdle()

        assertEquals(false, syncedValue)
        assertFalse(viewModel.uiState.value.isAgentEnabled)
        assertEquals("Personal Assistant disabled.", viewModel.uiState.value.statusMessage)
    }

    @Test
    fun tasksViewModelRefreshSurfacesTaskDtoList() = runTest {
        val tasksApi = mockk<TasksApi>()
        coEvery { tasksApi.listTasks() } returns listOf(
            TaskDto(
                id = "t-1",
                title = "Verify Layer 2",
                priority = "high",
                status = "todo",
                createdAt = "2026-12-05T00:00:00Z"
            )
        )
        coEvery { tasksApi.listReminders() } returns emptyList()

        val viewModel = TasksViewModel(tasksApi)
        viewModel.refresh()
        advanceUntilIdle()

        assertEquals(1, viewModel.uiState.value.tasks.size)
        assertEquals("Verify Layer 2", viewModel.uiState.value.tasks.first().title)
    }
}
