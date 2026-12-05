package com.lifeos.feature.shell

import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CalendarMonth
import androidx.compose.material.icons.filled.ChatBubbleOutline
import androidx.compose.material.icons.filled.CheckCircleOutline
import androidx.compose.material.icons.filled.Extension
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.navigation.NavDestination.Companion.hierarchy
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import com.lifeos.feature.auth.AuthViewModel
import com.lifeos.feature.calendar.CalendarScreen
import com.lifeos.feature.calendar.CalendarViewModel
import com.lifeos.feature.chat.ChatScreen
import com.lifeos.feature.chat.ChatViewModel
import com.lifeos.feature.integrations.IntegrationsScreen
import com.lifeos.feature.integrations.IntegrationsViewModel
import com.lifeos.feature.settings.SettingsScreen
import com.lifeos.feature.settings.SettingsViewModel
import com.lifeos.feature.tasks.TasksScreen
import com.lifeos.feature.tasks.TasksViewModel
import com.lifeos.ui.theme.LifeOsBackdrop
import com.lifeos.ui.theme.LifeOsColors
import com.lifeos.ui.theme.LifeOsLogoMark

sealed class ShellDestination(val route: String, val label: String, val icon: ImageVector) {
    data object Chat : ShellDestination("chat", "Chat", Icons.Default.ChatBubbleOutline)

    data object Tasks : ShellDestination("tasks", "Tasks", Icons.Default.CheckCircleOutline)

    data object Calendar : ShellDestination("calendar", "Calendar", Icons.Default.CalendarMonth)

    data object Integrations : ShellDestination("integrations", "Connect", Icons.Default.Extension)

    data object Settings : ShellDestination("settings", "Settings", Icons.Default.Settings)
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
    val isAgentEnabled = uiState.currentUser
        ?.agentStates
        ?.firstOrNull { it.agentKey == "personal_assistant" }
        ?.isEnabled ?: true

    LaunchedEffect(Unit) {
        authViewModel.loadProfileIfNeeded()
    }

    LifeOsBackdrop(modifier = modifier) {
        Scaffold(
            containerColor = Color.Transparent,
            topBar = {
                TopAppBar(
                    colors = TopAppBarDefaults.topAppBarColors(
                        containerColor = Color.Transparent,
                        titleContentColor = LifeOsColors.TextPrimary
                    ),
                    title = {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            LifeOsLogoMark(size = 28.dp)
                            Spacer(modifier = Modifier.width(10.dp))
                            Text(
                                text = "LIFEOS",
                                fontWeight = FontWeight.Bold,
                                color = LifeOsColors.TextPrimary
                            )
                        }
                    }
                )
            },
            bottomBar = {
                NavigationBar(
                    containerColor = LifeOsColors.BackgroundDeep.copy(alpha = 0.92f),
                    contentColor = LifeOsColors.TextPrimary
                ) {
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
                            label = {
                                Text(
                                    text = destination.label,
                                    maxLines = 1,
                                    softWrap = false,
                                    overflow = TextOverflow.Ellipsis,
                                    style = MaterialTheme.typography.labelSmall.copy(
                                        letterSpacing = (-0.2).sp
                                    )
                                )
                            },
                            selected = selected,
                            colors = NavigationBarItemDefaults.colors(
                                selectedIconColor = LifeOsColors.AccentTeal,
                                selectedTextColor = LifeOsColors.AccentTeal,
                                unselectedIconColor = LifeOsColors.TextSecondary,
                                unselectedTextColor = LifeOsColors.TextSecondary,
                                indicatorColor = LifeOsColors.AccentTealMuted
                            ),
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
                    ChatScreen(
                        viewModel = chatViewModel,
                        isAgentEnabled = isAgentEnabled
                    )
                }
                composable(ShellDestination.Tasks.route) {
                    val tasksViewModel: TasksViewModel = hiltViewModel()
                    TasksScreen(viewModel = tasksViewModel)
                }
                composable(ShellDestination.Calendar.route) {
                    val calendarViewModel: CalendarViewModel = hiltViewModel()
                    CalendarScreen(viewModel = calendarViewModel)
                }
                composable(ShellDestination.Integrations.route) {
                    val integrationsViewModel: IntegrationsViewModel = hiltViewModel()
                    IntegrationsScreen(
                        user = uiState.currentUser,
                        viewModel = integrationsViewModel,
                        onAgentToggled = authViewModel::setPersonalAssistantEnabled
                    )
                }
                composable(ShellDestination.Settings.route) {
                    val settingsViewModel: SettingsViewModel = hiltViewModel()
                    SettingsScreen(
                        user = uiState.currentUser,
                        viewModel = settingsViewModel,
                        onLogout = authViewModel::logout,
                        onAgentToggled = authViewModel::setPersonalAssistantEnabled
                    )
                }
            }
        }
    }
}
