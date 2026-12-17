package com.mindfulai.studentwellbeing.presentation.main

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Scaffold
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import com.mindfulai.studentwellbeing.presentation.common.BottomNavTab
import com.mindfulai.studentwellbeing.presentation.common.MindfulBottomNavBar
import com.mindfulai.studentwellbeing.presentation.companion.CompanionScreen
import com.mindfulai.studentwellbeing.presentation.focus.FocusScreen
import com.mindfulai.studentwellbeing.presentation.featureavailability.usageInsightsDestination
import com.mindfulai.studentwellbeing.presentation.home.HomeScreen
import com.mindfulai.studentwellbeing.presentation.insights.InsightsScreen
import com.mindfulai.studentwellbeing.presentation.profile.ProfileScreen

@Composable
fun MainRootScreen(
    onLogout: () -> Unit,
    onRequestConsent: () -> Unit
) {
    var selectedTab by rememberSaveable { mutableStateOf(BottomNavTab.HOME) }

    Scaffold(
        bottomBar = {
            MindfulBottomNavBar(
                currentRoute = selectedTab.route,
                onTabSelected = { selectedTab = it }
            )
        }
    ) { padding ->
        Box(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
        ) {
            when (selectedTab) {
                BottomNavTab.HOME -> {
                    HomeScreen(
                        onNavigateToFocus = { selectedTab = BottomNavTab.FOCUS },
                        onNavigateToInsights = { selectedTab = usageInsightsDestination() },
                        onNavigateToCompanion = { selectedTab = BottomNavTab.COMPANION }
                    )
                }
                BottomNavTab.INSIGHTS -> {
                    InsightsScreen()
                }
                BottomNavTab.FOCUS -> {
                    FocusScreen()
                }
                BottomNavTab.COMPANION -> {
                    CompanionScreen()
                }
                BottomNavTab.PROFILE -> {
                    ProfileScreen(
                        onLogout = onLogout,
                        onRequestConsent = onRequestConsent
                    )
                }
            }
        }
    }
}
