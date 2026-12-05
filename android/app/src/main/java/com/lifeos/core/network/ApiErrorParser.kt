package com.lifeos.core.network

import java.io.IOException
import org.json.JSONArray
import org.json.JSONObject
import retrofit2.HttpException

/**
 * Extracts a concise user-facing error message from Retrofit/OkHttp exceptions.
 */
internal fun Throwable.toUserMessage(fallback: String): String {
    if (this is IOException) {
        return "Cannot reach server. Check your connection and try again."
    }
    if (this is HttpException) {
        val rawBody = runCatching { response()?.errorBody()?.string() }.getOrNull()
        val parsed = parseFastApiDetail(rawBody)
        if (!parsed.isNullOrBlank()) {
            return parsed
        }
        return when (code()) {
            401 -> "Invalid credentials or expired session."
            403 -> "Action not permitted for your account."
            404 -> "Requested item was not found."
            409 -> "This record already exists."
            422 -> "Please check your input and try again."
            429 -> "Too many requests. Please wait a moment and try again."
            in 500..599 -> "Server error. Please try again shortly."
            else -> fallback
        }
    }
    return message?.takeIf { it.isNotBlank() } ?: fallback
}

internal fun parseFastApiDetail(rawBody: String?): String? {
    if (rawBody.isNullOrBlank()) return null
    return runCatching {
        val root = JSONObject(rawBody)
        val detail = root.opt("detail") ?: return null
        when (detail) {
            is String -> detail.trim().takeIf { it.isNotEmpty() }
            is JSONArray -> {
                val first = detail.optJSONObject(0)
                first?.optString("msg")?.trim()?.takeIf { it.isNotEmpty() }
            }
            else -> null
        }
    }.getOrNull()
}
