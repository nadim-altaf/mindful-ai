package com.mindfulai.studentwellbeing.core.di

import android.content.Context
import androidx.room.Room
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase
import com.mindfulai.studentwellbeing.core.database.AppDatabase
import com.mindfulai.studentwellbeing.data.local.dao.DeviceUsageDao
import com.mindfulai.studentwellbeing.data.local.dao.RecommendationDao
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.android.qualifiers.ApplicationContext
import dagger.hilt.components.SingletonComponent
import javax.inject.Singleton

@Module
@InstallIn(SingletonComponent::class)
object DatabaseModule {
    private val MIGRATION_1_2 = object : Migration(1, 2) {
        override fun migrate(database: SupportSQLiteDatabase) {
            database.execSQL("ALTER TABLE device_usage_records ADD COLUMN cloudConsentGeneration INTEGER")
        }
    }
    private val MIGRATION_2_3 = object : Migration(2, 3) {
        override fun migrate(database: SupportSQLiteDatabase) {
            database.execSQL("ALTER TABLE device_usage_records ADD COLUMN idempotencyKey TEXT")
        }
    }

    @Provides
    @Singleton
    fun provideAppDatabase(
        @ApplicationContext context: Context
    ): AppDatabase {
        return Room.databaseBuilder(
            context,
            AppDatabase::class.java,
            "mindful_student_wellbeing.db"
        )
            .addMigrations(MIGRATION_1_2)
            .addMigrations(MIGRATION_2_3)
            .build()
    }

    @Provides
    fun provideDeviceUsageDao(database: AppDatabase): DeviceUsageDao {
        return database.deviceUsageDao()
    }

    @Provides
    fun provideRecommendationDao(database: AppDatabase): RecommendationDao {
        return database.recommendationDao()
    }
}
