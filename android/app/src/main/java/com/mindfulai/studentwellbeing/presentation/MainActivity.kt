package com.mindfulai.studentwellbeing.presentation

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.navigation.compose.rememberNavController
import com.mindfulai.studentwellbeing.core.datastore.TokenDataStore
import com.mindfulai.studentwellbeing.core.navigation.AppNavHost
import com.mindfulai.studentwellbeing.presentation.theme.MindfulAiTheme
import dagger.hilt.android.AndroidEntryPoint
import javax.inject.Inject

@AndroidEntryPoint
class MainActivity : ComponentActivity() {

    @Inject
    lateinit var tokenDataStore: TokenDataStore

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MindfulAiTheme {
                val navController = rememberNavController()
                AppNavHost(
                    navController = navController,
                    tokenDataStore = tokenDataStore
                )
            }
        }
    }
}
