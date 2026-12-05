package com.lifeos

import android.graphics.Color
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.lifeos.feature.auth.AuthScreen
import com.lifeos.feature.auth.AuthViewModel
import com.lifeos.feature.auth.WelcomeScreen
import com.lifeos.feature.shell.LifeOsShell
import com.lifeos.ui.theme.LifeOsTheme
import dagger.hilt.android.AndroidEntryPoint

@AndroidEntryPoint
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge(
            statusBarStyle = SystemBarStyle.dark(Color.TRANSPARENT),
            navigationBarStyle = SystemBarStyle.dark(Color.TRANSPARENT)
        )
        setContent {
            LifeOsTheme {
                val authViewModel: AuthViewModel = hiltViewModel()
                val isAuthenticated by authViewModel.isAuthenticated.collectAsStateWithLifecycle()
                var showAuthForm by rememberSaveable { mutableStateOf(false) }

                when {
                    isAuthenticated -> LifeOsShell(authViewModel = authViewModel)
                    showAuthForm -> AuthScreen(
                        viewModel = authViewModel,
                        onBackToWelcome = { showAuthForm = false }
                    )
                    else -> WelcomeScreen(
                        onGetStarted = {
                            authViewModel.setRegisterMode(true)
                            showAuthForm = true
                        },
                        onLogin = {
                            authViewModel.setRegisterMode(false)
                            showAuthForm = true
                        }
                    )
                }
            }
        }
    }
}
