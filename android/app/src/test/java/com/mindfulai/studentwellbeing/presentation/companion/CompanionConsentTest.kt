package com.mindfulai.studentwellbeing.presentation.companion

import android.content.Context
import com.mindfulai.studentwellbeing.core.consent.ConsentAwareCloudAccess
import com.mindfulai.studentwellbeing.core.datastore.AppPreferences
import com.mindfulai.studentwellbeing.data.remote.MindfulAiApi
import com.mindfulai.studentwellbeing.data.remote.dto.AssistantResponseDto
import com.mindfulai.studentwellbeing.domain.model.ConsentChoices
import com.mindfulai.studentwellbeing.domain.model.ConsentPurpose
import io.mockk.coEvery
import io.mockk.coVerify
import io.mockk.mockk
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class CompanionConsentTest {
    private val dispatcher = StandardTestDispatcher()
    private lateinit var consent: MutableStateFlow<ConsentChoices>
    private lateinit var api: MindfulAiApi
    private lateinit var access: ConsentAwareCloudAccess
    private lateinit var viewModel: CompanionViewModel

    @Before fun setUp() {
        Dispatchers.setMain(dispatcher)
        consent = MutableStateFlow(ConsentPurpose.values().associateWith { false })
        val preferences = mockk<AppPreferences>()
        io.mockk.every { preferences.consentChoicesFlow } returns consent
        io.mockk.coEvery { preferences.setConsentChoices(any()) } coAnswers { consent.value = args[0] as ConsentChoices }
        access = ConsentAwareCloudAccess(mockk<Context>(relaxed = true), preferences)
        api = mockk()
        viewModel = CompanionViewModel(api, access)
    }

    @After fun tearDown() = Dispatchers.resetMain()

    @Test fun messageWithoutConsentDoesNotCallApiAndExplainsRequirement() = runTest(dispatcher) {
        viewModel.sendMessage("I feel overwhelmed")
        advanceUntilIdle()

        coVerify(exactly = 0) { api.sendAssistantMessage(any()) }
        assertTrue(viewModel.uiState.value.errorMessage.orEmpty().contains("requires informed consent"))
    }

    @Test fun messageWithConsentCallsApi() = runTest(dispatcher) {
        access.updateLocalChoices(consent.value + (ConsentPurpose.CLOUD_COMPANION to true))
        coEvery { api.sendAssistantMessage(any()) } returns AssistantResponseDto("A response")

        viewModel.sendMessage("I feel overwhelmed")
        advanceUntilIdle()

        coVerify(exactly = 1) { api.sendAssistantMessage(match { it.message == "I feel overwhelmed" }) }
        assertEquals("A response", viewModel.uiState.value.messages.last().text)
    }

    @Test fun failedMessageIsNotRetriedAfterConsentChanges() = runTest(dispatcher) {
        access.updateLocalChoices(consent.value + (ConsentPurpose.CLOUD_COMPANION to true))
        coEvery { api.sendAssistantMessage(any()) } throws java.io.IOException("offline")
        viewModel.sendMessage("Please help me plan a break")
        advanceUntilIdle()
        access.revokeLocalConsent(ConsentPurpose.CLOUD_COMPANION)
        access.updateLocalChoices(consent.value + (ConsentPurpose.CLOUD_COMPANION to true))
        advanceUntilIdle()

        coVerify(exactly = 1) { api.sendAssistantMessage(any()) }
    }
}
