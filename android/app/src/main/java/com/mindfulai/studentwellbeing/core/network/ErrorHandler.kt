package com.mindfulai.studentwellbeing.core.network

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import retrofit2.HttpException
import java.io.IOException
import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException

object ErrorHandler {
    private val json = Json { ignoreUnknownKeys = true }

    fun parseError(throwable: Throwable): String {
        return when (throwable) {
            is HttpException -> parseHttpException(throwable)
            is SocketTimeoutException -> "Connection timed out. Please check your network and try again."
            is ConnectException, is UnknownHostException -> "Unable to reach the server. Please verify your connection."
            is IOException -> throwable.message ?: "Network error occurred."
            else -> throwable.message ?: "An unexpected error occurred."
        }
    }

    private fun parseHttpException(exception: HttpException): String {
        val errorBody = exception.response()?.errorBody()?.string()
        if (!errorBody.isNullOrBlank()) {
            try {
                val element = json.parseToJsonElement(errorBody)
                val detail = element.jsonObject["detail"]
                if (detail != null) {
                    // detail can be a string or a list of validation errors
                    if (detail.jsonPrimitive.isString) {
                        return detail.jsonPrimitive.content
                    }
                    return detail.toString()
                }
            } catch (_: Exception) {
                // fallback to HTTP code-based messages
            }
        }

        return when (exception.code()) {
            400 -> "Bad request. Please verify your inputs."
            401 -> "Authentication failed. Please log in again."
            403 -> "Access denied. You do not have permission for this resource."
            404 -> "Requested resource was not found."
            422 -> "Validation error. Please verify input data."
            500 -> "Server error. Please try again later."
            503 -> "Service temporarily unavailable."
            else -> "HTTP error ${exception.code()}: ${exception.message()}"
        }
    }
}
