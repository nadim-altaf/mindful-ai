package com.mindfulai.studentwellbeing.domain.model

sealed interface SessionRestoreResult {
    data object Restored : SessionRestoreResult
    data object SignedOut : SessionRestoreResult
    data class TemporarilyUnavailable(val message: String) : SessionRestoreResult
}
