package `in`.maitri.app

import android.graphics.Bitmap
import android.os.SystemClock
import androidx.activity.ComponentActivity
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.*
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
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
 * Profile & settings -> "Report SOS to nearest police station": the row (off by default, with the beta note) and the
 * confirmation sheet shown when turning it on, in Light and Dark. Nothing is saved: Cancel closes the sheet. A
 * capture-only account id, so the real switch on this phone is never read or changed. Files land in the app's
 * external files dir under police-report/.
 */
class PoliceReportScreenshotTest {
    @get:Rule val compose = createAndroidComposeRule<ComponentActivity>()
    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val user = UserProfile("capture-police-report", "Asha", "asha@example.invalid", null, null, Responder())

    @Test fun switchAndConfirmationSheet() {
        val out = File(instrumentation.targetContext.getExternalFilesDir(null), "police-report").apply { mkdirs() }
        var dark by mutableStateOf(false)
        compose.setContent {
            val activity = compose.activity
            val controller = remember(dark) {
                ThemeController(object : android.content.ContextWrapper(activity) {
                    override fun getSharedPreferences(name: String, m: Int) = super.getSharedPreferences("capture_$name", m)
                }).apply { setMode(if (dark) ThemeMode.DARK else ThemeMode.LIGHT) }
            }
            CompositionLocalProvider(LocalThemeController provides controller) {
                MaterialTheme(colorScheme = maitriColorScheme(dark), typography = Typography) {
                    key(dark) { MaitriSettings(user, onNavigate = {}, onLogout = {}) }
                }
            }
        }
        val problems = mutableListOf<String>()
        fun shot(name: String) {
            compose.waitForIdle(); SystemClock.sleep(700)
            val bitmap = requireNotNull(instrumentation.uiAutomation.takeScreenshot()) { "Screenshot failed" }
            File(out, "$name.png").outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
        }
        for (theme in listOf(false, true)) {
            dark = theme
            val name = if (theme) "dark" else "light"
            shot("row-$name")
            if (compose.onAllNodesWithText("Not active during beta – no reports are sent yet.").fetchSemanticsNodes().isEmpty())
                problems += "$name: beta note missing"
            compose.onNodeWithText("Report SOS to nearest police station").performClick()
            shot("sheet-$name")
            if (compose.onAllNodesWithText("Turn on").fetchSemanticsNodes().isEmpty()) problems += "$name: sheet missing"
            compose.onNodeWithText("Cancel").performClick()
            compose.waitForIdle(); SystemClock.sleep(500)
        }
        assertTrue(problems.joinToString("\n"), problems.isEmpty())
    }
}
