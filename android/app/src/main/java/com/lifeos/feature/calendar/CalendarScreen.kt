package com.lifeos.feature.calendar

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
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
import com.lifeos.ui.theme.LifeOsColors
import com.lifeos.ui.theme.StatusPill

@Composable
fun CalendarScreen(viewModel: CalendarViewModel, modifier: Modifier = Modifier) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    LaunchedEffect(Unit) {
        viewModel.loadCalendar(syncLive = false)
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
                    text = "Calendar",
                    style = MaterialTheme.typography.titleLarge,
                    fontWeight = FontWeight.Bold,
                    color = LifeOsColors.TextPrimary
                )
                IconButton(
                    onClick = { viewModel.loadCalendar(syncLive = true) },
                    enabled = !state.isLoading,
                    modifier = Modifier.defaultMinSize(minWidth = 48.dp, minHeight = 48.dp)
                ) {
                    if (state.isLoading) {
                        CircularProgressIndicator(
                            modifier = Modifier.height(20.dp),
                            strokeWidth = 2.dp,
                            color = LifeOsColors.AccentTeal
                        )
                    } else {
                        Icon(
                            imageVector = Icons.Default.Refresh,
                            contentDescription = "Sync calendar",
                            tint = LifeOsColors.AccentTeal
                        )
                    }
                }
            }
        }

        if (state.calendars.isNotEmpty()) {
            item {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .horizontalScroll(rememberScrollState()),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    state.calendars.forEach { cal ->
                        Surface(
                            onClick = { viewModel.toggleCalendarSelection(cal.calendarId) },
                            shape = RoundedCornerShape(50),
                            color = if (cal.selected) {
                                LifeOsColors.AccentTealMuted
                            } else {
                                LifeOsColors.SurfaceGlass
                            },
                            border = BorderStroke(
                                1.dp,
                                if (cal.selected) {
                                    LifeOsColors.AccentTeal
                                } else {
                                    LifeOsColors.BorderGlass
                                }
                            )
                        ) {
                            Text(
                                text = cal.summary,
                                color = if (cal.selected) {
                                    LifeOsColors.AccentTeal
                                } else {
                                    LifeOsColors.TextSecondary
                                },
                                style = MaterialTheme.typography.labelMedium,
                                modifier = Modifier.padding(horizontal = 14.dp, vertical = 8.dp)
                            )
                        }
                    }
                }
            }
        }

        if (state.events.isEmpty() && !state.isLoading) {
            item {
                GlassCard(modifier = Modifier.fillMaxWidth()) {
                    Text(
                        text = "No synced events yet. Connect your Google account in the Connect " +
                            "tab and tap Refresh to sync.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = LifeOsColors.TextSecondary
                    )
                }
            }
        }

        items(state.events, key = { it.id }) { event ->
            GlassCard(modifier = Modifier.fillMaxWidth(), contentPadding = 14.dp) {
                Text(
                    text = event.title,
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold,
                    color = LifeOsColors.TextPrimary
                )
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    text = "${event.startAt} -> ${event.endAt}",
                    style = MaterialTheme.typography.bodySmall,
                    color = LifeOsColors.TextSecondary
                )
                if (!event.location.isNullOrBlank()) {
                    Spacer(modifier = Modifier.height(4.dp))
                    Text(
                        text = event.location,
                        style = MaterialTheme.typography.bodySmall,
                        color = LifeOsColors.TextSecondary
                    )
                }
                Spacer(modifier = Modifier.height(8.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    StatusPill(text = event.providerCalendarId, isActive = true)
                    StatusPill(text = event.syncState, isActive = event.syncState == "synced")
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
