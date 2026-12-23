package com.mindfulai.studentwellbeing.presentation

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.mindfulai.studentwellbeing.presentation.profile.DataDeletionConfirmationDialog
import com.mindfulai.studentwellbeing.presentation.theme.MindfulAiTheme
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class DataDeletionConfirmationTest {
    @get:Rule
    val composeTestRule = createComposeRule()

    @Test
    fun serverFailureIsVisibleInDialogAndCanBeRetried() {
        var attempts by mutableStateOf(0)
        composeTestRule.setContent {
            MindfulAiTheme {
                DataDeletionConfirmationDialog(
                    isDeletingData = false,
                    error = if (attempts > 0) "The server did not confirm deletion. Retry when ready." else null,
                    onDismiss = {},
                    onConfirm = { attempts++ }
                )
            }
        }

        composeTestRule.onNodeWithText("Permanently delete").performClick()
        composeTestRule.onNodeWithText("The server did not confirm deletion. Retry when ready.").assertIsDisplayed()
        composeTestRule.onNodeWithText("Permanently delete").performClick()
        composeTestRule.runOnIdle { assertEquals(2, attempts) }
    }
}
