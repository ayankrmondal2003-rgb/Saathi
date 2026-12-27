package `in`.maitri.app

import androidx.activity.ComponentActivity
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.heightIn
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.test.SemanticsNodeInteraction
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.unit.dp
import `in`.maitri.app.network.PlannedRouteDto
import `in`.maitri.app.network.RouteGeometryDto
import `in`.maitri.app.network.RoutesResponseDto
import `in`.maitri.app.ui.MaitriPalette
import `in`.maitri.app.ui.RoutePanel
import `in`.maitri.app.ui.RoutePanelState
import `in`.maitri.app.ui.TravelMode
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import java.util.concurrent.CopyOnWriteArrayList

/** Plan my route's panel: routes to pick from and Go, no route, and errors, in light and dark. */
class PlanRouteTest {
    @get:Rule val compose = createAndroidComposeRule<ComponentActivity>()

    private fun route(id: String, minutes: Int, km: Double, fastest: Boolean, police: Int = 0) = PlannedRouteDto(id,
        if (fastest) listOf("FASTEST") else emptyList(), (km * 1000).toInt(), minutes * 60, "WALK",
        RouteGeometryDto("LineString", (0..40).map { listOf(88.36, 22.57 + it * 0.0005) }),
        safePlaces = emptyList(), safePlaceCounts = mapOf("POLICE" to police, "HOSPITAL" to 1))

    private val routes = RoutesResponseDto("ors", "WALK", "foot-walking",
        listOf(route("r1", 12, 1.0, true, police = 2), route("r2", 16, 1.2, false)),
        notices = emptyList(), attribution = listOf("© openrouteservice by HeiGIT | Data from OpenStreetMap"))

    private var dark by mutableStateOf(false)
    private var state by mutableStateOf<RoutePanelState>(RoutePanelState.NeedDestination)
    private val events = CopyOnWriteArrayList<String>()

    /** The panel as Plan my route shows it: at the bottom, at most 40% of the screen (here 340 dp), scrolling inside. */
    private fun show() = compose.setContent {
        key(dark, state) {
            var mode by remember { mutableStateOf(TravelMode.WALK) }
            var selected by remember { mutableStateOf<String?>("r1") }
            Box(Modifier.fillMaxSize()) {
                RoutePanel(MaitriPalette(dark), state, mode, selected, sharing = false, showPlaces = true,
                    modifier = Modifier.align(Alignment.BottomCenter).heightIn(max = 340.dp),
                    onMode = { mode = it; events += "mode:${it.api}" }, onSelect = { selected = it; events += "select:$it" },
                    onGo = { events += "go:${it.id}" }, onShare = { events += "share:${it.id}" },
                    onWhy = { events += "why:${it.id}" }, onRetry = { events += "retry" })
            }
        }
    }

    /** Scrolled into view when it sits in the card list; the chips and notes above the list don't scroll. */
    private fun SemanticsNodeInteraction.inView() = apply { runCatching { performScrollTo() } }
    private fun shown(text: String) = compose.onNode(hasText(text, substring = true)).inView().assertIsDisplayed()
    private fun click(text: String) = compose.onNodeWithText(text).inView().performClick()

    @Test fun routesCanBeComparedPickedAndOpened() {
        show()
        for (theme in listOf(false, true)) {
            dark = theme; state = RoutePanelState.Routes(routes); events.clear(); compose.waitForIdle()
            // Each card says its time, distance, extra time and safe places in words.
            compose.onNodeWithContentDescription("Fastest, 12 min, 1.0 km, 2 police stations · 1 hospital").inView()
                .assertIsDisplayed()
            compose.onNodeWithContentDescription("Route 2, 16 min, 1.2 km, +4 min, 1 hospital").inView()
                .assertIsDisplayed()
            shown("© openrouteservice by HeiGIT")
            click("Go ▸")
            assertEquals(listOf("go:r1"), events.toList())
            compose.onNodeWithContentDescription("Route 2", substring = true).inView().performClick()
            // Only the selected card has buttons: these are route 2's.
            assertEquals(1, compose.onAllNodesWithText("Share this route").fetchSemanticsNodes().size)
            click("Share this route")
            click("Why this route?")
            click("Two-wheeler")
            shown("Two-wheeler uses car roads for now.")
            assertEquals(listOf("go:r1", "select:r2", "share:r2", "why:r2", "mode:TWO_WHEELER"), events.toList())
        }
    }

    @Test fun noRouteSaysSo() {
        state = RoutePanelState.Routes(routes.copy(routes = emptyList(), notices = listOf("No route found between these places.")))
        show()
        shown("No route found between these places. Try a point on a nearby road.")
        assertTrue(compose.onAllNodesWithText("Go ▸").fetchSemanticsNodes().isEmpty())
    }

    @Test fun errorsOfferATryAgain() {
        show()
        for (theme in listOf(false, true)) {
            dark = theme; state = RoutePanelState.Failed("Route planning is busy, try again later."); events.clear()
            shown("Route planning is busy, try again later.")
            click("Try again")
            assertEquals(listOf("retry"), events.toList())
        }
        state = RoutePanelState.NeedDestination
        shown("Tap the map to choose where you're going, or pick a saved place.")
    }
}
