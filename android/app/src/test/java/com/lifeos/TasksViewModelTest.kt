package com.lifeos

import com.lifeos.core.network.TaskDto
import com.lifeos.core.network.TasksApi
import com.lifeos.feature.tasks.TasksViewModel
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
import org.junit.Before
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class TasksViewModelTest {
    private val testDispatcher = StandardTestDispatcher()
    private lateinit var tasksApi: TasksApi

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
        tasksApi = mockk()
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
    }

    @Test
    fun addAndToggleTaskUpdatesUiState() = runTest {
        val created = TaskDto(
            id = "t-1",
            title = "Buy groceries",
            priority = "medium",
            status = "todo",
            createdAt = "2026-12-04T00:00:00Z"
        )
        val completed = created.copy(status = "done")
        coEvery { tasksApi.createTask(any()) } returns created
        coEvery { tasksApi.updateTask("t-1", any()) } returns completed

        val viewModel = TasksViewModel(tasksApi)
        viewModel.onNewTaskTitleChanged("Buy groceries")
        viewModel.addTask()
        advanceUntilIdle()

        assertEquals(1, viewModel.uiState.value.tasks.size)
        assertEquals("todo", viewModel.uiState.value.tasks.first().status)

        viewModel.toggleTaskDone(created)
        advanceUntilIdle()

        assertEquals("done", viewModel.uiState.value.tasks.first().status)
    }
}
