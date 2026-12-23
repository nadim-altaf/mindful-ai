package com.mindfulai.studentwellbeing.data.remote

import com.mindfulai.studentwellbeing.core.di.NetworkModule
import com.mindfulai.studentwellbeing.data.remote.dto.ConsentChoicesRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.ConsentStatusDto
import com.mindfulai.studentwellbeing.data.remote.dto.DeleteMyDataResponseDto
import com.mindfulai.studentwellbeing.data.remote.dto.LoginRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.MobileLogoutRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.MobileRefreshRequestDto
import com.mindfulai.studentwellbeing.data.remote.dto.MobileTokenResponseDto
import com.mindfulai.studentwellbeing.data.remote.dto.RegisterRequestDto
import com.mindfulai.studentwellbeing.data.mapper.toDto
import com.mindfulai.studentwellbeing.domain.model.DeviceUsageSummary
import kotlinx.serialization.encodeToString
import kotlinx.serialization.decodeFromString
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ApiPayloadSerializationTest {
    private val json = NetworkModule.provideJson()

    @Test
    fun authAndConsentRequestsUseTheBackendWireNamesAndPurposeKeys() {
        val login = json.encodeToString(LoginRequestDto("student@example.test", "not-a-real-password"))
        assertEquals(
            """{"email":"student@example.test","password":"not-a-real-password"}""",
            login,
        )

        val register = json.encodeToString(RegisterRequestDto(
            email = "student@example.test",
            password = "not-a-real-password",
            fullName = "Test Student",
        ))
        val registerFields = json.parseToJsonElement(register).jsonObject
        assertEquals(setOf("email", "password", "full_name", "role"), registerFields.keys)
        assertEquals("student", registerFields.getValue("role").jsonPrimitive.content)

        val refresh = json.encodeToString(MobileRefreshRequestDto("opaque-refresh-placeholder"))
        assertEquals("""{"refresh_token":"opaque-refresh-placeholder"}""", refresh)
        val logout = json.encodeToString(MobileLogoutRequestDto("opaque-refresh-placeholder"))
        assertEquals("""{"refresh_token":"opaque-refresh-placeholder"}""", logout)

        val choices = json.encodeToString(ConsentChoicesRequestDto(linkedMapOf(
            "wellbeing_assessments" to true,
            "device_usage" to false,
            "journal_lifestyle" to false,
            "cloud_companion" to false,
        )))
        val purposeMap = json.parseToJsonElement(choices).jsonObject.getValue("purposes").jsonObject
        assertEquals(
            setOf("wellbeing_assessments", "device_usage", "journal_lifestyle", "cloud_companion"),
            purposeMap.keys,
        )
        assertTrue(purposeMap.getValue("wellbeing_assessments").jsonPrimitive.content.toBoolean())
    }

    @Test
    fun usageAggregateSerializesToTheBackendFieldTypesAndIncludesSourceDefault() {
        val usage = DeviceUsageSummary(
            capturedAt = "2026-12-18T12:00:00Z",
            totalMinutes = 60,
            socialMinutes = 20,
            appBreakdown = linkedMapOf("com.example.video" to 20),
        )
        val encoded = json.encodeToString(usage.toDto())
        val body = json.parseToJsonElement(encoded).jsonObject
        assertEquals(setOf("captured_at", "total_minutes", "social_minutes", "app_breakdown", "source", "idempotency_key"), body.keys)
        assertEquals("2026-12-18T12:00:00Z", body.getValue("captured_at").jsonPrimitive.content)
        assertEquals("60", body.getValue("total_minutes").jsonPrimitive.content)
        assertEquals("20", body.getValue("social_minutes").jsonPrimitive.content)
        assertEquals("android_usage_stats", body.getValue("source").jsonPrimitive.content)
        assertEquals(usage.idempotencyKey, body.getValue("idempotency_key").jsonPrimitive.content)
        assertEquals("20", body.getValue("app_breakdown").jsonObject.getValue("com.example.video").jsonPrimitive.content)
    }

    @Test
    fun responsesDecodeBackendSnakeCaseAndDocumentedUnknownFields() {
        val tokens = json.decodeFromString<MobileTokenResponseDto>(
            """{"access_token":"access-placeholder","refresh_token":"refresh-placeholder","token_type":"bearer","role":"student","email":"student@example.test"}"""
        )
        assertEquals("access-placeholder", tokens.accessToken)
        assertEquals("refresh-placeholder", tokens.refreshToken)

        val consent = json.decodeFromString<ConsentStatusDto>(
            """{"purposes":{"wellbeing_assessments":{"granted":true,"explicitly_set":true,"version":"v1","updated_at":"2026-12-18T12:00:00Z","server_extension":1}}}"""
        )
        val assessment = consent.purposes.getValue("wellbeing_assessments")
        assertTrue(assessment.granted)
        assertTrue(assessment.explicitlySet)
        assertEquals("v1", assessment.version)
        assertEquals("2026-12-18T12:00:00Z", assessment.updatedAt)

        val unsetConsent = json.decodeFromString<ConsentStatusDto>(
            """{"purposes":{"device_usage":{"granted":false,"explicitly_set":false,"version":null,"updated_at":null}}}"""
        ).purposes.getValue("device_usage")
        assertEquals(null, unsetConsent.version)
        assertEquals(null, unsetConsent.updatedAt)

        val deletion = json.decodeFromString<DeleteMyDataResponseDto>("""{"deleted":true}""")
        assertTrue(deletion.deleted)
    }
}
