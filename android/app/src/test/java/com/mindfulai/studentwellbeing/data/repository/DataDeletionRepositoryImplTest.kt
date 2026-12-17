package com.mindfulai.studentwellbeing.data.repository

import com.mindfulai.studentwellbeing.core.common.DispatcherProvider
import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.data.remote.MindfulAiApi
import com.mindfulai.studentwellbeing.data.remote.dto.DeleteMyDataResponseDto
import com.mindfulai.studentwellbeing.domain.model.DataDeletionResult
import io.mockk.coEvery
import io.mockk.coVerify
import io.mockk.every
import io.mockk.mockk
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class DataDeletionRepositoryImplTest {
    private val api = mockk<MindfulAiApi>()
    private val cleaner = mockk<LocalAccountDataCleaner>()
    private val dispatchers = mockk<DispatcherProvider> {
        every { io } returns Dispatchers.Unconfined
    }
    private val repository = DataDeletionRepositoryImpl(api, cleaner, dispatchers)

    @Test fun localCleanupRunsOnlyAfterTheServerConfirmsDeletion() = runBlocking {
        coEvery { api.deleteMyData() } returns DeleteMyDataResponseDto(deleted = true)
        coEvery { cleaner.clearAfterServerConfirmation() } returns true

        val result = repository.deleteMyData()

        assertEquals(Resource.Success(DataDeletionResult(localCleanupComplete = true)), result)
        coVerify(exactly = 1) { cleaner.clearAfterServerConfirmation() }
    }

    @Test fun negativeServerConfirmationKeepsLocalSessionAndCaches() = runBlocking {
        coEvery { api.deleteMyData() } returns DeleteMyDataResponseDto(deleted = false)

        val result = repository.deleteMyData()

        assertTrue(result is Resource.Error)
        coVerify(exactly = 0) { cleaner.clearAfterServerConfirmation() }
    }

    @Test fun incompleteLocalCleanupIsReturnedAsIncompleteAfterConfirmedServerDeletion() = runBlocking {
        coEvery { api.deleteMyData() } returns DeleteMyDataResponseDto(deleted = true)
        coEvery { cleaner.clearAfterServerConfirmation() } returns false

        val result = repository.deleteMyData()

        assertEquals(Resource.Success(DataDeletionResult(localCleanupComplete = false)), result)
        coVerify(exactly = 1) { cleaner.clearAfterServerConfirmation() }
    }

    @Test fun cleanupRecoveryRetriesLocallyWithoutRepeatingServerDeletion() = runBlocking {
        coEvery { cleaner.clearAfterServerConfirmation() } returns true

        val result = repository.retryLocalCleanup()

        assertEquals(Resource.Success(DataDeletionResult(localCleanupComplete = true)), result)
        coVerify(exactly = 0) { api.deleteMyData() }
        coVerify(exactly = 1) { cleaner.clearAfterServerConfirmation() }
    }
}
