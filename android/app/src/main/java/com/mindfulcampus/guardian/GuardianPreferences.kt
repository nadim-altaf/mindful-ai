package com.mindfulcampus.guardian

import android.content.Context

object GuardianPreferences {
    private const val FILE = "guardian_controls"
    private const val BLOCKED = "blocked_packages"
    private const val ACTIVE_MODE = "active_mode"
    private const val STRICT = "strict_mode"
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
        context.getSharedPreferences(FILE, Context.MODE_PRIVATE).edit().clear().apply()
    }
}

enum class GuardianMode { OFF, FOCUS, STUDY, SLEEP, DETOX }
