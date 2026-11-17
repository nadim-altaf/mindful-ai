package com.mindfulai.studentwellbeing.core.network

import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import retrofit2.HttpException
import retrofit2.Response
import java.net.SocketTimeoutException
import java.net.UnknownHostException

class ErrorHandlerTest {

    @Test
    fun parseError_timeoutException_returnsFriendlyMessage() {
        val exception = SocketTimeoutException("Read timed out")
        val message = ErrorHandler.parseError(exception)
        assertEquals("Connection timed out. Please check your network and try again.", message)
    }

    @Test
    fun parseError_unknownHostException_returnsConnectivityMessage() {
        val exception = UnknownHostException("api.mindfulai.edu")
        val message = ErrorHandler.parseError(exception)
        assertEquals("Unable to reach the server. Please verify your connection.", message)
    }

    @Test
    fun parseError_http401WithFastApiDetail_returnsDetailMessage() {
        val errorJson = """{"detail": "Incorrect email or password"}"""
        val response = Response.error<Unit>(
            401,
            errorJson.toResponseBody("application/json".toMediaTypeOrNull())
        )
        val exception = HttpException(response)
        val message = ErrorHandler.parseError(exception)
        assertEquals("Incorrect email or password", message)
    }

    @Test
    fun parseError_http500WithoutBody_returnsServerErrorFallback() {
        val response = Response.error<Unit>(
            500,
            "".toResponseBody("text/plain".toMediaTypeOrNull())
        )
        val exception = HttpException(response)
        val message = ErrorHandler.parseError(exception)
        assertEquals("Server error. Please try again later.", message)
    }

    @Test
    fun parseError_http403_returnsAccessDeniedFallback() {
        val response = Response.error<Unit>(
            403,
            "".toResponseBody("application/json".toMediaTypeOrNull())
        )
        val exception = HttpException(response)
        val message = ErrorHandler.parseError(exception)
        assertEquals("Access denied. You do not have permission for this resource.", message)
    }
}
