package com.lifeos.feature.settings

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
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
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
import com.lifeos.core.network.UserProfileDto
import com.lifeos.ui.theme.GlassCard
import com.lifeos.ui.theme.LifeOsColors

@Composable
fun SettingsScreen(
    user: UserProfileDto?,
    viewModel: SettingsViewModel,
    onLogout: () -> Unit,
    modifier: Modifier = Modifier,
    onAgentToggled: (Boolean) -> Unit = {}
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    LaunchedEffect(user) {
        val paState = user?.agentStates?.firstOrNull { it.agentKey == "personal_assistant" }
        if (paState != null) {
            viewModel.syncInitialState(paState.isEnabled)
        }
    }

    Column(
        modifier = modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        GlassCard(modifier = Modifier.fillMaxWidth()) {
            Text(
                text = "Account",
                style = MaterialTheme.typography.titleLarge,
                fontWeight = FontWeight.Bold,
                color = LifeOsColors.TextPrimary
            )
            Spacer(modifier = Modifier.height(8.dp))
            Text(
                text = user?.fullName ?: "Signed-in user",
                style = MaterialTheme.typography.bodyLarge,
                color = LifeOsColors.TextPrimary
            )
            Text(
                text = user?.email.orEmpty(),
                style = MaterialTheme.typography.bodyMedium,
                color = LifeOsColors.TextSecondary
            )
            Spacer(modifier = Modifier.height(4.dp))
            Text(
                text = "Timezone: ${user?.timezone ?: "UTC"}",
                style = MaterialTheme.typography.bodySmall,
                color = LifeOsColors.TextSecondary
            )
        }

        GlassCard(modifier = Modifier.fillMaxWidth()) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = "Personal Assistant (Agent 1)",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold,
                        color = LifeOsColors.TextPrimary
                    )
                    Text(
                        text = "Allow Agent 1 to process requests and deliver reminders.",
                        style = MaterialTheme.typography.bodySmall,
                        color = LifeOsColors.TextSecondary
                    )
                }
                Switch(
                    checked = state.isAgentEnabled,
                    enabled = !state.isSaving,
                    onCheckedChange = { enabled ->
                        viewModel.toggleAgent(enabled, onAgentToggled)
                    },
                    colors = SwitchDefaults.colors(
                        checkedThumbColor = LifeOsColors.TextPrimary,
                        checkedTrackColor = LifeOsColors.AccentTeal
                    )
                )
            }
            if (state.statusMessage != null) {
                Spacer(modifier = Modifier.height(8.dp))
                Text(
                    text = state.statusMessage.orEmpty(),
                    style = MaterialTheme.typography.bodySmall,
                    color = LifeOsColors.AccentTeal
                )
            }
        }

        OutlinedButton(
            onClick = onLogout,
            border = BorderStroke(1.dp, LifeOsColors.BorderGlass),
            shape = RoundedCornerShape(50),
            modifier = Modifier
                .fillMaxWidth()
                .defaultMinSize(minHeight = 52.dp)
        ) {
            Text("Sign Out", color = LifeOsColors.TextPrimary)
        }
    }
}
