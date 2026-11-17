package com.mindfulai.studentwellbeing.core.di

import android.content.Context
import androidx.room.Room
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
            .fallbackToDestructiveMigration()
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
