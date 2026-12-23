package com.mindfulai.studentwellbeing.core.common

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test

class AppLoggerTest {
    @Test
    fun exceptionDetailsAreExcludedFromLogMessages() {
        val message = AndroidLoggerEngine().safeMessage(
            "Request failed",
            IllegalArgumentException("synthetic-private-response")
        )
        assertEquals("Request failed (IllegalArgumentException)", message)
        assertFalse(message.contains("synthetic-private-response"))
    }

    @Test
    fun messagesWithoutExceptionsRemainUseful() {
        assertEquals("Sync completed", AndroidLoggerEngine().safeMessage("Sync completed", null))
    }
}
