package com.lifeos.feature.chat

import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material.icons.automirrored.filled.VolumeOff
import androidx.compose.material.icons.automirrored.filled.VolumeUp
import androidx.compose.material.icons.filled.Assistant
import androidx.compose.material.icons.filled.Mic
import androidx.compose.material.icons.filled.Stop
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.lifeos.ui.theme.GlassCard
import com.lifeos.ui.theme.GradientPillButton
import com.lifeos.ui.theme.LifeOsColors
import com.lifeos.ui.theme.LifeOsPrimaryGradient

private val quickPrompts = listOf(
    "Today's agenda",
    "List my tasks",
    "Plan my day"
)

@Composable
fun ChatScreen(
    viewModel: ChatViewModel,
    isAgentEnabled: Boolean = true,
    modifier: Modifier = Modifier
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    val context = LocalContext.current
    val isCompactHeight = LocalConfiguration.current.screenHeightDp < 500
    val listState = rememberLazyListState()

    LaunchedEffect(state.messages.size) {
        if (state.messages.isNotEmpty()) {
            listState.animateScrollToItem(state.messages.lastIndex)
        }
    }

    val voiceController = remember(context) {
        VoiceIoController(
            context = context,
            onTranscript = viewModel::sendVoiceTranscript,
            onListeningChanged = viewModel::onListeningChanged,
            onError = viewModel::onVoiceError
        )
    }

    DisposableEffect(voiceController) {
        onDispose { voiceController.release() }
    }

    val micPermissionLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) {
            voiceController.startListening()
        } else {
            viewModel.onVoiceError("Microphone permission is required for voice input.")
        }
    }

    val lastAssistantMsg = state.messages.lastOrNull { it.role == "assistant" }
    LaunchedEffect(lastAssistantMsg?.id, state.ttsEnabled) {
        if (state.ttsEnabled &&
            lastAssistantMsg != null &&
            lastAssistantMsg.id != state.lastSpokenMessageId
        ) {
            voiceController.speak(lastAssistantMsg.text)
            viewModel.markMessageSpoken(lastAssistantMsg.id)
        }
    }

    Column(
        modifier = modifier
            .fillMaxSize()
            .padding(
                horizontal = 16.dp,
                vertical = if (isCompactHeight) 6.dp else 12.dp
            )
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Surface(
                    shape = RoundedCornerShape(12.dp),
                    color = LifeOsColors.SurfaceElevated,
                    border = BorderStroke(1.dp, LifeOsColors.BorderGlass),
                    modifier = Modifier.size(40.dp)
                ) {
                    Box(contentAlignment = Alignment.Center) {
                        Icon(
                            imageVector = Icons.Default.Assistant,
                            contentDescription = null,
                            tint = LifeOsColors.AccentTeal
                        )
                    }
                }
                Spacer(modifier = Modifier.width(12.dp))
                Column {
                    Text(
                        text = "Personal Assistant",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold,
                        color = LifeOsColors.TextPrimary
                    )
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Box(
                            modifier = Modifier
                                .size(8.dp)
                                .background(
                                    color = if (isAgentEnabled) {
                                        LifeOsColors.AccentTeal
                                    } else {
                                        LifeOsColors.TextSecondary
                                    },
                                    shape = CircleShape
                                )
                        )
                        Spacer(modifier = Modifier.width(6.dp))
                        Text(
                            text = if (isAgentEnabled) "Active" else "Disabled",
                            style = MaterialTheme.typography.labelSmall,
                            color = LifeOsColors.TextSecondary
                        )
                    }
                }
            }

            IconButton(
                onClick = viewModel::toggleTts,
                modifier = Modifier.defaultMinSize(minWidth = 48.dp, minHeight = 48.dp)
            ) {
                Icon(
                    imageVector = if (state.ttsEnabled) {
                        Icons.AutoMirrored.Filled.VolumeUp
                    } else {
                        Icons.AutoMirrored.Filled.VolumeOff
                    },
                    contentDescription = if (state.ttsEnabled) {
                        "Disable voice responses"
                    } else {
                        "Enable voice responses"
                    },
                    tint = if (state.ttsEnabled) {
                        LifeOsColors.AccentTeal
                    } else {
                        LifeOsColors.TextSecondary
                    }
                )
            }
        }

        Spacer(modifier = Modifier.height(if (isCompactHeight) 6.dp else 12.dp))

        LazyColumn(
            state = listState,
            modifier = Modifier
                .weight(1f)
                .fillMaxWidth(),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            if (state.messages.isEmpty()) {
                item {
                    GlassCard(modifier = Modifier.fillMaxWidth()) {
                        Text(
                            text = "Ask me to manage your schedule, tasks, reminders, emails, " +
                                "or appointments. Use the mic icon for voice commands.",
                            style = MaterialTheme.typography.bodyMedium,
                            color = LifeOsColors.TextPrimary
                        )
                    }
                }
            }

            items(state.messages, key = { it.id }) { msg ->
                val isUser = msg.role == "user"
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = if (isUser) Arrangement.End else Arrangement.Start
                ) {
                    if (isUser) {
                        Box(
                            modifier = Modifier
                                .widthIn(max = 290.dp)
                                .background(
                                    brush = LifeOsPrimaryGradient,
                                    shape = RoundedCornerShape(18.dp)
                                )
                                .padding(horizontal = 16.dp, vertical = 12.dp)
                        ) {
                            Text(
                                text = msg.text,
                                style = MaterialTheme.typography.bodyMedium,
                                fontWeight = FontWeight.Medium,
                                color = LifeOsColors.TextPrimary
                            )
                        }
                    } else {
                        GlassCard(
                            modifier = Modifier.widthIn(max = 310.dp),
                            contentPadding = 14.dp
                        ) {
                            Text(
                                text = msg.text,
                                style = MaterialTheme.typography.bodyMedium,
                                color = LifeOsColors.TextPrimary
                            )
                        }
                    }
                }
            }
        }

        val confirmation = state.pendingConfirmation
        if (confirmation != null) {
            Spacer(modifier = Modifier.height(8.dp))
            GlassCard(modifier = Modifier.fillMaxWidth(), contentPadding = 14.dp) {
                Text(
                    text = "Confirmation Required: ${confirmation.actionType}",
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold,
                    color = LifeOsColors.AccentTeal
                )
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    text = confirmation.payloadSummary.toString(),
                    style = MaterialTheme.typography.bodySmall,
                    color = LifeOsColors.TextSecondary
                )
                Spacer(modifier = Modifier.height(10.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    GradientPillButton(
                        text = "Approve",
                        onClick = { viewModel.decideConfirmation("approve") },
                        modifier = Modifier.weight(1f)
                    )
                    OutlinedButton(
                        onClick = { viewModel.decideConfirmation("reject") },
                        border = BorderStroke(1.dp, LifeOsColors.BorderGlass),
                        shape = RoundedCornerShape(50),
                        modifier = Modifier
                            .weight(1f)
                            .defaultMinSize(minHeight = 52.dp)
                    ) {
                        Text("Reject", color = LifeOsColors.TextPrimary)
                    }
                }
            }
        }

        if (state.errorMessage != null) {
            Spacer(modifier = Modifier.height(6.dp))
            Text(
                text = state.errorMessage.orEmpty(),
                color = LifeOsColors.ErrorRed,
                style = MaterialTheme.typography.bodySmall
            )
        }

        if (!isCompactHeight || state.messages.isEmpty()) {
            Spacer(modifier = Modifier.height(if (isCompactHeight) 4.dp else 8.dp))
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                quickPrompts.forEach { prompt ->
                    Surface(
                        onClick = { viewModel.sendVoiceTranscript(prompt) },
                        enabled = !state.isSending,
                        shape = RoundedCornerShape(50),
                        color = LifeOsColors.SurfaceGlass,
                        border = BorderStroke(1.dp, LifeOsColors.BorderGlass)
                    ) {
                        Text(
                            text = prompt,
                            style = MaterialTheme.typography.labelMedium,
                            color = LifeOsColors.TextPrimary,
                            modifier = Modifier.padding(horizontal = 14.dp, vertical = 8.dp)
                        )
                    }
                }
            }
        }

        Spacer(modifier = Modifier.height(if (isCompactHeight) 6.dp else 10.dp))
        Surface(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(32.dp),
            color = LifeOsColors.SurfaceGlass,
            border = BorderStroke(1.dp, LifeOsColors.BorderGlass)
        ) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 8.dp, vertical = 6.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                IconButton(
                    onClick = {
                        if (state.isListening) {
                            voiceController.stopListening()
                        } else {
                            val granted = ContextCompat.checkSelfPermission(
                                context,
                                Manifest.permission.RECORD_AUDIO
                            ) == PackageManager.PERMISSION_GRANTED
                            if (granted) {
                                voiceController.startListening()
                            } else {
                                micPermissionLauncher.launch(Manifest.permission.RECORD_AUDIO)
                            }
                        }
                    },
                    modifier = Modifier.defaultMinSize(minWidth = 48.dp, minHeight = 48.dp)
                ) {
                    Icon(
                        imageVector = if (state.isListening) {
                            Icons.Default.Stop
                        } else {
                            Icons.Default.Mic
                        },
                        contentDescription = if (state.isListening) {
                            "Stop listening"
                        } else {
                            "Voice input"
                        },
                        tint = if (state.isListening) {
                            LifeOsColors.AccentOrange
                        } else {
                            LifeOsColors.TextSecondary
                        }
                    )
                }

                Box(
                    modifier = Modifier
                        .weight(1f)
                        .padding(horizontal = 4.dp),
                    contentAlignment = Alignment.CenterStart
                ) {
                    if (state.inputText.isEmpty()) {
                        Text(
                            text = "Ask Personal Assistant...",
                            style = MaterialTheme.typography.bodyMedium,
                            color = LifeOsColors.TextSecondary
                        )
                    }
                    BasicTextField(
                        value = state.inputText,
                        onValueChange = viewModel::onInputChanged,
                        textStyle = TextStyle(color = LifeOsColors.TextPrimary),
                        cursorBrush = SolidColor(LifeOsColors.AccentTeal),
                        maxLines = 3,
                        modifier = Modifier
                            .fillMaxWidth()
                            .semantics { contentDescription = "Message input" }
                    )
                }

                Spacer(modifier = Modifier.width(6.dp))

                val canSend = !state.isSending && state.inputText.isNotBlank()
                Surface(
                    onClick = viewModel::sendMessage,
                    enabled = canSend,
                    shape = CircleShape,
                    color = LifeOsColors.SurfaceElevated,
                    modifier = Modifier.size(44.dp)
                ) {
                    Box(
                        modifier = Modifier
                            .fillMaxSize()
                            .background(
                                brush = if (canSend) {
                                    LifeOsPrimaryGradient
                                } else {
                                    SolidColor(LifeOsColors.SurfaceElevated)
                                },
                                shape = CircleShape
                            ),
                        contentAlignment = Alignment.Center
                    ) {
                        if (state.isSending) {
                            CircularProgressIndicator(
                                modifier = Modifier.size(18.dp),
                                strokeWidth = 2.dp,
                                color = LifeOsColors.TextPrimary
                            )
                        } else {
                            Icon(
                                imageVector = Icons.AutoMirrored.Filled.Send,
                                contentDescription = "Send message",
                                tint = LifeOsColors.TextPrimary,
                                modifier = Modifier.size(20.dp)
                            )
                        }
                    }
                }
            }
        }
    }
}
