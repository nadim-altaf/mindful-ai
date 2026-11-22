package com.mindfulai.studentwellbeing.data.repository

import com.mindfulai.studentwellbeing.core.common.DispatcherProvider
import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.core.consent.ConsentAwareCloudAccess
import com.mindfulai.studentwellbeing.core.consent.ConsentRequiredException
import com.mindfulai.studentwellbeing.data.local.dao.RecommendationDao
import com.mindfulai.studentwellbeing.data.remote.MindfulAiApi
import com.mindfulai.studentwellbeing.data.remote.dto.RecommendationsResponseDto
import com.mindfulai.studentwellbeing.domain.model.ConsentPurpose
import io.mockk.coEvery
import io.mockk.coVerify
import io.mockk.mockk
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertTrue
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class WellbeingRepositoryConsentTest {
    private val dispatcher = StandardTestDispatcher()
    private val dispatchers = object : DispatcherProvider {
        override val main: CoroutineDispatcher get() = dispatcher
        override val io: CoroutineDispatcher get() = dispatcher
        override val default: CoroutineDispatcher get() = dispatcher
        override val unconfined: CoroutineDispatcher get() = dispatcher
    }

    @Test fun recommendationsAreNotRequestedWithoutConsent() = runTest(dispatcher) {
        val api = mockk<MindfulAiApi>()
        val dao = mockk<RecommendationDao>(relaxed = true)
        val cloudAccess = mockk<ConsentAwareCloudAccess>()
        coEvery { cloudAccess.withAnyConsent(any(), any<suspend () -> RecommendationsResponseDto>()) } throws ConsentRequiredException()
        val repository = WellbeingRepositoryImpl(api, dao, cloudAccess, dispatchers)

        val result = repository.refreshRecommendations()

        assertTrue(result is Resource.Error)
        coVerify(exactly = 0) { api.getRecommendations() }
        coVerify(exactly = 0) { dao.clearAll() }
    }
}
