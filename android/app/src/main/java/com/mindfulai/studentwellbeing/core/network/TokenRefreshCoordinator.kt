package com.mindfulai.studentwellbeing.core.network

import kotlinx.coroutines.sync.Mutex
import javax.inject.Inject
import javax.inject.Singleton

/** Serializes explicit session restoration and OkHttp authenticator refreshes. */
@Singleton
class TokenRefreshCoordinator @Inject constructor() {
    val mutex = Mutex()
}
