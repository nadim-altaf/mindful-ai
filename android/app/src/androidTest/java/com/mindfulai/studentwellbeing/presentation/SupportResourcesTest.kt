package com.mindfulai.studentwellbeing.presentation

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.mindfulai.studentwellbeing.presentation.profile.SupportResources
import com.mindfulai.studentwellbeing.presentation.theme.MindfulAiTheme
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class SupportResourcesTest {
    @get:Rule
    val composeTestRule = createComposeRule()

    @Test
    fun supportLanguage_canBeChangedVoluntarily() {
        composeTestRule.setContent { MindfulAiTheme { SupportResources() } }
        composeTestRule.onNodeWithText("Human support").assertIsDisplayed()
        composeTestRule.onNodeWithText("Español").performClick()
        composeTestRule.onNodeWithText("Apoyo humano").assertIsDisplayed()
        composeTestRule.onNodeWithText("English").performClick()
        composeTestRule.onNodeWithText("Human support").assertIsDisplayed()
    }
}
