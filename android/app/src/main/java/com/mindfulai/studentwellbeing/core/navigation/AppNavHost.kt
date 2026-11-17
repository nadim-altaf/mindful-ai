package com.mindfulai.studentwellbeing.core.navigation

import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import com.mindfulai.studentwellbeing.core.datastore.TokenDataStore
import com.mindfulai.studentwellbeing.presentation.auth.LoginScreen
import com.mindfulai.studentwellbeing.presentation.auth.RegisterScreen
import com.mindfulai.studentwellbeing.presentation.consent.ConsentScreen
import com.mindfulai.studentwellbeing.presentation.dashboard.DashboardScreen
import com.mindfulai.studentwellbeing.presentation.guardian.GuardianScreen
import com.mindfulai.studentwellbeing.presentation.main.MainRootScreen
import com.mindfulai.studentwellbeing.presentation.onboarding.OnboardingScreen
import com.mindfulai.studentwellbeing.presentation.splash.SplashScreen

@Composable
fun AppNavHost(
    navController: NavHostController,
    tokenDataStore: TokenDataStore,
    startDestination: String = Screen.Splash.route,
    modifier: Modifier = Modifier
) {
    NavHost(
        navController = navController,
        startDestination = startDestination,
        modifier = modifier
    ) {
        composable(Screen.Splash.route) {
            SplashScreen(
                tokenDataStore = tokenDataStore,
                onNavigateToMain = {
                    navController.navigate(Screen.MainRoot.route) {
                        popUpTo(Screen.Splash.route) { inclusive = true }
                    }
                },
                onNavigateToOnboarding = {
                    navController.navigate(Screen.Onboarding.route) {
                        popUpTo(Screen.Splash.route) { inclusive = true }
                    }
                }
            )
        }

        composable(Screen.Onboarding.route) {
            OnboardingScreen(
                onNavigateToLogin = {
                    navController.navigate(Screen.Login.route)
                },
                onNavigateToRegister = {
                    navController.navigate(Screen.Register.route)
                }
            )
        }

        composable(Screen.Login.route) {
            LoginScreen(
                onLoginSuccess = {
                    navController.navigate(Screen.MainRoot.route) {
                        popUpTo(Screen.Login.route) { inclusive = true }
                    }
                },
                onNavigateToRegister = {
                    navController.navigate(Screen.Register.route)
                }
            )
        }

        composable(Screen.Register.route) {
            RegisterScreen(
                onRegisterSuccess = {
                    navController.navigate(Screen.Consent.route) {
                        popUpTo(Screen.Register.route) { inclusive = true }
                    }
                },
                onNavigateToLogin = {
                    navController.navigate(Screen.Login.route) {
                        popUpTo(Screen.Register.route) { inclusive = true }
                    }
                }
            )
        }

        composable(Screen.Consent.route) {
            ConsentScreen(
                onConsentComplete = {
                    navController.navigate(Screen.MainRoot.route) {
                        popUpTo(Screen.Consent.route) { inclusive = true }
                    }
                }
            )
        }

        composable(Screen.MainRoot.route) {
            MainRootScreen(
                onLogout = {
                    navController.navigate(Screen.Login.route) {
                        popUpTo(Screen.MainRoot.route) { inclusive = true }
                    }
                }
            )
        }

        // Direct legacy routes for guardian controls & dashboard
        composable(Screen.Guardian.route) {
            GuardianScreen(
                onNavigateBack = {
                    navController.popBackStack()
                }
            )
        }

        composable(Screen.Dashboard.route) {
            DashboardScreen(
                onNavigateToGuardian = {
                    navController.navigate(Screen.Guardian.route)
                },
                onLogout = {
                    navController.navigate(Screen.Login.route) {
                        popUpTo(Screen.Dashboard.route) { inclusive = true }
                    }
                }
            )
        }
    }
}
