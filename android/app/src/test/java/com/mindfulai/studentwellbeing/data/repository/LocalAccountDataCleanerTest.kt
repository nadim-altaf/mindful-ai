package com.mindfulai.studentwellbeing.data.repository

import android.content.Context
import com.mindfulcampus.guardian.GuardianPreferences
import com.mindfulai.studentwellbeing.core.consent.ConsentAwareCloudAccess
import com.mindfulai.studentwellbeing.core.database.AppDatabase
import com.mindfulai.studentwellbeing.core.datastore.TokenDataStore
import com.mindfulai.studentwellbeing.data.local.dao.DeviceUsageDao
import com.mindfulai.studentwellbeing.data.local.dao.RecommendationDao
import io.mockk.coEvery
import io.mockk.coVerify
import io.mockk.every
import io.mockk.mockk
import io.mockk.mockkObject
import io.mockk.unmockkAll
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

class LocalAccountDataCleanerTest {
    private val context = mockk<Context>(relaxed = true)
    private val cloudAccess = mockk<ConsentAwareCloudAccess>(relaxed = true)
    private val database = mockk<AppDatabase>()
    private val usageDao = mockk<DeviceUsageDao>()
    private val recommendationDao = mockk<RecommendationDao>()
    private val tokenDataStore = mockk<TokenDataStore>()
    private lateinit var cleaner: LocalAccountDataCleaner
    private lateinit var guardianSessionCleaner: GuardianSessionCleaner

    @Before fun setUp() {
        mockkObject(GuardianPreferences)
        every { GuardianPreferences.markDataDeletionPending(context) } returns Unit
        every { GuardianPreferences.resetAfterDataDeletion(context) } returns Unit
        coEvery { database.deviceUsageDao() } returns usageDao
        coEvery { database.recommendationDao() } returns recommendationDao
        coEvery { usageDao.deleteAll() } returns Unit
        coEvery { recommendationDao.clearAll() } returns Unit
        coEvery { tokenDataStore.clearTokens() } returns Unit
        guardianSessionCleaner = mockk<GuardianSessionCleaner>()
        every { guardianSessionCleaner.clear() } returns Unit
        cleaner = LocalAccountDataCleaner(context, cloudAccess, database, tokenDataStore, guardianSessionCleaner)
    }

    @After fun tearDown() = unmockkAll()

    @Test fun successfulCleanupClosesConsentAndClearsEveryLocalStore() = runBlocking {
        assertTrue(cleaner.clearAfterServerConfirmation())

        coVerify(exactly = 1) { cloudAccess.revokeAllLocalConsent() }
        io.mockk.verify(exactly = 1) { GuardianPreferences.markDataDeletionPending(context) }
        coVerify(exactly = 1) { usageDao.deleteAll() }
        coVerify(exactly = 1) { recommendationDao.clearAll() }
        io.mockk.verify(exactly = 1) { guardianSessionCleaner.clear() }
        coVerify(exactly = 1) { tokenDataStore.clearTokens() }
        io.mockk.verify(exactly = 1) { GuardianPreferences.resetAfterDataDeletion(context) }
    }

    @Test fun partialCleanupKeepsWorkerGateAndStillAttemptsRemainingSensitiveStores() = runBlocking {
        coEvery { usageDao.deleteAll() } throws IllegalStateException("local store unavailable")

        assertFalse(cleaner.clearAfterServerConfirmation())

        io.mockk.verify(exactly = 1) { GuardianPreferences.markDataDeletionPending(context) }
        coVerify(exactly = 1) { recommendationDao.clearAll() }
        io.mockk.verify(exactly = 1) { guardianSessionCleaner.clear() }
        coVerify(exactly = 1) { tokenDataStore.clearTokens() }
        io.mockk.verify(exactly = 0) { GuardianPreferences.resetAfterDataDeletion(context) }
    }

}
