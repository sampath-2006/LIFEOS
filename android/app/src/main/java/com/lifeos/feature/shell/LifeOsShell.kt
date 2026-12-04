package com.lifeos.feature.shell

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CalendarMonth
import androidx.compose.material.icons.filled.ChatBubbleOutline
import androidx.compose.material.icons.filled.CheckCircleOutline
import androidx.compose.material.icons.filled.Extension
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.Card
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.navigation.NavDestination.Companion.hierarchy
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import com.lifeos.feature.auth.AuthViewModel
import com.lifeos.feature.chat.ChatScreen
import com.lifeos.feature.chat.ChatViewModel
import com.lifeos.feature.settings.SettingsScreen
import com.lifeos.feature.settings.SettingsViewModel
import com.lifeos.feature.tasks.TasksScreen
import com.lifeos.feature.tasks.TasksViewModel

sealed class ShellDestination(
    val route: String,
    val label: String,
    val icon: ImageVector,
    val summary: String
) {
    data object Chat : ShellDestination(
        route = "chat",
        label = "Chat",
        icon = Icons.Default.ChatBubbleOutline,
        summary = "Conversational Personal Assistant & voice controls."
    )

    data object Tasks : ShellDestination(
        route = "tasks",
        label = "Tasks",
        icon = Icons.Default.CheckCircleOutline,
        summary = "Tasks and reminders management."
    )

    data object Calendar : ShellDestination(
        route = "calendar",
        label = "Calendar",
        icon = Icons.Default.CalendarMonth,
        summary = "Multi-calendar schedule overview & conflict alerts (Phase 3)."
    )

    data object Integrations : ShellDestination(
        route = "integrations",
        label = "Connect",
        icon = Icons.Default.Extension,
        summary = "API Integration Center for Google, Maps, and WhatsApp (Phase 3)."
    )

    data object Settings : ShellDestination(
        route = "settings",
        label = "Settings",
        icon = Icons.Default.Settings,
        summary = "Account profile, Agent 1 toggle, and privacy controls."
    )
}

private val shellDestinations = listOf(
    ShellDestination.Chat,
    ShellDestination.Tasks,
    ShellDestination.Calendar,
    ShellDestination.Integrations,
    ShellDestination.Settings
)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun LifeOsShell(authViewModel: AuthViewModel, modifier: Modifier = Modifier) {
    val navController = rememberNavController()
    val uiState by authViewModel.uiState.collectAsStateWithLifecycle()

    LaunchedEffect(Unit) {
        authViewModel.loadProfileIfNeeded()
    }

    Scaffold(
        modifier = modifier.fillMaxSize(),
        topBar = {
            TopAppBar(
                title = { Text("LIFEOS Personal Assistant") }
            )
        },
        bottomBar = {
            NavigationBar {
                val navBackStackEntry by navController.currentBackStackEntryAsState()
                val currentDestination = navBackStackEntry?.destination
                shellDestinations.forEach { destination ->
                    val selected =
                        currentDestination
                            ?.hierarchy
                            ?.any { it.route == destination.route } == true
                    NavigationBarItem(
                        icon = {
                            Icon(
                                imageVector = destination.icon,
                                contentDescription = destination.label
                            )
                        },
                        label = { Text(destination.label) },
                        selected = selected,
                        onClick = {
                            navController.navigate(destination.route) {
                                popUpTo(navController.graph.findStartDestination().id) {
                                    saveState = true
                                }
                                launchSingleTop = true
                                restoreState = true
                            }
                        }
                    )
                }
            }
        }
    ) { innerPadding ->
        NavHost(
            navController = navController,
            startDestination = ShellDestination.Chat.route,
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
        ) {
            composable(ShellDestination.Chat.route) {
                val chatViewModel: ChatViewModel = hiltViewModel()
                ChatScreen(viewModel = chatViewModel)
            }
            composable(ShellDestination.Tasks.route) {
                val tasksViewModel: TasksViewModel = hiltViewModel()
                TasksScreen(viewModel = tasksViewModel)
            }
            composable(ShellDestination.Calendar.route) {
                ShellPlaceholderScreen(destination = ShellDestination.Calendar)
            }
            composable(ShellDestination.Integrations.route) {
                ShellPlaceholderScreen(destination = ShellDestination.Integrations)
            }
            composable(ShellDestination.Settings.route) {
                val settingsViewModel: SettingsViewModel = hiltViewModel()
                SettingsScreen(
                    user = uiState.currentUser,
                    viewModel = settingsViewModel,
                    onLogout = authViewModel::logout
                )
            }
        }
    }
}

@Composable
private fun ShellPlaceholderScreen(destination: ShellDestination) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(20.dp),
        verticalArrangement = Arrangement.Top
    ) {
        Card(modifier = Modifier.fillMaxWidth()) {
            Column(modifier = Modifier.padding(16.dp)) {
                Text(
                    text = destination.label,
                    style = MaterialTheme.typography.titleLarge
                )
                Spacer(modifier = Modifier.height(8.dp))
                Text(
                    text = destination.summary,
                    style = MaterialTheme.typography.bodyMedium
                )
            }
        }
    }
}
