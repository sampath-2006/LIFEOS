package com.lifeos.feature.auth

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Email
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Visibility
import androidx.compose.material.icons.filled.VisibilityOff
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.lifeos.ui.theme.GlassTextField
import com.lifeos.ui.theme.GradientPillButton
import com.lifeos.ui.theme.LifeOsBackdrop
import com.lifeos.ui.theme.LifeOsColors
import com.lifeos.ui.theme.LifeOsLogoMark

@Composable
fun WelcomeScreen(onGetStarted: () -> Unit, onLogin: () -> Unit, modifier: Modifier = Modifier) {
    LifeOsBackdrop(modifier = modifier) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .windowInsetsPadding(WindowInsets.safeDrawing)
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 28.dp, vertical = 24.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.SpaceBetween
        ) {
            Spacer(modifier = Modifier.height(24.dp))
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                LifeOsLogoMark(size = 112.dp)
                Spacer(modifier = Modifier.height(24.dp))
                Text(
                    text = "LIFEOS",
                    style = MaterialTheme.typography.displaySmall,
                    fontWeight = FontWeight.Bold,
                    color = LifeOsColors.TextPrimary
                )
                Spacer(modifier = Modifier.height(8.dp))
                Text(
                    text = "Your Life, Organized.",
                    style = MaterialTheme.typography.titleMedium,
                    color = LifeOsColors.TextSecondary
                )
            }
            Column(
                modifier = Modifier.fillMaxWidth(),
                horizontalAlignment = Alignment.CenterHorizontally
            ) {
                GradientPillButton(
                    text = "Get Started",
                    onClick = onGetStarted
                )
                Spacer(modifier = Modifier.height(12.dp))
                TextButton(
                    onClick = onLogin,
                    modifier = Modifier.defaultMinSize(minHeight = 48.dp)
                ) {
                    Text(
                        text = "Log In",
                        color = LifeOsColors.TextSecondary,
                        style = MaterialTheme.typography.titleMedium
                    )
                }
            }
        }
    }
}

@Composable
fun AuthScreen(
    viewModel: AuthViewModel,
    onBackToWelcome: () -> Unit,
    modifier: Modifier = Modifier
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    var passwordVisible by remember { mutableStateOf(false) }

    LifeOsBackdrop(modifier = modifier) {
        Scaffold(
            containerColor = Color.Transparent
        ) { innerPadding ->
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(innerPadding)
                    .padding(horizontal = 24.dp, vertical = 16.dp)
                    .verticalScroll(rememberScrollState()),
                horizontalAlignment = Alignment.CenterHorizontally
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.Start
                ) {
                    IconButton(
                        onClick = onBackToWelcome,
                        modifier = Modifier.defaultMinSize(minWidth = 48.dp, minHeight = 48.dp)
                    ) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Filled.ArrowBack,
                            contentDescription = "Back",
                            tint = LifeOsColors.TextPrimary
                        )
                    }
                }

                Spacer(modifier = Modifier.height(12.dp))
                LifeOsLogoMark(size = 56.dp)
                Spacer(modifier = Modifier.height(16.dp))

                Text(
                    text = if (state.isRegisterMode) "Create Account" else "Welcome Back",
                    style = MaterialTheme.typography.headlineMedium,
                    fontWeight = FontWeight.Bold,
                    color = LifeOsColors.TextPrimary,
                    modifier = Modifier.semantics { heading() }
                )
                Spacer(modifier = Modifier.height(6.dp))
                Text(
                    text = if (state.isRegisterMode) {
                        "Set up your LIFEOS Personal Assistant"
                    } else {
                        "Log in to your LIFEOS"
                    },
                    style = MaterialTheme.typography.bodyLarge,
                    color = LifeOsColors.TextSecondary
                )
                Spacer(modifier = Modifier.height(28.dp))

                if (state.isRegisterMode) {
                    GlassTextField(
                        value = state.fullName,
                        onValueChange = viewModel::onFullNameChanged,
                        label = "Full Name",
                        leadingIcon = {
                            Icon(
                                Icons.Default.Person,
                                contentDescription = null,
                                tint = LifeOsColors.TextSecondary
                            )
                        }
                    )
                    Spacer(modifier = Modifier.height(14.dp))
                }

                GlassTextField(
                    value = state.email,
                    onValueChange = viewModel::onEmailChanged,
                    label = "Email",
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email),
                    leadingIcon = {
                        Icon(
                            Icons.Default.Email,
                            contentDescription = null,
                            tint = LifeOsColors.TextSecondary
                        )
                    }
                )
                Spacer(modifier = Modifier.height(14.dp))

                GlassTextField(
                    value = state.password,
                    onValueChange = viewModel::onPasswordChanged,
                    label = "Password",
                    visualTransformation = if (passwordVisible) {
                        VisualTransformation.None
                    } else {
                        PasswordVisualTransformation()
                    },
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
                    leadingIcon = {
                        Icon(
                            Icons.Default.Lock,
                            contentDescription = null,
                            tint = LifeOsColors.TextSecondary
                        )
                    },
                    trailingIcon = {
                        IconButton(onClick = { passwordVisible = !passwordVisible }) {
                            Icon(
                                imageVector = if (passwordVisible) {
                                    Icons.Default.Visibility
                                } else {
                                    Icons.Default.VisibilityOff
                                },
                                contentDescription = if (passwordVisible) {
                                    "Hide password"
                                } else {
                                    "Show password"
                                },
                                tint = LifeOsColors.TextSecondary
                            )
                        }
                    }
                )

                if (state.errorMessage != null) {
                    Spacer(modifier = Modifier.height(14.dp))
                    Text(
                        text = state.errorMessage.orEmpty(),
                        color = LifeOsColors.ErrorRed,
                        style = MaterialTheme.typography.bodyMedium
                    )
                }

                Spacer(modifier = Modifier.height(24.dp))

                GradientPillButton(
                    text = if (state.isRegisterMode) "Sign Up" else "Log In",
                    onClick = viewModel::submit,
                    isLoading = state.isLoading
                )

                Spacer(modifier = Modifier.height(20.dp))

                TextButton(
                    onClick = viewModel::toggleMode,
                    modifier = Modifier.defaultMinSize(minHeight = 48.dp)
                ) {
                    Text(
                        text = if (state.isRegisterMode) {
                            "Already have an account? Log In"
                        } else {
                            "Don't have an account? Sign Up"
                        },
                        color = LifeOsColors.AccentTeal
                    )
                }
            }
        }
    }
}
