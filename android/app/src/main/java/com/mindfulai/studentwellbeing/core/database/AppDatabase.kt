package com.mindfulai.studentwellbeing.core.database

import androidx.room.Database
import androidx.room.RoomDatabase
import androidx.room.TypeConverters
import com.mindfulai.studentwellbeing.data.local.dao.DeviceUsageDao
import com.mindfulai.studentwellbeing.data.local.dao.RecommendationDao
import com.mindfulai.studentwellbeing.data.local.entity.DeviceUsageEntity
import com.mindfulai.studentwellbeing.data.local.entity.RecommendationEntity

@Database(
    entities = [
        DeviceUsageEntity::class,
        RecommendationEntity::class
    ],
    version = 1,
    exportSchema = false
)
@TypeConverters(Converters::class)
abstract class AppDatabase : RoomDatabase() {
    abstract fun deviceUsageDao(): DeviceUsageDao
    abstract fun recommendationDao(): RecommendationDao
}
