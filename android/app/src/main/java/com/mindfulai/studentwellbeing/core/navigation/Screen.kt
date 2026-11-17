package com.mindfulai.studentwellbeing.core.navigation

sealed class Screen(val route: String) {
    data object Splash : Screen("splash")
    data object Onboarding : Screen("onboarding")
    data object Login : Screen("login")
    data object Register : Screen("register")
    data object Consent : Screen("consent")
    data object MainRoot : Screen("main_root")

    // Sub-screens & detailed routes
    data object Guardian : Screen("guardian")
    data object Dashboard : Screen("dashboard")
    data object Settings : Screen("settings")
}
