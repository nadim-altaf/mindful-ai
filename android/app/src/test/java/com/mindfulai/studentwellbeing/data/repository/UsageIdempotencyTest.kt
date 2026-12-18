package com.mindfulai.studentwellbeing.data.repository

import com.mindfulai.studentwellbeing.data.mapper.toDomain
import com.mindfulai.studentwellbeing.data.mapper.toDto
import com.mindfulai.studentwellbeing.data.mapper.toEntity
import com.mindfulai.studentwellbeing.domain.model.DeviceUsageSummary
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class UsageIdempotencyTest {
    @Test
    fun stableRecordKeySurvivesRoomAndRequestMapping() {
        val key = "0a51b174-e0d2-49db-8ce6-9c4c06cd8df9"
        val record = DeviceUsageSummary(
            capturedAt = "2026-12-18T12:00:00Z",
            totalMinutes = 45,
            socialMinutes = 20,
            appBreakdown = mapOf("com.example.video" to 20),
            idempotencyKey = key
        )

        val entity = record.toEntity()
        val restored = entity.toDomain()
        val request = Json.encodeToString(restored.toDto())

        assertEquals(key, entity.idempotencyKey)
        assertEquals(key, restored.idempotencyKey)
        assertTrue(request.contains("\"idempotency_key\":\"$key\""))
    }

    @Test
    fun independentlyCreatedLogicalRecordsReceiveDifferentKeys() {
        val first = DeviceUsageSummary(capturedAt = "2026-12-18T12:00:00Z", totalMinutes = 10, socialMinutes = 2, appBreakdown = emptyMap())
        val second = DeviceUsageSummary(capturedAt = "2026-12-18T12:00:00Z", totalMinutes = 10, socialMinutes = 2, appBreakdown = emptyMap())
        assertNotEquals(first.idempotencyKey, second.idempotencyKey)
    }
}
