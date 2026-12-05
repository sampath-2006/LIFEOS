package com.lifeos.feature.integrations

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Assistant
import androidx.compose.material.icons.filled.Mic
import androidx.compose.material.icons.filled.Notifications
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.lifeos.core.network.UserProfileDto
import com.lifeos.ui.theme.GlassCard
import com.lifeos.ui.theme.GlassTextField
import com.lifeos.ui.theme.GradientPillButton
import com.lifeos.ui.theme.LifeOsColors
import com.lifeos.ui.theme.StatusPill

@Composable
fun IntegrationsScreen(
    user: UserProfileDto?,
    viewModel: IntegrationsViewModel,
    modifier: Modifier = Modifier,
    onAgentToggled: (Boolean) -> Unit = {}
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    val context = LocalContext.current

    var micGranted by remember {
        mutableStateOf(
            ContextCompat.checkSelfPermission(
                context,
                Manifest.permission.RECORD_AUDIO
            ) == PackageManager.PERMISSION_GRANTED
        )
    }
    var notifGranted by remember {
        mutableStateOf(
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                ContextCompat.checkSelfPermission(
                    context,
                    Manifest.permission.POST_NOTIFICATIONS
                ) == PackageManager.PERMISSION_GRANTED
            } else {
                true
            }
        )
    }

    val micLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.RequestPermission()
    ) { granted -> micGranted = granted }

    val notifLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.RequestPermission()
    ) { granted -> notifGranted = granted }

    LaunchedEffect(Unit) {
        viewModel.refresh()
    }
    LaunchedEffect(user) {
        val paState = user?.agentStates?.firstOrNull { it.agentKey == "personal_assistant" }
        if (paState != null) {
            viewModel.syncAgentState(paState.isEnabled)
        }
    }
    LaunchedEffect(state.pendingOAuthUrl) {
        val url = state.pendingOAuthUrl ?: return@LaunchedEffect
        context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
        viewModel.clearPendingOAuthUrl()
    }

    LazyColumn(
        modifier = modifier
            .fillMaxSize()
            .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        item {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = "Activated Agents",
                    style = MaterialTheme.typography.titleLarge,
                    fontWeight = FontWeight.Bold,
                    color = LifeOsColors.TextPrimary
                )
                StatusPill(
                    text = if (state.isAgentEnabled) "1 Active" else "Paused",
                    isActive = state.isAgentEnabled
                )
            }
            Spacer(modifier = Modifier.height(10.dp))
            GlassCard(modifier = Modifier.fillMaxWidth()) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Icon(
                        imageVector = Icons.Default.Assistant,
                        contentDescription = null,
                        tint = LifeOsColors.AccentTeal
                    )
                    Spacer(modifier = Modifier.width(12.dp))
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = "Personal Assistant",
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.SemiBold,
                            color = LifeOsColors.TextPrimary
                        )
                        Text(
                            text = "Calendar, Gmail, Tasks, Reminders & Bookings",
                            style = MaterialTheme.typography.bodySmall,
                            color = LifeOsColors.TextSecondary
                        )
                    }
                    Switch(
                        checked = state.isAgentEnabled,
                        onCheckedChange = { enabled ->
                            viewModel.toggleAgent(enabled, onAgentToggled)
                        },
                        colors = SwitchDefaults.colors(
                            checkedThumbColor = LifeOsColors.TextPrimary,
                            checkedTrackColor = LifeOsColors.AccentTeal
                        )
                    )
                }
            }
        }

        item {
            Spacer(modifier = Modifier.height(4.dp))
            Text(
                text = "Device Permissions",
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold,
                color = LifeOsColors.TextPrimary
            )
            Spacer(modifier = Modifier.height(8.dp))
            GlassCard(modifier = Modifier.fillMaxWidth(), contentPadding = 14.dp) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Icon(
                        Icons.Default.Mic,
                        contentDescription = null,
                        tint = LifeOsColors.AccentTeal
                    )
                    Spacer(modifier = Modifier.width(12.dp))
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = "Microphone",
                            style = MaterialTheme.typography.bodyLarge,
                            color = LifeOsColors.TextPrimary
                        )
                        Text(
                            text = "Voice commands & speech input",
                            style = MaterialTheme.typography.bodySmall,
                            color = LifeOsColors.TextSecondary
                        )
                    }
                    Switch(
                        checked = micGranted,
                        onCheckedChange = {
                            if (!micGranted) {
                                micLauncher.launch(Manifest.permission.RECORD_AUDIO)
                            }
                        },
                        colors = SwitchDefaults.colors(
                            checkedThumbColor = LifeOsColors.TextPrimary,
                            checkedTrackColor = LifeOsColors.AccentTeal
                        )
                    )
                }
            }
            Spacer(modifier = Modifier.height(8.dp))
            GlassCard(modifier = Modifier.fillMaxWidth(), contentPadding = 14.dp) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Icon(
                        Icons.Default.Notifications,
                        contentDescription = null,
                        tint = LifeOsColors.AccentOrange
                    )
                    Spacer(modifier = Modifier.width(12.dp))
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = "Notifications",
                            style = MaterialTheme.typography.bodyLarge,
                            color = LifeOsColors.TextPrimary
                        )
                        Text(
                            text = "Reminders and confirmation alerts",
                            style = MaterialTheme.typography.bodySmall,
                            color = LifeOsColors.TextSecondary
                        )
                    }
                    Switch(
                        checked = notifGranted,
                        onCheckedChange = {
                            if (!notifGranted &&
                                Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU
                            ) {
                                notifLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
                            }
                        },
                        colors = SwitchDefaults.colors(
                            checkedThumbColor = LifeOsColors.TextPrimary,
                            checkedTrackColor = LifeOsColors.AccentTeal
                        )
                    )
                }
            }
        }

        item {
            Spacer(modifier = Modifier.height(4.dp))
            Text(
                text = "API Integration Center",
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold,
                color = LifeOsColors.TextPrimary
            )
        }

        items(state.integrations, key = { it.provider }) { item ->
            val isHealthy = item.healthStatus in setOf("connected", "configured", "available")
            GlassCard(modifier = Modifier.fillMaxWidth(), contentPadding = 14.dp) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = item.provider.replace("_", " ").uppercase(),
                        style = MaterialTheme.typography.titleSmall,
                        fontWeight = FontWeight.SemiBold,
                        color = LifeOsColors.TextPrimary
                    )
                    StatusPill(text = item.healthStatus, isActive = isHealthy)
                }
                if (item.lastOperation != null) {
                    Spacer(modifier = Modifier.height(4.dp))
                    Text(
                        text = "${item.lastHttpMethod ?: "OP"} ${item.lastOperation} " +
                            "(${item.lastHttpStatus ?: "-"}, ${item.lastLatencyMs ?: 0}ms)",
                        style = MaterialTheme.typography.bodySmall,
                        color = LifeOsColors.TextSecondary
                    )
                }
                if (!item.lastError.isNullOrBlank()) {
                    Spacer(modifier = Modifier.height(4.dp))
                    Text(
                        text = item.lastError,
                        style = MaterialTheme.typography.bodySmall,
                        color = LifeOsColors.ErrorRed
                    )
                }
                if (item.provider == "google") {
                    Spacer(modifier = Modifier.height(10.dp))
                    if (item.healthStatus == "connected") {
                        OutlinedButton(
                            onClick = { viewModel.disconnectProvider("google") },
                            border = BorderStroke(1.dp, LifeOsColors.BorderGlass),
                            shape = RoundedCornerShape(50),
                            modifier = Modifier.defaultMinSize(minHeight = 48.dp)
                        ) {
                            Text("Disconnect Google", color = LifeOsColors.TextPrimary)
                        }
                    } else {
                        GradientPillButton(
                            text = "Connect Google Account",
                            onClick = viewModel::connectGoogle
                        )
                    }
                }
            }
        }

        item {
            GlassCard(modifier = Modifier.fillMaxWidth()) {
                Text(
                    text = "Link WhatsApp Channel",
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold,
                    color = LifeOsColors.TextPrimary
                )
                Spacer(modifier = Modifier.height(8.dp))
                GlassTextField(
                    value = state.whatsAppPhone,
                    onValueChange = viewModel::onWhatsAppPhoneChanged,
                    label = "+15550109988"
                )
                Spacer(modifier = Modifier.height(10.dp))
                GradientPillButton(
                    text = "Link WhatsApp Number",
                    onClick = viewModel::linkWhatsApp,
                    enabled = state.whatsAppPhone.isNotBlank()
                )
            }
        }

        if (state.statusMessage != null) {
            item {
                Text(
                    text = state.statusMessage.orEmpty(),
                    style = MaterialTheme.typography.bodySmall,
                    color = LifeOsColors.AccentTeal
                )
            }
        }
    }
}
