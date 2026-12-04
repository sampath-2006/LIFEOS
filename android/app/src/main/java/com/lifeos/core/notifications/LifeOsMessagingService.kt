package com.lifeos.core.notifications

import android.os.Build
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage
import com.lifeos.core.auth.TokenStore
import com.lifeos.core.network.DeviceTokenRegisterRequestDto
import com.lifeos.core.network.TasksApi
import dagger.hilt.android.AndroidEntryPoint
import javax.inject.Inject
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch

@AndroidEntryPoint
class LifeOsMessagingService : FirebaseMessagingService() {
    @Inject
    lateinit var tasksApi: TasksApi

    @Inject
    lateinit var tokenStore: TokenStore

    private val serviceScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    override fun onNewToken(token: String) {
        super.onNewToken(token)
        if (!tokenStore.isAuthenticated.value) return
        serviceScope.launch {
            runCatching {
                tasksApi.registerDeviceToken(
                    DeviceTokenRegisterRequestDto(
                        fcmToken = token,
                        deviceName = "${Build.MANUFACTURER} ${Build.MODEL}"
                    )
                )
            }
        }
    }

    override fun onMessageReceived(message: RemoteMessage) {
        super.onMessageReceived(message)
        val title = message.notification?.title ?: "LIFEOS Reminder"
        val body = message.notification?.body ?: message.data["body"] ?: return
        NotificationHelper.showReminderNotification(
            context = applicationContext,
            title = title,
            body = body,
            notificationId = message.messageId?.hashCode() ?: System.currentTimeMillis().toInt()
        )
    }
}
