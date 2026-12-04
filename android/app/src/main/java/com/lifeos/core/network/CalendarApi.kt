package com.lifeos.core.network

import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.PATCH
import retrofit2.http.Query

interface CalendarApi {
    @GET("api/v1/calendar/events")
    suspend fun listEvents(@Query("sync") sync: Boolean = false): List<CalendarEventDto>

    @GET("api/v1/calendar/calendars")
    suspend fun listCalendars(): List<CalendarInfoDto>

    @PATCH("api/v1/calendar/calendars")
    suspend fun updateSelectedCalendars(@Body body: SelectedCalendarsUpdateRequestDto): List<String>
}
