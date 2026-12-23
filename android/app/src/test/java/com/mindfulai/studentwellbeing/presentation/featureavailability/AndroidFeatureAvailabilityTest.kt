package com.mindfulai.studentwellbeing.presentation.featureavailability

import com.mindfulai.studentwellbeing.presentation.common.BottomNavTab
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class AndroidFeatureAvailabilityTest {
    @Test
    fun onboardingIdentifiesWebOnlySelfReportToolsAndAvoidsClinicalClaims() {
        val copy = AndroidFeatureCopy.ONBOARDING_WELLBEING.lowercase()

        assertTrue(copy.contains("web dashboard"))
        assertTrue(copy.contains("not in this android app"))
        assertTrue(copy.contains("not diagnoses"))
        assertTrue(copy.contains("ml predictions"))
        assertTrue(AndroidFeatureCopy.ONBOARDING_COMPANION.contains("separate Cloud AI Companion consent"))
    }

    @Test
    fun insightsDescribesDeviceUsageAndLabelsQuestionnairesAndJournalWebOnly() {
        val copy = listOf(
            AndroidFeatureCopy.INSIGHTS_DESCRIPTION,
            AndroidFeatureCopy.WEB_TOOLS_TITLE,
            AndroidFeatureCopy.WEB_TOOLS_DESCRIPTION,
            AndroidFeatureCopy.WEB_ONLY_BADGE
        ).joinToString(" ").lowercase()

        assertTrue(copy.contains("foreground app and category usage"))
        assertTrue(copy.contains("web dashboard"))
        assertTrue(copy.contains("web only"))
        assertTrue(copy.contains("phq-9"))
        assertTrue(copy.contains("gad-7"))
        assertTrue(copy.contains("mood journal"))
        assertTrue(copy.contains("not diagnoses"))
        assertFalse(copy.contains("verified wellness patterns"))
    }

    @Test
    fun emptyStatesDoNotPromiseAndroidAssessmentOrJournalWorkflows() {
        val copy = listOf(
            AndroidFeatureCopy.HOME_RECOMMENDATIONS_EMPTY,
            AndroidFeatureCopy.DASHBOARD_RECOMMENDATIONS_EMPTY
        ).joinToString(" ").lowercase()

        assertFalse(copy.contains("complete an assessment"))
        assertFalse(copy.contains("journal"))
        assertFalse(copy.contains("log study sessions"))
    }

    @Test
    fun usageInsightsShortcutStillOpensExistingInsightsTab() {
        assertEquals(BottomNavTab.INSIGHTS, usageInsightsDestination())
    }
}
