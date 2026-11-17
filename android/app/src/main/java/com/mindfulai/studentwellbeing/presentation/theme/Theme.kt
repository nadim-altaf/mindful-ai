package com.mindfulai.studentwellbeing.presentation.theme

import android.app.Activity
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.SideEffect
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.platform.LocalView
import androidx.core.view.WindowCompat

private val LightColorScheme = lightColorScheme(
    primary = TealPrimary,
    onPrimary = SurfaceLight,
    primaryContainer = TealContainerLight,
    onPrimaryContainer = TealPrimaryDark,

    secondary = SagePrimary,
    onSecondary = SurfaceLight,
    secondaryContainer = SageContainerLight,
    onSecondaryContainer = SagePrimary,

    tertiary = WarmAmber,
    onTertiary = SurfaceLight,
    tertiaryContainer = AmberContainerLight,
    onTertiaryContainer = WarmAmber,

    background = CanvasLight,
    onBackground = TextPrimaryLight,

    surface = SurfaceLight,
    onSurface = TextPrimaryLight,
    surfaceVariant = SurfaceVariantLight,
    onSurfaceVariant = TextSecondaryLight,

    outline = BorderLight,
    outlineVariant = BorderLight,

    error = ErrorRed,
    onError = SurfaceLight,
    errorContainer = ErrorContainerLight,
    onErrorContainer = ErrorRed
)

private val DarkColorScheme = darkColorScheme(
    primary = TealAccent,
    onPrimary = TealContainerDark,
    primaryContainer = TealPrimaryDark,
    onPrimaryContainer = TealContainerLight,

    secondary = SageLight,
    onSecondary = SageContainerDark,
    secondaryContainer = SageContainerDark,
    onSecondaryContainer = SageLight,

    tertiary = AmberLight,
    onTertiary = AmberContainerDark,
    tertiaryContainer = AmberContainerDark,
    onTertiaryContainer = AmberLight,

    background = CanvasDark,
    onBackground = TextPrimaryDark,

    surface = SurfaceDark,
    onSurface = TextPrimaryDark,
    surfaceVariant = SurfaceVariantDark,
    onSurfaceVariant = TextSecondaryDark,

    outline = BorderDark,
    outlineVariant = BorderDark,

    error = ErrorRed,
    onError = SurfaceLight,
    errorContainer = ErrorContainerDark,
    onErrorContainer = ErrorRed
)

@Composable
fun MindfulAiTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit
) {
    val colorScheme = if (darkTheme) DarkColorScheme else LightColorScheme
    val view = LocalView.current

    if (!view.isInEditMode) {
        SideEffect {
            val window = (view.context as? Activity)?.window
            if (window != null) {
                window.statusBarColor = colorScheme.background.toArgb()
                window.navigationBarColor = colorScheme.surface.toArgb()
                val insetsController = WindowCompat.getInsetsController(window, view)
                insetsController.isAppearanceLightStatusBars = !darkTheme
                insetsController.isAppearanceLightNavigationBars = !darkTheme
            }
        }
    }

    MaterialTheme(
        colorScheme = colorScheme,
        typography = Typography,
        shapes = Shapes,
        content = content
    )
}
