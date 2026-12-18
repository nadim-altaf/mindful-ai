package com.mindfulai.studentwellbeing.presentation.insights

import android.content.Context
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.mindfulcampus.guardian.AppUsage
import com.mindfulcampus.guardian.UsageCategory
import com.mindfulcampus.guardian.UsageStatsRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch
import javax.inject.Inject

data class CategoryUsage(
    val category: UsageCategory,
    val minutes: Long,
    val percentage: Float
)

data class InsightsUiState(
    val totalMinutes: Long = 0L,
    val categoryBreakdown: List<CategoryUsage> = emptyList(),
    val topApps: List<AppUsage> = emptyList()
)

@HiltViewModel
class InsightsViewModel @Inject constructor(
    @ApplicationContext private val context: Context
) : ViewModel() {

    private val usageStatsRepo = UsageStatsRepository(context)

    private val _uiState = MutableStateFlow(InsightsUiState())
    val uiState: StateFlow<InsightsUiState> = _uiState.asStateFlow()

    init {
        loadUsageInsights()
    }

    fun loadUsageInsights() {
        viewModelScope.launch(Dispatchers.IO) {
            val snapshot = try {
                usageStatsRepo.today()
            } catch (error: CancellationException) {
                throw error
            } catch (_: Exception) {
                null
            }

            if (snapshot != null && snapshot.totalMinutes > 0) {
                val grouped = snapshot.apps.groupBy { it.category }
                val breakdown = UsageCategory.values().map { category ->
                    val minutes = grouped[category]?.sumOf { it.minutes } ?: 0L
                    val percentage = minutes.toFloat() / snapshot.totalMinutes.toFloat()
                    CategoryUsage(category = category, minutes = minutes, percentage = percentage)
                }.filter { it.minutes > 0 }.sortedByDescending { it.minutes }

                _uiState.update {
                    it.copy(
                        totalMinutes = snapshot.totalMinutes,
                        categoryBreakdown = breakdown,
                        topApps = snapshot.apps.sortedByDescending { app -> app.minutes }.take(5)
                    )
                }
            }
        }
    }
}
