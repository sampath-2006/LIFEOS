package com.lifeos.feature.tasks

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.lifeos.core.network.ReminderCreateRequestDto
import com.lifeos.core.network.ReminderDto
import com.lifeos.core.network.TaskCreateRequestDto
import com.lifeos.core.network.TaskDto
import com.lifeos.core.network.TaskUpdateRequestDto
import com.lifeos.core.network.TasksApi
import com.lifeos.core.network.toUserMessage
import dagger.hilt.android.lifecycle.HiltViewModel
import java.time.Instant
import java.time.temporal.ChronoUnit
import javax.inject.Inject
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class TasksUiState(
    val tasks: List<TaskDto> = emptyList(),
    val reminders: List<ReminderDto> = emptyList(),
    val newTaskTitle: String = "",
    val newReminderTitle: String = "",
    val isUrgentReminder: Boolean = false,
    val isLoading: Boolean = false,
    val errorMessage: String? = null
)

@HiltViewModel
class TasksViewModel @Inject constructor(private val tasksApi: TasksApi) : ViewModel() {
    private val _uiState = MutableStateFlow(TasksUiState())
    val uiState: StateFlow<TasksUiState> = _uiState.asStateFlow()

    fun refresh() {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }
            runCatching {
                val tasks = tasksApi.listTasks()
                val reminders = tasksApi.listReminders()
                tasks to reminders
            }.fold(
                onSuccess = { (tasks, reminders) ->
                    _uiState.update {
                        it.copy(
                            tasks = tasks,
                            reminders = reminders,
                            isLoading = false
                        )
                    }
                },
                onFailure = { error ->
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = error.toUserMessage("Failed to load tasks.")
                        )
                    }
                }
            )
        }
    }

    fun onNewTaskTitleChanged(value: String) {
        _uiState.update { it.copy(newTaskTitle = value, errorMessage = null) }
    }

    fun onNewReminderTitleChanged(value: String) {
        _uiState.update { it.copy(newReminderTitle = value, errorMessage = null) }
    }

    fun onUrgentChanged(urgent: Boolean) {
        _uiState.update { it.copy(isUrgentReminder = urgent) }
    }

    fun addTask() {
        val title = _uiState.value.newTaskTitle.trim()
        if (title.isEmpty()) return
        viewModelScope.launch {
            runCatching {
                tasksApi.createTask(TaskCreateRequestDto(title = title))
            }.fold(
                onSuccess = { created ->
                    _uiState.update {
                        it.copy(newTaskTitle = "", tasks = listOf(created) + it.tasks)
                    }
                },
                onFailure = { error ->
                    _uiState.update {
                        it.copy(errorMessage = error.toUserMessage("Could not add task."))
                    }
                }
            )
        }
    }

    fun toggleTaskDone(task: TaskDto) {
        val nextStatus = if (task.status == "done") "todo" else "done"
        viewModelScope.launch {
            runCatching {
                tasksApi.updateTask(task.id, TaskUpdateRequestDto(status = nextStatus))
            }.onSuccess { updated ->
                _uiState.update { state ->
                    state.copy(tasks = state.tasks.map { if (it.id == updated.id) updated else it })
                }
            }.onFailure { error ->
                _uiState.update {
                    it.copy(errorMessage = error.toUserMessage("Could not update task."))
                }
            }
        }
    }

    fun deleteTask(taskId: String) {
        viewModelScope.launch {
            runCatching { tasksApi.deleteTask(taskId) }.onSuccess {
                _uiState.update { state ->
                    state.copy(tasks = state.tasks.filterNot { it.id == taskId })
                }
            }.onFailure { error ->
                _uiState.update {
                    it.copy(errorMessage = error.toUserMessage("Could not delete task."))
                }
            }
        }
    }

    fun addQuickReminder(minutesAhead: Long = 15L) {
        val title = _uiState.value.newReminderTitle.trim()
        if (title.isEmpty()) return
        val scheduledIso = Instant.now().plus(minutesAhead, ChronoUnit.MINUTES).toString()
        viewModelScope.launch {
            runCatching {
                tasksApi.createReminder(
                    ReminderCreateRequestDto(
                        title = title,
                        scheduledAt = scheduledIso,
                        isUrgent = _uiState.value.isUrgentReminder
                    )
                )
            }.fold(
                onSuccess = { created ->
                    _uiState.update {
                        it.copy(
                            newReminderTitle = "",
                            isUrgentReminder = false,
                            reminders = it.reminders + created
                        )
                    }
                },
                onFailure = { error ->
                    _uiState.update {
                        it.copy(errorMessage = error.toUserMessage("Could not add reminder."))
                    }
                }
            )
        }
    }

    fun cancelReminder(reminderId: String) {
        viewModelScope.launch {
            runCatching { tasksApi.cancelReminder(reminderId) }.onSuccess { updated ->
                _uiState.update { state ->
                    state.copy(
                        reminders = state.reminders.map {
                            if (it.id == updated.id) updated else it
                        }
                    )
                }
            }.onFailure { error ->
                _uiState.update {
                    it.copy(errorMessage = error.toUserMessage("Could not cancel reminder."))
                }
            }
        }
    }
}
