package com.mindfulcampus.guardian

import androidx.test.platform.app.InstrumentationRegistry
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import com.mindfulai.studentwellbeing.core.consent.ConsentAwareCloudAccess
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.util.UUID
import java.util.concurrent.TimeUnit

/** Run on a clean, unpermissioned test install. Never grant access or read personal usage. */
class GuardianPlatformTest {
    private val context = InstrumentationRegistry.getInstrumentation().targetContext

    @Test fun cleanInstallDeniesUsageAndEnforcement() {
        assertFalse(GuardianPreferences.hasUsageAccess(context))
        assertFalse(GuardianPreferences.hasAccessibilityServiceEnabled(context))
        assertEquals(GuardianMode.OFF, GuardianPreferences.mode(context))
        assertFalse(GuardianPreferences.canEnforce(context, "test.app"))
        assertTrue(UsageStatsRepository(context).today().apps.isEmpty())
    }

    @Test fun repeatedPeriodicEnqueueKeepsOriginalWorkAndCancellationStopsIt() {
        val manager = WorkManager.getInstance(context)
        val name = ConsentAwareCloudAccess.GUARDIAN_SYNC_WORK_NAME + "-test-" + UUID.randomUUID()
        fun activeIds() = manager.getWorkInfosForUniqueWork(name).get(10, TimeUnit.SECONDS)
            .filterNot { it.state.isFinished }.map { it.id }
        try {
            var firstId: UUID? = null
            repeat(3) {
                // Delay execution so this tests real WorkManager persistence without running a sync.
                val request = PeriodicWorkRequestBuilder<GuardianSyncWorker>(
                    GuardianPreferences.PERIODIC_SYNC_INTERVAL_HOURS, TimeUnit.HOURS
                ).setInitialDelay(1, TimeUnit.HOURS).build()
                manager.enqueueUniquePeriodicWork(name, GuardianPreferences.PERIODIC_SYNC_EXISTING_POLICY, request)
                    .result.get(10, TimeUnit.SECONDS)
                if (it == 0) firstId = request.id
                assertEquals(listOf(firstId), activeIds())
            }
        } finally {
            manager.cancelUniqueWork(name).result.get(10, TimeUnit.SECONDS)
        }
        assertTrue(activeIds().isEmpty())
    }
}
