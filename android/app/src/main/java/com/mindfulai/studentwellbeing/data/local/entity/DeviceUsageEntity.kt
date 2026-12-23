package com.mindfulai.studentwellbeing.data.local.entity

import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "device_usage_records")
data class DeviceUsageEntity(
    @PrimaryKey(autoGenerate = true)
    val id: Long = 0,
    val capturedAt: String,
    val totalMinutes: Int,
    val socialMinutes: Int,
    val appBreakdown: Map<String, Int>,
    val isSynced: Boolean = false,
    val source: String = "android_usage_stats",
    val cloudConsentGeneration: Long? = null,
    val idempotencyKey: String? = java.util.UUID.randomUUID().toString()
)
