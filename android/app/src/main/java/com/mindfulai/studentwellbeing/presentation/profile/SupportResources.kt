package com.mindfulai.studentwellbeing.presentation.profile

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import com.mindfulai.studentwellbeing.R
import com.mindfulai.studentwellbeing.presentation.common.MindfulCard
import com.mindfulai.studentwellbeing.presentation.theme.Spacing
import androidx.compose.foundation.layout.padding

/** Local information only. No request, consent change, or automatic contact occurs. */
@Composable
fun SupportResources() {
    var spanish by rememberSaveable { mutableStateOf(false) }
    MindfulCard(containerColor = MaterialTheme.colorScheme.surface) {
        Column(
            modifier = Modifier.fillMaxWidth().padding(Spacing.m),
            verticalArrangement = Arrangement.spacedBy(Spacing.s)
        ) {
            Text(stringResource(if (spanish) R.string.support_title_es else R.string.support_title),
                style = MaterialTheme.typography.titleMedium)
            Text(stringResource(if (spanish) R.string.support_language_es else R.string.support_language))
            Row(horizontalArrangement = Arrangement.spacedBy(Spacing.s)) {
                FilterChip(selected = !spanish, onClick = { spanish = false }, label = { Text("English") })
                FilterChip(selected = spanish, onClick = { spanish = true }, label = { Text("Español") })
            }
            Text(stringResource(if (spanish) R.string.support_options_es else R.string.support_options))
            Text(stringResource(if (spanish) R.string.support_urgent_es else R.string.support_urgent))
            Text(stringResource(if (spanish) R.string.support_privacy_es else R.string.support_privacy))
        }
    }
}
