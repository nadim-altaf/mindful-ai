package com.mindfulcampus.guardian

import android.content.Context
import android.content.ComponentName
import android.app.AppOpsManager
import android.os.Process
import android.provider.Settings
import androidx.work.ExistingPeriodicWorkPolicy

object GuardianPreferences {
    private const val FILE = "guardian_controls"
    private const val BLOCKED = "blocked_packages"
    private const val ACTIVE_MODE = "active_mode"
    private const val STRICT = "strict_mode"
    private const val DELETION_PENDING = "data_deletion_pending"
    private const val LIMIT_PREFIX = "limit_"

    fun setBlockedPackages(context: Context, packages: Set<String>) {
        context.getSharedPreferences(FILE, Context.MODE_PRIVATE).edit()
            .putStringSet(BLOCKED, packages).apply()
    }

    fun blockedPackages(context: Context): Set<String> =
        context.getSharedPreferences(FILE, Context.MODE_PRIVATE)
            .getStringSet(BLOCKED, emptySet()).orEmpty()

    fun setMode(context: Context, mode: GuardianMode) {
        context.getSharedPreferences(FILE, Context.MODE_PRIVATE).edit()
            .putString(ACTIVE_MODE, mode.name).apply()
    }

    fun mode(context: Context): GuardianMode =
        GuardianMode.valueOf(
            context.getSharedPreferences(FILE, Context.MODE_PRIVATE)
                .getString(ACTIVE_MODE, GuardianMode.OFF.name) ?: GuardianMode.OFF.name
        )

    fun setStrictMode(context: Context, enabled: Boolean) {
        context.getSharedPreferences(FILE, Context.MODE_PRIVATE).edit()
            .putBoolean(STRICT, enabled).apply()
    }

    fun strictMode(context: Context): Boolean =
        context.getSharedPreferences(FILE, Context.MODE_PRIVATE).getBoolean(STRICT, false)

    fun setLimit(context: Context, packageName: String, minutes: Int) {
        context.getSharedPreferences(FILE, Context.MODE_PRIVATE).edit()
            .putInt(LIMIT_PREFIX + packageName, minutes.coerceIn(1, 1440)).apply()
    }

    fun limit(context: Context, packageName: String): Int =
        context.getSharedPreferences(FILE, Context.MODE_PRIVATE)
            .getInt(LIMIT_PREFIX + packageName, 60)

    fun resetAfterDataDeletion(context: Context) {
        check(context.getSharedPreferences(FILE, Context.MODE_PRIVATE).edit().clear().commit()) {
            "Could not persist Guardian preference cleanup."
        }
    }

    fun markDataDeletionPending(context: Context) {
        check(context.getSharedPreferences(FILE, Context.MODE_PRIVATE).edit()
            .putBoolean(DELETION_PENDING, true).commit()) {
            "Could not persist the local data-deletion safety gate."
        }
    }

    fun isDataDeletionPending(context: Context): Boolean = runCatching {
        context.getSharedPreferences(FILE, Context.MODE_PRIVATE)
            .getBoolean(DELETION_PENDING, false)
    }.getOrDefault(true)

    fun hasUsageAccess(context: Context): Boolean = runCatching {
        val appOps = context.getSystemService(Context.APP_OPS_SERVICE) as? AppOpsManager ?: return false
        appOps.checkOpNoThrow(
            AppOpsManager.OPSTR_GET_USAGE_STATS,
            Process.myUid(),
            context.packageName
        ) == AppOpsManager.MODE_ALLOWED
    }.getOrDefault(false)

    fun hasAccessibilityServiceEnabled(context: Context): Boolean = runCatching {
        val enabled = Settings.Secure.getString(
            context.contentResolver,
            Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES
        ).orEmpty()
        enabled.split(':').mapNotNull { ComponentName.unflattenFromString(it) }.any { component ->
            component.packageName == context.packageName &&
                component.className == GuardianAccessibilityService::class.java.name
        }
    }.getOrDefault(false)

    internal fun mayReadUsage(hasUsageAccess: Boolean, deletionPending: Boolean): Boolean =
        hasUsageAccess && !deletionPending

    internal fun mayRunSync(
        deletionPending: Boolean,
        deviceUsageConsent: Boolean,
        hasUsageAccess: Boolean,
        hasSession: Boolean,
        guardianEnabled: Boolean = true
    ): Boolean = !deletionPending && deviceUsageConsent && hasUsageAccess && hasSession && guardianEnabled

    internal fun mayScheduleSync(
        deletionPending: Boolean,
        deviceUsageConsent: Boolean,
        hasUsageAccess: Boolean,
        hasSession: Boolean,
        guardianEnabled: Boolean = true
    ): Boolean = mayRunSync(deletionPending, deviceUsageConsent, hasUsageAccess, hasSession, guardianEnabled)

    internal fun shouldRetryTransientFailure(runAttemptCount: Int): Boolean =
        runAttemptCount in 0 until MAX_TRANSIENT_RETRIES

    const val MAX_TRANSIENT_RETRIES = 3
    const val PERIODIC_SYNC_INTERVAL_HOURS = 6L
    // Repeated screen/resume reconciliations must not reset the six-hour clock.
    val PERIODIC_SYNC_EXISTING_POLICY = ExistingPeriodicWorkPolicy.KEEP

    internal fun canEnforce(context: Context, target: String): Boolean {
        return shouldQueryUsageForEnforcement(
            mode(context), strictMode(context), target in blockedPackages(context),
            hasUsageAccess(context), isDataDeletionPending(context)
        ) && hasAccessibilityServiceEnabled(context)
    }

    internal fun shouldQueryUsageForEnforcement(
        mode: GuardianMode,
        strictMode: Boolean,
        packageIsSelected: Boolean,
        hasUsageAccess: Boolean = true,
        deletionPending: Boolean = false
    ): Boolean = mayReadUsage(hasUsageAccess, deletionPending) &&
        mode != GuardianMode.OFF && strictMode && packageIsSelected
}

enum class GuardianMode { OFF, FOCUS, STUDY, SLEEP, DETOX }
