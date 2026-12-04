package com.lifeos.core.network

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class TaskCreateRequestDto(
    val title: String,
    val description: String? = null,
    val priority: String = "medium",
    val category: String? = null
)

@Serializable
data class TaskUpdateRequestDto(
    val title: String? = null,
    val status: String? = null,
    val priority: String? = null
)

@Serializable
data class TaskDto(
    val id: String,
    @SerialName("parent_task_id") val parentTaskId: String? = null,
    val title: String,
    val description: String? = null,
    @SerialName("due_at") val dueAt: String? = null,
    val priority: String,
    val status: String,
    val category: String? = null,
    @SerialName("completed_at") val completedAt: String? = null,
    @SerialName("created_at") val createdAt: String
)

@Serializable
data class ReminderCreateRequestDto(
    val title: String,
    @SerialName("scheduled_at") val scheduledAt: String,
    val channel: String = "fcm",
    @SerialName("is_urgent") val isUrgent: Boolean = false
)

@Serializable
data class ReminderDto(
    val id: String,
    val title: String,
    @SerialName("scheduled_at") val scheduledAt: String,
    val channel: String,
    @SerialName("is_urgent") val isUrgent: Boolean,
    val status: String,
    @SerialName("delivery_outcome") val deliveryOutcome: String? = null
)

@Serializable
data class DeviceTokenRegisterRequestDto(
    @SerialName("fcm_token") val fcmToken: String,
    val platform: String = "android",
    @SerialName("device_name") val deviceName: String? = null
)
