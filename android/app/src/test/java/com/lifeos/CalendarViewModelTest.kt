package com.lifeos

import com.lifeos.core.network.CalendarApi
import com.lifeos.core.network.CalendarEventDto
import com.lifeos.core.network.CalendarInfoDto
import com.lifeos.feature.calendar.CalendarViewModel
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
class CalendarViewModelTest {
    private val testDispatcher = StandardTestDispatcher()
    private lateinit var calendarApi: CalendarApi

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
        calendarApi = mockk()
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
    }

    @Test
    fun loadCalendarPopulatesCalendarsAndEvents() = runTest {
        coEvery { calendarApi.listCalendars() } returns
            listOf(
                CalendarInfoDto(
                    calendarId = "primary",
                    summary = "Personal",
                    primary = true,
                    selected = true
                )
            )
        coEvery { calendarApi.listEvents(sync = false) } returns
            listOf(
                CalendarEventDto(
                    id = "ev-1",
                    provider = "google",
                    providerCalendarId = "primary",
                    providerEventId = "g-1",
                    title = "Project Sync",
                    startAt = "2026-12-05T11:00:00Z",
                    endAt = "2026-12-05T12:00:00Z",
                    timezone = "UTC",
                    syncState = "synced"
                )
            )

        val viewModel = CalendarViewModel(calendarApi)
        viewModel.loadCalendar()
        advanceUntilIdle()

        assertEquals(1, viewModel.uiState.value.calendars.size)
        assertEquals(1, viewModel.uiState.value.events.size)
        assertEquals("Project Sync", viewModel.uiState.value.events.first().title)
    }
}
