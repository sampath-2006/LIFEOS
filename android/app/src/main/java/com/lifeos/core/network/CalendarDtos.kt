package com.lifeos.core.network

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class CalendarEventDto(
    val id: String,
    val provider: String,
    @SerialName("provider_calendar_id") val providerCalendarId: String,
    @SerialName("provider_event_id") val providerEventId: String,
    val title: String,
    val description: String? = null,
    @SerialName("start_at") val startAt: String,
    @SerialName("end_at") val endAt: String,
    val timezone: String,
    val location: String? = null,
    @SerialName("meeting_link") val meetingLink: String? = null,
    @SerialName("sync_state") val syncState: String
)

@Serializable
data class CalendarInfoDto(
    @SerialName("calendar_id") val calendarId: String,
    val summary: String,
    val primary: Boolean = false,
    val selected: Boolean = false
)

@Serializable
data class SelectedCalendarsUpdateRequestDto(
    @SerialName("calendar_ids") val calendarIds: List<String>
)
