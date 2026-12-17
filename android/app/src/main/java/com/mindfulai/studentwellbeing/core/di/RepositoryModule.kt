package com.mindfulai.studentwellbeing.core.di

import com.mindfulai.studentwellbeing.data.repository.AuthRepositoryImpl
import com.mindfulai.studentwellbeing.data.repository.DataDeletionRepositoryImpl
import com.mindfulai.studentwellbeing.data.repository.UsageRepositoryImpl
import com.mindfulai.studentwellbeing.data.repository.WellbeingRepositoryImpl
import com.mindfulai.studentwellbeing.domain.repository.AuthRepository
import com.mindfulai.studentwellbeing.domain.repository.DataDeletionRepository
import com.mindfulai.studentwellbeing.domain.repository.UsageRepository
import com.mindfulai.studentwellbeing.domain.repository.WellbeingRepository
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import javax.inject.Singleton

@Module
@InstallIn(SingletonComponent::class)
abstract class RepositoryModule {

    @Binds
    @Singleton
    abstract fun bindAuthRepository(
        authRepositoryImpl: AuthRepositoryImpl
    ): AuthRepository

    @Binds
    @Singleton
    abstract fun bindUsageRepository(
        usageRepositoryImpl: UsageRepositoryImpl
    ): UsageRepository

    @Binds
    @Singleton
    abstract fun bindWellbeingRepository(
        wellbeingRepositoryImpl: WellbeingRepositoryImpl
    ): WellbeingRepository

    @Binds
    @Singleton
    abstract fun bindDataDeletionRepository(
        dataDeletionRepositoryImpl: DataDeletionRepositoryImpl
    ): DataDeletionRepository
}
