package `in`.maitri.app

import android.graphics.Bitmap
import android.os.SystemClock
import android.view.InputDevice
import android.view.MotionEvent
import androidx.activity.ComponentActivity
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.background
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.unit.dp
import androidx.test.platform.app.InstrumentationRegistry
import `in`.maitri.app.data.Responder
import `in`.maitri.app.data.UserProfile
import `in`.maitri.app.network.*
import `in`.maitri.app.ui.*
import `in`.maitri.app.ui.theme.LocalThemeController
import `in`.maitri.app.ui.theme.ThemeController
import `in`.maitri.app.ui.theme.ThemeMode
import `in`.maitri.app.ui.theme.Typography
import `in`.maitri.app.ui.theme.maitriColorScheme
import kotlinx.coroutines.delay
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import retrofit2.HttpException
import retrofit2.Response
import java.io.File
import kotlin.math.cos
import kotlin.math.sin

/**
 * Plan my route, every new screen in Light and Dark, for review. The routes come from a fake provider (bent lines
 * between the two points, like the server's ROUTE_PROVIDER=fake) and the safe places are samples, so nothing reaches
 * Maitri's server or openrouteservice. Fixed public points in central Kolkata, never the phone's location; a
 * capture-only account id. Files land in the app's external files dir under route-insights/.
 */
class RouteInsightsScreenshotTest {
    @get:Rule val compose = createAndroidComposeRule<ComponentActivity>()
    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val uid = "capture-route-insights"
    private val user = UserProfile(uid, "Asha", "asha@example.invalid", null, null, Responder())
    private val parkStreet = GeoPoint(22.5530, 88.3520)
    private val attribution = listOf("© openrouteservice by HeiGIT | Data from OpenStreetMap", "Safe places: © OpenStreetMap contributors")

    private class FakeRoutes(val attribution: List<String>) : RouteInsightsApi {
        @Volatile var mode = "OK"
        override suspend fun status(expected: ExpectedAccount) = RouteStatusDto(true, "fake", attribution)

        /** A line from a to b bowed sideways by [bend] (a fraction of its length), as [lng, lat] pairs. */
        private fun bowed(a: RoutePointDto, b: RoutePointDto, bend: Double): List<List<Double>> = (0..40).map { i ->
            val t = i / 40.0
            val lat = a.lat + (b.lat - a.lat) * t; val lng = a.lng + (b.lng - a.lng) * t
            val off = bend * sin(Math.PI * t)
            listOf(lng - (b.lat - a.lat) * off, lat + (b.lng - a.lng) * off * cos(Math.toRadians(lat)))
        }

        override suspend fun routes(body: RouteRequestDto, expected: ExpectedAccount): RoutesResponseDto {
            delay(700)
            if (mode == "BUSY") throw HttpException(Response.error<Any>(429,
                """{"detail":{"code":"ROUTE_BUSY","message":"Route planning is busy, try again later."}}"""
                    .toResponseBody("application/json".toMediaType())))
            if (mode == "NONE") return RoutesResponseDto("fake", body.mode, null, emptyList(),
                notices = listOf("No route found between these places."), attribution = attribution)
            val straight = straightLineMeters(body.origin.lat, body.origin.lng, body.destination.lat, body.destination.lng)
            val speed = if (body.mode == "WALK") 1.3 else 7.0
            val routes = listOf(0.0, 0.22, -0.3).mapIndexed { i, bend ->
                val line = bowed(body.origin, body.destination, bend)
                val metres = (straight * (1.18 + i * 0.12)).toInt()
                val places = when (i) {
                    0 -> listOf(place("p1", "POLICE", "Sample police station", line[14]), place("h1", "HOSPITAL", "Sample hospital", line[27]))
                    1 -> listOf(place("h2", "HOSPITAL", "Sample nursing home", line[20]))
                    else -> listOf(place("p2", "POLICE", "Sample police outpost", line[10]),
                        place("ph1", "PHARMACY", "Sample 24-hour pharmacy", line[24]), place("h3", "HOSPITAL", "Sample clinic", line[33]))
                }
                PlannedRouteDto("r${i + 1}", if (i == 0) listOf("FASTEST") else emptyList(), metres, (metres / speed).toInt(),
                    body.mode, RouteGeometryDto("LineString", line), places,
                    places.groupingBy { it.type }.eachCount())
            }
            val notices = if (body.mode == "TWO_WHEELER") listOf("Two-wheeler uses car roads for now.") else emptyList()
            return RoutesResponseDto("fake", body.mode, null, routes, notices = notices, attribution = attribution)
        }

        private fun place(id: String, type: String, name: String, at: List<Double>) =
            SafePlaceDto(id, type, name, lat = at[1] + 0.0004, lng = at[0] + 0.0003, distanceM = 60)

        override suspend fun safePlaces(bbox: String, expected: ExpectedAccount) = SafePlacesResponseDto(listOf(
            SafePlaceDto("n1", "POLICE", "Sample police station", lat = 22.5552, lng = 88.3501),
            SafePlaceDto("n2", "HOSPITAL", "Sample hospital", lat = 22.5509, lng = 88.3557)), attribution = attribution)
    }

    @Test fun everyNewScreenInLightAndDark() {
        val out = File(instrumentation.targetContext.getExternalFilesDir(null), "route-insights").apply { deleteRecursively(); mkdirs() }
        instrumentation.targetContext.getSharedPreferences("route_insights", 0).edit().clear().commit()
        val fake = FakeRoutes(attribution)
        var dark by mutableStateOf(false)
        var screen by mutableStateOf("home")
        compose.setContent {
            val activity = compose.activity
            val controller = remember(dark) {
                ThemeController(object : android.content.ContextWrapper(activity) {
                    override fun getSharedPreferences(name: String, m: Int) = super.getSharedPreferences("capture_$name", m)
                }).apply { setMode(if (dark) ThemeMode.DARK else ThemeMode.LIGHT) }
            }
            CompositionLocalProvider(LocalThemeController provides controller, LocalRouteInsightsAvailable provides true) {
                MaterialTheme(colorScheme = maitriColorScheme(dark), typography = Typography) {
                    key(dark, screen) {
                        val p = MaitriPalette(dark)
                        when (screen) {
                            "home" -> MaitriHomeContent(p, 2, false, onSos = {}, contacts = {}, notifications = {}, trip = {},
                                checkIn = {}, beta = true, planRoute = {})
                            "plan" -> MaitriPlanRoute(uid, sharing = false, onBack = {}, onShareRoute = {}, onSos = {}, api = fake,
                                startAt = parkStreet)
                            "profile" -> MaitriSettings(user, onNavigate = {}, onLogout = {})
                        }
                    }
                }
            }
        }
        val problems = mutableListOf<String>()
        fun shot(name: String, settle: Long = 900) {
            compose.waitForIdle(); SystemClock.sleep(settle)
            val bitmap = requireNotNull(instrumentation.uiAutomation.takeScreenshot()) { "Screenshot failed" }
            File(out, "$name.png").outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
        }
        fun waitFor(text: String, ms: Long = 10000): Boolean = runCatching {
            compose.waitUntil(ms) { compose.onAllNodes(hasText(text, substring = true)).fetchSemanticsNodes().isNotEmpty() }
        }.isSuccess
        fun expect(theme: String, text: String) { if (!waitFor(text)) problems += "$theme: missing \"$text\"" }
        // The system Back, which reaches a bottom sheet's own window (the activity's dispatcher would close the activity).
        fun back() { instrumentation.uiAutomation.performGlobalAction(android.accessibilityservice.AccessibilityService.GLOBAL_ACTION_BACK) }
        fun tapScreen(fx: Float, fy: Float) {
            val m = instrumentation.targetContext.resources.displayMetrics
            val x = m.widthPixels * fx; val y = m.heightPixels * fy
            val down = SystemClock.uptimeMillis()
            for (action in listOf(MotionEvent.ACTION_DOWN, MotionEvent.ACTION_UP)) {
                val e = MotionEvent.obtain(down, SystemClock.uptimeMillis(), action, x, y, 0)
                e.source = InputDevice.SOURCE_TOUCHSCREEN
                instrumentation.uiAutomation.injectInputEvent(e, true); e.recycle()
                SystemClock.sleep(60)
            }
        }

        for (theme in listOf(false, true)) {
            dark = theme
            val t = if (theme) "dark" else "light"
            instrumentation.targetContext.getSharedPreferences("route_insights", 0).edit().clear().commit()
            fake.mode = "OK"

            screen = "home"; expect(t, "Compare routes and the safe places on the way"); shot("01-home-card-$t")

            screen = "plan"; expect(t, "Tap the map to choose where you're going, or pick a saved place.")
            shot("02-plan-start-$t", 4000)  // map tiles at the start
            tapScreen(0.72f, 0.45f)  // a real tap on the map (between the saved-place chips and the panel) sets To
            expect(t, "Fastest"); shot("03-plan-routes-$t", 2500)
            compose.onNodeWithContentDescription("Route 3", substring = true).performScrollTo().performClick()
            shot("04-plan-route3-selected-$t", 1500)
            compose.onNodeWithText("Why this route?").performScrollTo().performClick(); expect(t, "Safe places along this route")
            shot("05-why-this-route-$t", 1200)
            back()
            compose.waitForIdle(); SystemClock.sleep(800)
            compose.onNodeWithText("Go ▸").performScrollTo().performClick(); expect(t, "Open Google Maps"); shot("06-go-note-$t")
            compose.onNodeWithText("Cancel").performClick()
            compose.onNodeWithText("Two-wheeler").performClick(); expect(t, "Two-wheeler uses car roads for now.")
            expect(t, "Fastest"); shot("07-two-wheeler-$t", 2000)
            fake.mode = "BUSY"; compose.onNodeWithText("Car").performClick()
            expect(t, "Route planning is busy, try again later."); shot("08-busy-$t", 1200)
            fake.mode = "NONE"; compose.onNodeWithText("Try again").performClick()
            expect(t, "No route found between these places. Try a point on a nearby road."); shot("09-no-route-$t", 1200)
            fake.mode = "OK"
            compose.onNodeWithContentDescription("Enter coordinates for To").performClick()
            expect(t, "Paste coordinates or a Google Maps link."); shot("10-coordinates-$t")
            compose.onNodeWithText("Cancel").performClick()

            screen = "profile"; expect(t, "Travel mode, safe places and saved places"); shot("11-profile-row-$t")
            compose.onNodeWithText("Travel mode, safe places and saved places").performClick()
            expect(t, "Default travel mode"); shot("12-profile-sheet-$t", 1200)
            back()
            compose.waitForIdle(); SystemClock.sleep(600)
            // Share my trip with a destination isn't captured: it shows only with a circle contact who uses Maitri, and
            // this screenshot run must not read or change a real circle.
        }
        assertTrue(problems.joinToString("\n"), problems.isEmpty())
    }
}
