package com.mindfulai.studentwellbeing.presentation.insights

import android.content.Context
import androidx.lifecycle.ViewModel
import com.mindfulcampus.guardian.AppUsage
import com.mindfulcampus.guardian.UsageCategory
import com.mindfulcampus.guardian.UsageStatsRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import javax.inject.Inject

data class CategoryUsage(
    val category: UsageCategory,
    val minutes: Long,
    val percentage: Float
)

data class InsightsUiState(
    val totalMinutes: Long = 0L,
    val categoryBreakdown: List<CategoryUsage> = emptyList(),
    val topApps: List<AppUsage> = emptyList(),
    val phq9Score: Int? = null,
    val gad7Score: Int? = null,
    val clinicalDisclaimer: String = "All insights are educational and non-clinical. For immediate crisis support, contact campus health or configured helplines."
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
        val snapshot = try {
            usageStatsRepo.today()
        } catch (_: Exception) {
            null
        }

        if (snapshot != null && snapshot.totalMinutes > 0) {
            val grouped = snapshot.apps.groupBy { it.category }
            val breakdown = UsageCategory.values().map { cat ->
                val mins = grouped[cat]?.sumOf { it.minutes } ?: 0L
                val pct = mins.toFloat() / snapshot.totalMinutes.toFloat()
                CategoryUsage(category = cat, minutes = mins, percentage = pct)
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
