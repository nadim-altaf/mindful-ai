package com.mindfulai.studentwellbeing.presentation.featureavailability

import com.mindfulai.studentwellbeing.presentation.common.BottomNavTab

/** User-facing descriptions are kept together so Android claims stay aligned with shipped flows. */
object AndroidFeatureCopy {
    const val ONBOARDING_WELLBEING =
        "Optional PHQ-9 and GAD-7 questionnaires, mood journaling, and lifestyle check-ins are available on the web dashboard, not in this Android app. These self-reports are not diagnoses or ML predictions."

    const val ONBOARDING_FOCUS =
        "Set voluntary screen limits and reminders. Guardian features require the Android permissions you choose to grant, and can be turned off at any time."

    const val ONBOARDING_COMPANION =
        "Use the AI Companion for supportive, non-clinical conversations. Cloud messages require an online connection and your separate Cloud AI Companion consent. It is not emergency support."

    const val INSIGHTS_DESCRIPTION =
        "See foreground app and category usage from this device. PHQ-9, GAD-7, mood journal, and lifestyle tools are available on the web dashboard."

    const val WEB_TOOLS_TITLE = "Wellbeing tools on the web"
    const val WEB_TOOLS_DESCRIPTION =
        "The web dashboard provides optional PHQ-9 and GAD-7 self-report questionnaires, mood journal entries, and lifestyle check-ins. These tools are not diagnoses or ML-generated predictions."
    const val WEB_ONLY_BADGE = "Web only"

    const val USAGE_DISCLAIMER =
        "Device usage summaries are informational and do not assess or diagnose mental health."

    const val USAGE_INSIGHTS_ACTION = "Usage insights"
    const val HOME_RECOMMENDATIONS_EMPTY =
        "Recommendations appear here when available for your account. You can review device usage in Usage insights."
    const val DASHBOARD_RECOMMENDATIONS_EMPTY =
        "No recommendations are available right now. You can review device usage in Usage insights."

    const val COMPANION_SUPPORT_NOTE =
        "MINDFUL AI offers supportive, non-clinical wellbeing guidance and is not emergency support. If you need urgent help, contact local emergency services or someone you trust."
}

/** Keeps the home usage shortcut aligned with the existing bottom navigation destination. */
fun usageInsightsDestination(): BottomNavTab = BottomNavTab.INSIGHTS
