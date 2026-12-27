package `in`.maitri.app

import android.graphics.Bitmap
import android.os.SystemClock
import androidx.activity.ComponentActivity
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.*
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.unit.Density
import androidx.test.platform.app.InstrumentationRegistry
import `in`.maitri.app.data.Responder
import `in`.maitri.app.data.UserProfile
import `in`.maitri.app.ui.MaitriSettings
import `in`.maitri.app.ui.theme.LocalThemeController
import `in`.maitri.app.ui.theme.ThemeController
import `in`.maitri.app.ui.theme.ThemeMode
import `in`.maitri.app.ui.theme.Typography
import `in`.maitri.app.ui.theme.maitriColorScheme
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import java.io.File

/**
 * Profile & settings -> "Safety, your way": the Test vibrations row's "Test" pill next to the switches below, in Light
 * and Dark at normal text size and with larger text (font scale applied in the test, so the phone's setting is never
 * changed). Nothing is tapped. A capture-only account id. Files land in the app's external files dir under test-pill/.
 */
class TestPillScreenshotTest {
    @get:Rule val compose = createAndroidComposeRule<ComponentActivity>()
    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val user = UserProfile("capture-test-pill", "Asha", "asha@example.invalid", null, null, Responder())

    @Test fun lightDarkAndLargeText() {
        val out = File(instrumentation.targetContext.getExternalFilesDir(null), "test-pill").apply { mkdirs() }
        var dark by mutableStateOf(false)
        var fontScale by mutableFloatStateOf(1f)
        compose.setContent {
            val activity = compose.activity
            val controller = remember(dark) {
                ThemeController(object : android.content.ContextWrapper(activity) {
                    override fun getSharedPreferences(name: String, m: Int) = super.getSharedPreferences("capture_$name", m)
                }).apply { setMode(if (dark) ThemeMode.DARK else ThemeMode.LIGHT) }
            }
            val density = LocalDensity.current
            CompositionLocalProvider(LocalThemeController provides controller,
                LocalDensity provides Density(density.density, fontScale)) {
                MaterialTheme(colorScheme = maitriColorScheme(dark), typography = Typography) {
                    key(dark, fontScale) { MaitriSettings(user, onNavigate = {}, onLogout = {}) }
                }
            }
        }
        val problems = mutableListOf<String>()
        for ((theme, scale) in listOf(false to 1f, true to 1f, false to 1.3f, true to 1.3f, false to 1.5f)) {
            dark = theme; fontScale = scale
            compose.waitForIdle(); SystemClock.sleep(700)
            val name = "${if (theme) "dark" else "light"}-${(scale * 100).toInt()}"
            val bitmap = requireNotNull(instrumentation.uiAutomation.takeScreenshot()) { "Screenshot failed" }
            File(out, "$name.png").outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
            if (compose.onAllNodesWithText("Test").fetchSemanticsNodes().isEmpty()) problems += "$name: Test pill missing"
        }
        assertTrue(problems.joinToString("\n"), problems.isEmpty())
    }
}
