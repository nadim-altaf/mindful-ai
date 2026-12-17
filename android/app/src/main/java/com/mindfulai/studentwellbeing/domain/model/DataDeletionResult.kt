package com.mindfulai.studentwellbeing.domain.model

/** The server confirmed erasure; localCleanupComplete reports the device cleanup separately. */
data class DataDeletionResult(
    val localCleanupComplete: Boolean
)
