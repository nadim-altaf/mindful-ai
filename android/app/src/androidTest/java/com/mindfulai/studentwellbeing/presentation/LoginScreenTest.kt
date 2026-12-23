package com.mindfulai.studentwellbeing.presentation

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertCountEquals
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithText
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.mindfulai.studentwellbeing.presentation.auth.LoginUiState
import com.mindfulai.studentwellbeing.presentation.auth.LoginScreenContent
import com.mindfulai.studentwellbeing.presentation.theme.MindfulAiTheme
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class LoginScreenTest {

    @get:Rule
    val composeTestRule = createComposeRule()

    @Test
    fun loginScreen_displaysKeyPortalElements() {
        composeTestRule.setContent {
            MindfulAiTheme {
                LoginScreenContent(
                    state = LoginUiState(),
                    onNavigateToRegister = {},
                    onEmailChanged = {},
                    onPasswordChanged = {},
                    onForgotPassword = {},
                    onDismissForgotPassword = {},
                    onForgotPasswordEmailChanged = {},
                    onResetTokenChanged = {},
                    onResetPasswordChanged = {},
                    onSubmitPasswordReset = {},
                    onConfirmPasswordReset = {},
                    onLogin = {}
                )
            }
        }

        composeTestRule.onNodeWithText("Student Portal Login").assertIsDisplayed()
        composeTestRule.onNodeWithText("Campus Email").assertIsDisplayed()
        composeTestRule.onNodeWithText("Password").assertIsDisplayed()
        val signInControls = composeTestRule.onAllNodesWithText("Sign In")
        signInControls.assertCountEquals(2)
        signInControls[0].assertIsDisplayed()
        signInControls[1].assertIsDisplayed()
    }
}
