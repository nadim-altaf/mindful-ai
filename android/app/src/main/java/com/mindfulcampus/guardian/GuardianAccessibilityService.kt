package com.mindfulcampus.guardian

import android.accessibilityservice.AccessibilityService
import android.graphics.Color
import android.view.Gravity
import android.view.WindowManager
import android.view.accessibility.AccessibilityEvent
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView

class GuardianAccessibilityService : AccessibilityService() {
    private var overlay: LinearLayout? = null

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        val packageName = event?.packageName?.toString() ?: return
        if (packageName == this.packageName) return
        val mode = GuardianPreferences.mode(this)
        val strictMode = GuardianPreferences.strictMode(this)
        val selected = GuardianPreferences.blockedPackages(this).contains(packageName)
        if (!GuardianPreferences.shouldQueryUsageForEnforcement(
                mode = mode,
                strictMode = strictMode,
                packageIsSelected = selected,
                hasUsageAccess = GuardianPreferences.hasUsageAccess(this),
                deletionPending = GuardianPreferences.isDataDeletionPending(this)
            )) {
            removeOverlay()
            return
        }
        val overLimit = UsageStatsRepository(this).today().apps
            .firstOrNull { it.packageName == packageName }?.minutes.orZero() >=
            GuardianPreferences.limit(this, packageName)
        if (overLimit) {
            showOverlay(packageName)
        } else {
            removeOverlay()
        }
    }

    override fun onInterrupt() = removeOverlay()

    override fun onDestroy() {
        removeOverlay()
        super.onDestroy()
    }

    private fun showOverlay(packageName: String) {
        if (overlay != null) return
        val layout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            setPadding(48, 48, 48, 48)
            setBackgroundColor(Color.rgb(241, 248, 247))
        }
        layout.addView(TextView(this).apply {
            text = "Your voluntary ${GuardianPreferences.mode(this@GuardianAccessibilityService).name.lowercase()} limit has been reached."
            textSize = 22f
            setTextColor(Color.rgb(15, 72, 67))
        })
        layout.addView(TextView(this).apply {
            text = "Take a short break, or return to the app if you change your settings."
            textSize = 16f
            setPadding(0, 24, 0, 24)
        })
        layout.addView(Button(this).apply {
            text = "Return to home"
            setOnClickListener {
                removeOverlay()
                performGlobalAction(GLOBAL_ACTION_HOME)
            }
        })
        overlay = layout
        getSystemService(WindowManager::class.java).addView(
            layout,
            WindowManager.LayoutParams(
                -1, -1,
                WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE,
                -3
            )
        )
    }

    private fun removeOverlay() {
        overlay?.let {
            runCatching { getSystemService(WindowManager::class.java).removeView(it) }
        }
        overlay = null
    }

    private fun Long?.orZero(): Long = this ?: 0L
}
