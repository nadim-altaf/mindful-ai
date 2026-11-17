package com.mindfulai.studentwellbeing.domain.usecase

import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.domain.repository.WellbeingRepository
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
    fun giveConsent_success_returnsTrue() = runTest {
        coEvery { wellbeingRepository.giveConsent() } returns Resource.Success(true)

        val result = giveConsentUseCase()

        assertTrue(result is Resource.Success)
        assertEquals(true, (result as Resource.Success).data)
    }

    @Test
    fun withdrawConsent_success_returnsFalse() = runTest {
        coEvery { wellbeingRepository.withdrawConsent() } returns Resource.Success(false)

        val result = withdrawConsentUseCase()

        assertTrue(result is Resource.Success)
        assertEquals(false, (result as Resource.Success).data)
    }
}
