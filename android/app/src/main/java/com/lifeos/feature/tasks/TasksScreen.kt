package com.lifeos.feature.tasks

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
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.DeleteOutline
import androidx.compose.material.icons.filled.NotificationsOff
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CheckboxDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.lifeos.ui.theme.GlassCard
import com.lifeos.ui.theme.GlassTextField
import com.lifeos.ui.theme.LifeOsColors
import com.lifeos.ui.theme.StatusPill

@Composable
fun TasksScreen(viewModel: TasksViewModel, modifier: Modifier = Modifier) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    LaunchedEffect(Unit) {
        viewModel.refresh()
    }

    LazyColumn(
        modifier = modifier
            .fillMaxSize()
            .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        item {
            Text(
                text = "Tasks",
                style = MaterialTheme.typography.titleLarge,
                fontWeight = FontWeight.Bold,
                color = LifeOsColors.TextPrimary
            )
            Spacer(modifier = Modifier.height(10.dp))
            Row(verticalAlignment = Alignment.CenterVertically) {
                GlassTextField(
                    value = state.newTaskTitle,
                    onValueChange = viewModel::onNewTaskTitleChanged,
                    label = "Add a task...",
                    modifier = Modifier.weight(1f)
                )
                Spacer(modifier = Modifier.width(8.dp))
                IconButton(
                    onClick = viewModel::addTask,
                    modifier = Modifier.defaultMinSize(minWidth = 48.dp, minHeight = 48.dp)
                ) {
                    Icon(
                        Icons.Default.Add,
                        contentDescription = "Add task",
                        tint = LifeOsColors.AccentTeal
                    )
                }
            }
        }

        items(state.tasks, key = { "task-${it.id}" }) { task ->
            GlassCard(modifier = Modifier.fillMaxWidth(), contentPadding = 12.dp) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Checkbox(
                        checked = task.status == "done",
                        onCheckedChange = { viewModel.toggleTaskDone(task) },
                        colors = CheckboxDefaults.colors(
                            checkedColor = LifeOsColors.AccentTeal,
                            uncheckedColor = LifeOsColors.BorderGlass,
                            checkmarkColor = LifeOsColors.BackgroundDeep
                        )
                    )
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = task.title,
                            style = MaterialTheme.typography.bodyLarge,
                            color = LifeOsColors.TextPrimary
                        )
                        Spacer(modifier = Modifier.height(4.dp))
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            StatusPill(text = task.priority, isActive = task.priority == "high")
                            StatusPill(text = task.status, isActive = task.status == "done")
                        }
                    }
                    IconButton(
                        onClick = { viewModel.deleteTask(task.id) },
                        modifier = Modifier.defaultMinSize(minWidth = 48.dp, minHeight = 48.dp)
                    ) {
                        Icon(
                            Icons.Default.DeleteOutline,
                            contentDescription = "Delete task",
                            tint = LifeOsColors.TextSecondary
                        )
                    }
                }
            }
        }

        item {
            Spacer(modifier = Modifier.height(8.dp))
            Text(
                text = "Reminders",
                style = MaterialTheme.typography.titleLarge,
                fontWeight = FontWeight.Bold,
                color = LifeOsColors.TextPrimary
            )
            Spacer(modifier = Modifier.height(10.dp))
            Row(verticalAlignment = Alignment.CenterVertically) {
                GlassTextField(
                    value = state.newReminderTitle,
                    onValueChange = viewModel::onNewReminderTitleChanged,
                    label = "Remind me in 15 min...",
                    modifier = Modifier.weight(1f)
                )
                Spacer(modifier = Modifier.width(8.dp))
                IconButton(
                    onClick = { viewModel.addQuickReminder() },
                    modifier = Modifier.defaultMinSize(minWidth = 48.dp, minHeight = 48.dp)
                ) {
                    Icon(
                        Icons.Default.Add,
                        contentDescription = "Schedule reminder",
                        tint = LifeOsColors.AccentTeal
                    )
                }
            }
            Spacer(modifier = Modifier.height(8.dp))
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Text(
                    "Urgent (bypass quiet hours)",
                    style = MaterialTheme.typography.bodyMedium,
                    color = LifeOsColors.TextSecondary
                )
                Switch(
                    checked = state.isUrgentReminder,
                    onCheckedChange = viewModel::onUrgentChanged,
                    colors = SwitchDefaults.colors(
                        checkedThumbColor = LifeOsColors.TextPrimary,
                        checkedTrackColor = LifeOsColors.AccentTeal
                    )
                )
            }
        }

        items(state.reminders, key = { "rem-${it.id}" }) { reminder ->
            GlassCard(modifier = Modifier.fillMaxWidth(), contentPadding = 12.dp) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = reminder.title,
                            style = MaterialTheme.typography.bodyLarge,
                            color = LifeOsColors.TextPrimary
                        )
                        Spacer(modifier = Modifier.height(4.dp))
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            StatusPill(text = reminder.channel.uppercase(), isActive = true)
                            StatusPill(
                                text = reminder.status,
                                isActive = reminder.status == "sent"
                            )
                        }
                    }
                    if (reminder.status == "pending") {
                        IconButton(
                            onClick = { viewModel.cancelReminder(reminder.id) },
                            modifier = Modifier.defaultMinSize(minWidth = 48.dp, minHeight = 48.dp)
                        ) {
                            Icon(
                                Icons.Default.NotificationsOff,
                                contentDescription = "Cancel reminder",
                                tint = LifeOsColors.TextSecondary
                            )
                        }
                    }
                }
            }
        }

        if (state.errorMessage != null) {
            item {
                Text(
                    text = state.errorMessage.orEmpty(),
                    color = LifeOsColors.ErrorRed,
                    style = MaterialTheme.typography.bodySmall
                )
            }
        }
    }
}
