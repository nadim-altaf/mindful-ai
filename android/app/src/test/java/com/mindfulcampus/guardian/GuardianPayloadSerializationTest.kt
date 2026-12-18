package com.mindfulcampus.guardian

import kotlinx.serialization.decodeFromString
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class GuardianPayloadSerializationTest {
    private val json = guardianApiJson()

    @Test
    fun guardianUsagePayloadUsesTheActualRetrofitJsonConfiguration() {
        val snapshot = UsageSnapshot(
            dayStartMillis = 0L,
            totalMinutes = 60L,
            socialMinutes = 20L,
            apps = listOf(AppUsage("com.example.video", "Example", 20L, UsageCategory.VIDEO)),
        )
        val payload = snapshot.toPayload()
        val encoded = json.encodeToString(payload)
        val body = json.parseToJsonElement(encoded).jsonObject
        // This client omits the default `source`; FastAPI supplies the same
        // android_usage_stats default when that optional field is absent.
        assertEquals(setOf("captured_at", "total_minutes", "social_minutes", "app_breakdown"), body.keys)
        assertEquals("android_usage_stats", payload.source)
        assertTrue(java.time.Instant.parse(payload.captured_at).isBefore(java.time.Instant.now().plusSeconds(1)))
        assertEquals("60", body.getValue("total_minutes").jsonPrimitive.content)
        assertEquals("20", body.getValue("app_breakdown").jsonObject.getValue("com.example.video").jsonPrimitive.content)
    }

    @Test
    fun guardianResponsesAcceptBackendExtensionsAndPurposeStatusShape() {
        val mobile = json.decodeFromString<MobileTokenResponse>(
            """{"access_token":"access-placeholder","refresh_token":"refresh-placeholder","token_type":"bearer","role":"student","email":"student@example.test"}"""
        )
        assertEquals("access-placeholder", mobile.access_token)

        val consent = json.decodeFromString<ConsentStatusResponse>(
            """{"purposes":{"device_usage":{"granted":true,"explicitly_set":true,"version":"v1","updated_at":"2026-12-18T12:00:00Z"}}}"""
        )
        assertTrue(consent.purposes.getValue("device_usage").granted)
    }
}
