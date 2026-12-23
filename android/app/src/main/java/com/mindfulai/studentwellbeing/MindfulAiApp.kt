package com.mindfulai.studentwellbeing

import android.app.Application
import com.mindfulai.studentwellbeing.core.common.AppLogger
import androidx.hilt.work.HiltWorkerFactory
import androidx.work.Configuration
import dagger.hilt.android.HiltAndroidApp
import javax.inject.Inject

@HiltAndroidApp
class MindfulAiApp : Application(), Configuration.Provider {
    @Inject lateinit var workerFactory: HiltWorkerFactory

    override val workManagerConfiguration: Configuration
        get() = Configuration.Builder().setWorkerFactory(workerFactory).build()

    override fun onCreate() {
        super.onCreate()
        AppLogger.i("MindfulAiApp", "MINDFUL AI application initialized.")
    }
}
