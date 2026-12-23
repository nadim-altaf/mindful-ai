package com.mindfulai.studentwellbeing.core.common

import android.util.Log

interface LoggerEngine {
    fun d(tag: String, message: String)
    fun i(tag: String, message: String)
    fun w(tag: String, message: String, throwable: Throwable? = null)
    fun e(tag: String, message: String, throwable: Throwable? = null)
}

class AndroidLoggerEngine : LoggerEngine {
    private val globalTag = "MindfulAI"

    // Exception messages and stack traces may contain request or response data.
    internal fun safeMessage(message: String, throwable: Throwable?): String =
        if (throwable == null) message else "$message (${throwable.javaClass.simpleName})"

    override fun d(tag: String, message: String) {
        try {
            Log.d("$globalTag:$tag", message)
        } catch (_: Throwable) {
            println("[$globalTag:$tag] DEBUG: $message")
        }
    }

    override fun i(tag: String, message: String) {
        try {
            Log.i("$globalTag:$tag", message)
        } catch (_: Throwable) {
            println("[$globalTag:$tag] INFO: $message")
        }
    }

    override fun w(tag: String, message: String, throwable: Throwable?) {
        try {
            Log.w("$globalTag:$tag", safeMessage(message, throwable))
        } catch (_: Throwable) {
            println("[$globalTag:$tag] WARN: ${safeMessage(message, throwable)}")
        }
    }

    override fun e(tag: String, message: String, throwable: Throwable?) {
        try {
            Log.e("$globalTag:$tag", safeMessage(message, throwable))
        } catch (_: Throwable) {
            System.err.println("[$globalTag:$tag] ERROR: ${safeMessage(message, throwable)}")
        }
    }
}

object AppLogger {
    var engine: LoggerEngine = AndroidLoggerEngine()

    fun d(tag: String, message: String) {
        engine.d(tag, message)
    }

    fun i(tag: String, message: String) {
        engine.i(tag, message)
    }

    fun w(tag: String, message: String, throwable: Throwable? = null) {
        engine.w(tag, message, throwable)
    }

    fun e(tag: String, message: String, throwable: Throwable? = null) {
        engine.e(tag, message, throwable)
    }
}
