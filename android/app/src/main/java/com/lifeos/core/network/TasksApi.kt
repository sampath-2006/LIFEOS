package com.lifeos.core.network

import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.DELETE
import retrofit2.http.GET
import retrofit2.http.PATCH
import retrofit2.http.POST
import retrofit2.http.Path

interface TasksApi {
    @GET("api/v1/tasks")
    suspend fun listTasks(): List<TaskDto>

    @POST("api/v1/tasks")
    suspend fun createTask(@Body body: TaskCreateRequestDto): TaskDto

    @PATCH("api/v1/tasks/{taskId}")
    suspend fun updateTask(
        @Path("taskId") taskId: String,
        @Body body: TaskUpdateRequestDto
    ): TaskDto

    @DELETE("api/v1/tasks/{taskId}")
    suspend fun deleteTask(@Path("taskId") taskId: String): Response<Unit>

    @GET("api/v1/reminders")
    suspend fun listReminders(): List<ReminderDto>

    @POST("api/v1/reminders")
    suspend fun createReminder(@Body body: ReminderCreateRequestDto): ReminderDto

    @DELETE("api/v1/reminders/{reminderId}")
    suspend fun cancelReminder(@Path("reminderId") reminderId: String): ReminderDto

    @POST("api/v1/notifications/devices")
    suspend fun registerDeviceToken(@Body body: DeviceTokenRegisterRequestDto): Response<Unit>
}
