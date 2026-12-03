package com.lifeos

import com.lifeos.core.auth.AuthRepository
import com.lifeos.core.network.UserProfileDto
import com.lifeos.feature.auth.AuthViewModel
import io.mockk.coEvery
import io.mockk.every
import io.mockk.mockk
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class AuthViewModelTest {
    private val testDispatcher = StandardTestDispatcher()
    private lateinit var authRepository: AuthRepository
    private lateinit var authState: MutableStateFlow<Boolean>

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
        authState = MutableStateFlow(false)
        authRepository = mockk(relaxed = true)
        every { authRepository.isAuthenticated } returns authState
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
    }

    @Test
    fun submitBlankCredentialsShowsValidationError() =
        runTest {
            val viewModel = AuthViewModel(authRepository)
            viewModel.submit()
            assertEquals(
                "Email and password are required.",
                viewModel.uiState.value.errorMessage,
            )
        }

    @Test
    fun loginSuccessClearsPasswordAndPopulatesUser() =
        runTest {
            val profile = UserProfileDto(
                id = "user-1",
                email = "alice@example.com",
                fullName = "Alice",
                timezone = "UTC",
                createdAt = "2026-12-03T00:00:00Z",
            )
            coEvery { authRepository.login("alice@example.com", "StrongPass!1") } coAnswers {
                authState.value = true
                Result.success(profile)
            }

            val viewModel = AuthViewModel(authRepository)
            viewModel.onEmailChanged("alice@example.com")
            viewModel.onPasswordChanged("StrongPass!1")
            viewModel.submit()
            advanceUntilIdle()

            assertTrue(viewModel.isAuthenticated.value)
            assertFalse(viewModel.uiState.value.isLoading)
            assertEquals("", viewModel.uiState.value.password)
            assertEquals("alice@example.com", viewModel.uiState.value.currentUser?.email)
            assertNull(viewModel.uiState.value.errorMessage)
        }
}
