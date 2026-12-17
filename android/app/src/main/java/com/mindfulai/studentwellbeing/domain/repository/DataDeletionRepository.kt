package com.mindfulai.studentwellbeing.domain.repository

import com.mindfulai.studentwellbeing.core.common.Resource
import com.mindfulai.studentwellbeing.domain.model.DataDeletionResult

interface DataDeletionRepository {
    suspend fun deleteMyData(): Resource<DataDeletionResult>
    suspend fun retryLocalCleanup(): Resource<DataDeletionResult>
}
