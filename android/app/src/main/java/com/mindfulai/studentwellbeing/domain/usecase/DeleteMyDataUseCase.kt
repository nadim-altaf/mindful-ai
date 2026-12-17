package com.mindfulai.studentwellbeing.domain.usecase

import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.domain.model.DataDeletionResult
import com.mindfulai.studentwellbeing.domain.repository.DataDeletionRepository
import javax.inject.Inject

class DeleteMyDataUseCase @Inject constructor(
    private val repository: DataDeletionRepository
) {
    suspend operator fun invoke(): Resource<DataDeletionResult> = repository.deleteMyData()
    suspend fun retryLocalCleanup(): Resource<DataDeletionResult> = repository.retryLocalCleanup()
}
