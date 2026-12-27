package `in`.maitri.app

import android.os.SystemClock
import android.view.accessibility.AccessibilityNodeInfo
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.test.core.app.ActivityScenario
import androidx.test.platform.app.InstrumentationRegistry
import `in`.maitri.app.network.PlannedRouteDto
import `in`.maitri.app.network.RouteGeometryDto
import `in`.maitri.app.network.RoutesResponseDto
import `in`.maitri.app.ui.MaitriPalette
import `in`.maitri.app.ui.RoutePanel
import `in`.maitri.app.ui.RoutePanelState
import `in`.maitri.app.ui.TravelMode
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.util.concurrent.CopyOnWriteArrayList

/** Plan my route's panel: routes to pick from and Go, no route, and errors, in light and dark. */
class PlanRouteTest {
    private val instrumentation = InstrumentationRegistry.getInstrumentation()

    private fun nodes(node: AccessibilityNodeInfo): Sequence<AccessibilityNodeInfo> = sequence {
        yield(node)
        for (index in 0 until node.childCount) node.getChild(index)?.let { yieldAll(nodes(it)) }
    }

    private fun label(node: AccessibilityNodeInfo) = (node.contentDescription ?: node.text)?.toString().orEmpty()

    private fun awaitNode(what: String, predicate: (AccessibilityNodeInfo) -> Boolean): AccessibilityNodeInfo {
        val deadline = SystemClock.elapsedRealtime() + 8000
        while (SystemClock.elapsedRealtime() < deadline) {
            instrumentation.uiAutomation.rootInActiveWindow?.let { root -> nodes(root).firstOrNull(predicate)?.let { return it } }
            SystemClock.sleep(80)
        }
        val visible = instrumentation.uiAutomation.rootInActiveWindow?.let { root -> nodes(root).map(::label).filter { it.isNotBlank() }
            .joinToString(limit = 30) }
        error("Could not find $what. Visible: $visible")
    }

    private fun awaitText(text: String) = awaitNode(text) { label(it).contains(text) }

    private fun clickable(node: AccessibilityNodeInfo): AccessibilityNodeInfo = generateSequence(node) { it.parent }.first { it.isClickable }

    /** Clicks the control showing [text], looking it up again until the click lands (the tree lags recomposition). */
    private fun click(text: String) {
        val deadline = SystemClock.elapsedRealtime() + 8000
        while (SystemClock.elapsedRealtime() < deadline) {
            val node = awaitText(text)
            if (node.refresh() && clickable(node).performAction(AccessibilityNodeInfo.ACTION_CLICK)) {
                instrumentation.waitForIdleSync()
                SystemClock.sleep(150)
                return
            }
            SystemClock.sleep(100)
        }
        error("Could not click $text")
    }

    private fun route(id: String, minutes: Int, km: Double, fastest: Boolean, police: Int = 0) = PlannedRouteDto(id,
        if (fastest) listOf("FASTEST") else emptyList(), (km * 1000).toInt(), minutes * 60, "WALK",
        RouteGeometryDto("LineString", (0..40).map { listOf(88.36, 22.57 + it * 0.0005) }),
        safePlaces = emptyList(), safePlaceCounts = mapOf("POLICE" to police, "HOSPITAL" to 1))

    private val routes = RoutesResponseDto("ors", "WALK", "foot-walking",
        listOf(route("r1", 12, 1.0, true, police = 2), route("r2", 16, 1.2, false)),
        notices = emptyList(), attribution = listOf("© openrouteservice by HeiGIT | Data from OpenStreetMap"))

    private fun show(dark: Boolean, state: RoutePanelState, events: MutableList<String>, block: () -> Unit) {
        ActivityScenario.launch(ComponentActivity::class.java).use { scenario ->
            scenario.onActivity { activity ->
                activity.setContent {
                    var mode by remember { mutableStateOf(TravelMode.WALK) }
                    var selected by remember { mutableStateOf<String?>("r1") }
                    Box(Modifier.fillMaxSize()) {
                        RoutePanel(MaitriPalette(dark), state, mode, selected, sharing = false, showPlaces = true,
                            modifier = Modifier.align(Alignment.BottomCenter),
                            onMode = { mode = it; events += "mode:${it.api}" }, onSelect = { selected = it; events += "select:$it" },
                            onGo = { events += "go:${it.id}" }, onShare = { events += "share:${it.id}" },
                            onWhy = { events += "why:${it.id}" }, onRetry = { events += "retry" })
                    }
                }
            }
            block()
        }
    }

    @Test fun routesCanBeComparedPickedAndOpened() {
        for (dark in listOf(false, true)) {
            val events = CopyOnWriteArrayList<String>()
            show(dark, RoutePanelState.Routes(routes), events) {
                // Each card says its time, distance, extra time and safe places in words.
                awaitText("Fastest, 12 min, 1.0 km, 2 police stations · 1 hospital")
                awaitText("Route 2, 16 min, 1.2 km, +4 min, 1 hospital")
                awaitText("© openrouteservice by HeiGIT")
                click("Go ▸")
                assertEquals(listOf("go:r1"), events.toList())
                click("Route 2, 16 min")
                click("Share this route")
                click("Why this route?")
                click("Two-wheeler")
                awaitText("Two-wheeler uses car roads for now.")
                assertEquals(listOf("go:r1", "select:r2", "share:r2", "why:r2", "mode:TWO_WHEELER"), events.toList())
            }
        }
    }

    @Test fun noRouteSaysSo() {
        val events = CopyOnWriteArrayList<String>()
        show(false, RoutePanelState.Routes(routes.copy(routes = emptyList(), notices = listOf("No route found between these places."))), events) {
            awaitText("No route found between these places. Try a point on a nearby road.")
            assertTrue(instrumentation.uiAutomation.rootInActiveWindow.let { root -> nodes(root).none { label(it) == "Go ▸" } })
        }
    }

    @Test fun errorsOfferATryAgain() {
        for (dark in listOf(false, true)) {
            val events = CopyOnWriteArrayList<String>()
            show(dark, RoutePanelState.Failed("Route planning is busy, try again later."), events) {
                awaitText("Route planning is busy, try again later.")
                click("Try again")
                assertEquals(listOf("retry"), events.toList())
            }
        }
        show(false, RoutePanelState.NeedDestination, CopyOnWriteArrayList()) {
            awaitText("Tap the map to choose where you're going, or pick a saved place.")
        }
    }
}
