package com.mindfulai.studentwellbeing

import android.app.Application
import com.mindfulai.studentwellbeing.core.common.AppLogger
import dagger.hilt.android.HiltAndroidApp

@HiltAndroidApp
class MindfulAiApp : Application() {
    override fun onCreate() {
        super.onCreate()
        AppLogger.i("MindfulAiApp", "MINDFUL AI application initialized.")
    }
}
