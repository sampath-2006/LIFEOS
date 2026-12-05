package com.lifeos.feature.calendar

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.lifeos.core.network.CalendarApi
import com.lifeos.core.network.CalendarEventDto
import com.lifeos.core.network.CalendarInfoDto
import com.lifeos.core.network.SelectedCalendarsUpdateRequestDto
import com.lifeos.core.network.toUserMessage
import dagger.hilt.android.lifecycle.HiltViewModel
import javax.inject.Inject
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class CalendarUiState(
    val calendars: List<CalendarInfoDto> = emptyList(),
    val events: List<CalendarEventDto> = emptyList(),
    val isLoading: Boolean = false,
    val errorMessage: String? = null
)

@HiltViewModel
class CalendarViewModel @Inject constructor(private val calendarApi: CalendarApi) : ViewModel() {
    private val _uiState = MutableStateFlow(CalendarUiState())
    val uiState: StateFlow<CalendarUiState> = _uiState.asStateFlow()

    fun loadCalendar(syncLive: Boolean = false) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }
            val calendars = runCatching { calendarApi.listCalendars() }.getOrDefault(emptyList())
            runCatching { calendarApi.listEvents(sync = syncLive) }.fold(
                onSuccess = { events ->
                    _uiState.update {
                        it.copy(
                            calendars = calendars,
                            events = events,
                            isLoading = false
                        )
                    }
                },
                onFailure = { error ->
                    _uiState.update {
                        it.copy(
                            calendars = calendars,
                            isLoading = false,
                            errorMessage = error.toUserMessage(
                                "Connect Google in Connect tab to sync."
                            )
                        )
                    }
                }
            )
        }
    }

    fun toggleCalendarSelection(calendarId: String) {
        val current = _uiState.value.calendars
        val updated = current.map {
            if (it.calendarId == calendarId) it.copy(selected = !it.selected) else it
        }
        val selectedIds = updated.filter { it.selected }.map { it.calendarId }
        if (selectedIds.isEmpty()) return

        viewModelScope.launch {
            runCatching {
                calendarApi.updateSelectedCalendars(SelectedCalendarsUpdateRequestDto(selectedIds))
            }.onSuccess {
                _uiState.update { it.copy(calendars = updated) }
                loadCalendar(syncLive = true)
            }.onFailure { error ->
                _uiState.update {
                    it.copy(errorMessage = error.toUserMessage("Could not update calendar."))
                }
            }
        }
    }
}
