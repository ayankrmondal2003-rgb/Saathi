package `in`.maitri.app

import `in`.maitri.app.data.RoutePreferences
import `in`.maitri.app.ui.GeoPoint
import `in`.maitri.app.ui.RouteLine
import `in`.maitri.app.ui.TravelMode
import `in`.maitri.app.ui.bboxAround
import `in`.maitri.app.ui.durationLabel
import `in`.maitri.app.ui.extraLabel
import `in`.maitri.app.ui.handOffWaypoints
import `in`.maitri.app.ui.inIndia
import `in`.maitri.app.ui.mapsDirectionsUrl
import `in`.maitri.app.ui.parseCoordinates
import `in`.maitri.app.ui.routeLine
import `in`.maitri.app.ui.safePlaceSummary
import `in`.maitri.app.ui.sampleWaypoints
import `in`.maitri.app.ui.tripMinutesFor
import org.junit.Assert.*
import org.junit.Test
import java.io.File

/** Plan my route: the pure helpers, plus source checks that keep it free (no Google APIs, no stored trips). */
class RoutePlanningTest {
    private val sources = File("src/main/java/in/maitri/app")

    /** A straight line north from Kolkata, [n] vertices about 111 m apart, in GeoJSON order [lng, lat]. */
    private fun line(n: Int) = (0 until n).map { listOf(88.36, 22.57 + it * 0.001) }

    @Test fun modesMapToTheServerAndToGoogleMapsUrls() {
        assertEquals(listOf("WALK", "TWO_WHEELER", "CAR"), TravelMode.entries.map { it.api })
        assertEquals(listOf("walking", "two-wheeler", "driving"), TravelMode.entries.map { it.mapsUrl })
        assertEquals(TravelMode.CAR, TravelMode.of("CAR"))
        assertEquals(TravelMode.WALK, TravelMode.of(null))
        assertEquals(TravelMode.WALK, TravelMode.of("BICYCLE"))
    }

    @Test fun routesDifferByLinePatternNotOnlyColour() {
        assertEquals(listOf(RouteLine.SOLID, RouteLine.DASHED, RouteLine.DOTTED, RouteLine.SOLID), (0..3).map(::routeLine))
    }

    @Test fun durationsAndExtraTime() {
        assertEquals("1 min", durationLabel(10))
        assertEquals("8 min", durationLabel(480))
        assertEquals("1 h", durationLabel(3600))
        assertEquals("1 h 5 min", durationLabel(3900))
        assertNull(extraLabel(600, 600))
        assertNull(extraLabel(620, 600))
        assertEquals("+4 min", extraLabel(840, 600))
    }

    @Test fun waypointsAreInteriorVerticesAtEvenSpacing() {
        val coords = line(101)
        val points = sampleWaypoints(coords, listOf(0.25, 0.5, 0.75))
        assertEquals(3, points.size)
        assertEquals(22.595, points[0].lat, 1e-9)
        assertEquals(22.62, points[1].lat, 1e-9)
        assertEquals(22.645, points[2].lat, 1e-9)
        assertTrue(points.none { it.lat == 22.57 || it.lat == 22.67 })
        assertTrue(sampleWaypoints(line(2), listOf(0.5)).isEmpty())
        // 3 waypoints for routes over 2 km, 1 for shorter ones.
        assertEquals(3, handOffWaypoints(coords, 11000).size)
        assertEquals(1, handOffWaypoints(line(15), 1500).size)
    }

    @Test fun googleMapsLinkIsTheFreeUrlWithAtMostThreeWaypoints() {
        val to = GeoPoint(22.5726, 88.3639)
        val many = (1..5).map { GeoPoint(22.5 + it / 100.0, 88.3) }
        val url = mapsDirectionsUrl(to, TravelMode.TWO_WHEELER, many)
        assertTrue(url.startsWith("https://www.google.com/maps/dir/?api=1&"))
        assertTrue(url.contains("destination=22.572600,88.363900"))
        assertTrue(url.contains("travelmode=two-wheeler"))
        assertTrue(url.endsWith("&dir_action=navigate"))
        assertEquals(3, url.substringAfter("waypoints=").substringBefore("&").split("%7C").size)
        assertFalse(url.contains("key="))
        assertFalse(mapsDirectionsUrl(to, TravelMode.WALK, emptyList()).contains("waypoints"))
    }

    @Test fun tripDurationCoversTheRoute() {
        assertEquals(15, tripMinutesFor(10))
        assertEquals(30, tripMinutesFor(13))
        assertEquals(60, tripMinutesFor(40))
        assertEquals(120, tripMinutesFor(90))
        assertEquals(120, tripMinutesFor(300))
    }

    @Test fun coordinatesFromTextAndLinks() {
        assertEquals(GeoPoint(22.5726, 88.3639), parseCoordinates("22.5726, 88.3639"))
        assertEquals(GeoPoint(22.5726, 88.3639), parseCoordinates(" 22.5726,88.3639 "))
        assertEquals(GeoPoint(22.5726, 88.3639), parseCoordinates("https://www.google.com/maps/@22.5726,88.3639,15z"))
        assertNull(parseCoordinates("Park Street"))
        assertNull(parseCoordinates("95.0, 88.0"))
        assertTrue(inIndia(GeoPoint(22.57, 88.36)))
        assertFalse(inIndia(GeoPoint(51.5, -0.12)))
    }

    @Test fun safePlacesBoxStaysUnderTheServerLimit() {
        val box = bboxAround(GeoPoint(22.57, 88.36), 3.0).split(",").map { it.toDouble() }
        assertEquals(4, box.size)
        assertTrue(box[2] - box[0] < 0.3 && box[3] - box[1] < 0.3)
        val big = bboxAround(GeoPoint(22.57, 88.36), 100.0).split(",").map { it.toDouble() }
        assertTrue(big[2] - big[0] < 0.3)
    }

    @Test fun safePlaceSummaryIsWordsNotColours() {
        assertNull(safePlaceSummary(null))
        assertNull(safePlaceSummary(mapOf("POLICE" to 0)))
        assertEquals("1 police station · 3 hospitals", safePlaceSummary(mapOf("POLICE" to 1, "HOSPITAL" to 3)))
        assertEquals("2 pharmacies (24 h)", safePlaceSummary(mapOf("PHARMACY" to 2)))
    }

    @Test fun savedPlacesRoundTrip() {
        val p = GeoPoint(22.572645, 88.363892)
        assertEquals(p, RoutePreferences.decodePoint(RoutePreferences.encodePoint(p)))
        assertNull(RoutePreferences.decodePoint(null))
        assertNull(RoutePreferences.decodePoint("nonsense"))
        assertNull(RoutePreferences.decodePoint("120,88"))
    }

    @Test fun noGoogleRoutingOrPlacesApisAndNoTripStorage() {
        val code = listOf("ui/PlanRoute.kt", "ui/RoutePlanning.kt", "network/RouteInsights.kt", "data/RoutePreferences.kt")
            .joinToString("\n") { File(sources, it).readText() }
        for (banned in listOf("maps.googleapis.com", "routes.googleapis.com", "places.googleapis.com", "PlacesClient",
            "openrouteservice.org", "api.heigit.org")) assertFalse(banned, code.contains(banned))
        // Only settings and saved places are written on the phone; start and destination stay in memory.
        val plan = File(sources, "ui/PlanRoute.kt").readText()
        assertFalse(plan.contains("rememberSaveable"))
        assertFalse(plan.contains("StartupCache"))
    }
}
