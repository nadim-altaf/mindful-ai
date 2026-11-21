package com.mindfulai.studentwellbeing.domain.usecase

import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.domain.repository.WellbeingRepository
import com.mindfulai.studentwellbeing.domain.model.ConsentPurpose
import com.mindfulai.studentwellbeing.domain.model.PurposeConsentStatus
import io.mockk.coEvery
import io.mockk.mockk
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

class ConsentUseCaseTest {

    private lateinit var wellbeingRepository: WellbeingRepository
    private lateinit var giveConsentUseCase: GiveConsentUseCase
    private lateinit var withdrawConsentUseCase: WithdrawConsentUseCase

    @Before
    fun setUp() {
        wellbeingRepository = mockk()
        giveConsentUseCase = GiveConsentUseCase(wellbeingRepository)
        withdrawConsentUseCase = WithdrawConsentUseCase(wellbeingRepository)
    }

    @Test
    fun giveConsent_success_returnsConfirmedPurposeChoices() = runTest {
        val choices = ConsentPurpose.values().associateWith { it == ConsentPurpose.CLOUD_COMPANION }
        val statuses = choices.mapValues { PurposeConsentStatus(granted = it.value, explicitlySet = true) }
        coEvery { wellbeingRepository.updateConsentChoices(choices) } returns Resource.Success(statuses)

        val result = giveConsentUseCase(choices)

        assertTrue(result is Resource.Success)
        assertEquals(statuses, (result as Resource.Success).data)
    }

    @Test
    fun withdrawConsent_success_returnsPurposeSpecificStatus() = runTest {
        val statuses = ConsentPurpose.values().associateWith { PurposeConsentStatus() }
        coEvery { wellbeingRepository.updateConsentPurpose(ConsentPurpose.CLOUD_COMPANION, false) } returns Resource.Success(statuses)

        val result = withdrawConsentUseCase(ConsentPurpose.CLOUD_COMPANION)

        assertTrue(result is Resource.Success)
        assertEquals(statuses, (result as Resource.Success).data)
    }
}
