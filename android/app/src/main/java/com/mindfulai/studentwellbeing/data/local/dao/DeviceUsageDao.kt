package com.mindfulai.studentwellbeing.data.local.dao

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import com.mindfulai.studentwellbeing.data.local.entity.DeviceUsageEntity
import kotlinx.coroutines.flow.Flow

@Dao
interface DeviceUsageDao {
    @Query("SELECT * FROM device_usage_records ORDER BY capturedAt DESC")
    fun getAllUsage(): Flow<List<DeviceUsageEntity>>

    @Query("SELECT * FROM device_usage_records WHERE isSynced = 0 ORDER BY capturedAt ASC")
    suspend fun getUnsyncedUsage(): List<DeviceUsageEntity>

    @Query("SELECT * FROM device_usage_records WHERE id = :id LIMIT 1")
    suspend fun getUsageById(id: Long): DeviceUsageEntity?

    @Query("SELECT * FROM device_usage_records WHERE idempotencyKey = :key LIMIT 1")
    suspend fun getUsageByIdempotencyKey(key: String): DeviceUsageEntity?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertUsage(usage: DeviceUsageEntity): Long

    @Query("UPDATE device_usage_records SET isSynced = 1 WHERE id = :id")
    suspend fun markAsSynced(id: Long)

    @Query("UPDATE device_usage_records SET idempotencyKey = :key WHERE id = :id AND (idempotencyKey IS NULL OR idempotencyKey = '')")
    suspend fun assignIdempotencyKeyIfMissing(id: Long, key: String)

    @Query("DELETE FROM device_usage_records WHERE capturedAt < :cutoff")
    suspend fun deleteOldRecords(cutoff: String)

    @Query("DELETE FROM device_usage_records")
    suspend fun deleteAll()
}
