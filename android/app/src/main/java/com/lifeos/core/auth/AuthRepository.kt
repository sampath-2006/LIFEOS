package com.lifeos.core.auth

import android.os.Build
import com.lifeos.core.network.AuthApi
import com.lifeos.core.network.LoginRequestDto
import com.lifeos.core.network.LogoutRequestDto
import com.lifeos.core.network.RegisterRequestDto
import com.lifeos.core.network.UserProfileDto
import kotlinx.coroutines.flow.StateFlow
import java.util.TimeZone
import javax.inject.Inject
import javax.inject.Singleton

@Singleton
class AuthRepository @Inject constructor(
    private val authApi: AuthApi,
    private val tokenStore: TokenStore,
) {
    val isAuthenticated: StateFlow<Boolean> = tokenStore.isAuthenticated

    suspend fun login(email: String, password: String): Result<UserProfileDto> =
        runCatching {
            val response = authApi.login(
                LoginRequestDto(
                    email = email.trim(),
                    password = password,
                    deviceInfo = "${Build.MANUFACTURER} ${Build.MODEL}",
                ),
            )
            tokenStore.saveTokens(response.tokens.accessToken, response.tokens.refreshToken)
            response.user
        }

    suspend fun register(
        email: String,
        password: String,
        fullName: String,
    ): Result<UserProfileDto> =
        runCatching {
            val response = authApi.register(
                RegisterRequestDto(
                    email = email.trim(),
                    password = password,
                    fullName = fullName.trim(),
                    timezone = TimeZone.getDefault().id,
                ),
            )
            tokenStore.saveTokens(response.tokens.accessToken, response.tokens.refreshToken)
            response.user
        }

    suspend fun fetchProfile(): Result<UserProfileDto> = runCatching { authApi.getMe() }

    suspend fun logout() {
        val refreshToken = tokenStore.getRefreshToken()
        if (!refreshToken.isNullOrBlank()) {
            runCatching { authApi.logout(LogoutRequestDto(refreshToken)) }
        }
        tokenStore.clearTokens()
    }
}
