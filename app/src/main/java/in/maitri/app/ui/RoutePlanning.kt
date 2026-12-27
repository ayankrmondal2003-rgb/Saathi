package `in`.maitri.app.ui

import `in`.maitri.app.tr
import java.util.Locale
import kotlin.math.abs
import kotlin.math.roundToInt

/** Plan my route: the pure parts (no Compose, no Android), so they are unit-tested on the JVM. */

internal enum class TravelMode(val api: String, val mapsUrl: String) {
    WALK("WALK", "walking"), TWO_WHEELER("TWO_WHEELER", "two-wheeler"), CAR("CAR", "driving");

    fun label(): String = when (this) { WALK -> tr("Walk"); TWO_WHEELER -> tr("Two-wheeler"); CAR -> tr("Car") }

    companion object {
        fun of(value: String?): TravelMode = entries.firstOrNull { it.api == value } ?: WALK
    }
}

/** A point as (latitude, longitude). */
internal data class GeoPoint(val lat: Double, val lng: Double)

/** Line style per route, so routes differ by pattern and not only by colour. */
internal enum class RouteLine { SOLID, DASHED, DOTTED }

internal fun routeLine(index: Int): RouteLine = RouteLine.entries[index.coerceAtLeast(0) % RouteLine.entries.size]

/** "8 min", "1 h 5 min". */
internal fun durationLabel(seconds: Int): String {
    val minutes = ((seconds + 59) / 60).coerceAtLeast(1)
    return if (minutes < 60) tr("{0} min", minutes)
    else if (minutes % 60 == 0) tr("{0} h", minutes / 60) else tr("{0} h {1} min", minutes / 60, minutes % 60)
}

/** "+4 min" against the fastest route; null for the fastest itself or within a minute of it. */
internal fun extraLabel(seconds: Int, fastest: Int): String? {
    val extra = ((seconds - fastest) / 60.0).roundToInt()
    return if (extra < 1) null else tr("+{0} min", extra)
}

/** Points along a line (GeoJSON order, [lng, lat]) at the given fractions of its length, each snapped to a vertex. */
internal fun sampleWaypoints(coordinates: List<List<Double>>, fractions: List<Double>): List<GeoPoint> {
    if (coordinates.size < 3) return emptyList()
    val cumulative = DoubleArray(coordinates.size)
    for (i in 1 until coordinates.size) {
        val a = coordinates[i - 1]; val b = coordinates[i]
        cumulative[i] = cumulative[i - 1] + straightLineMeters(a[1], a[0], b[1], b[0])
    }
    val total = cumulative.last()
    if (total <= 0) return emptyList()
    return fractions.map { f ->
        val target = total * f
        // The interior vertex closest to the target distance (never the start or the end itself).
        val index = (1 until coordinates.size - 1).minByOrNull { abs(cumulative[it] - target) } ?: 1
        GeoPoint(coordinates[index][1], coordinates[index][0])
    }.distinct()
}

/** Waypoints that keep Google Maps on the chosen route: 3 for routes over 2 km, 1 for shorter ones. */
internal fun handOffWaypoints(coordinates: List<List<Double>>, distanceM: Int): List<GeoPoint> =
    sampleWaypoints(coordinates, if (distanceM > 2000) listOf(0.25, 0.5, 0.75) else listOf(0.5))

private fun coord(p: GeoPoint) = "%.6f,%.6f".format(Locale.ROOT, p.lat, p.lng)

/**
 * A Google Maps URLs directions link (free, no API key): from the phone's location to [destination] through
 * [waypoints], starting navigation. Mobile allows at most 3 waypoints, so more are dropped.
 */
internal fun mapsDirectionsUrl(destination: GeoPoint, mode: TravelMode, waypoints: List<GeoPoint>): String {
    val parts = mutableListOf("api=1", "destination=" + coord(destination), "travelmode=" + mode.mapsUrl)
    if (waypoints.isNotEmpty()) parts += "waypoints=" + waypoints.take(3).joinToString("%7C") { coord(it) }
    parts += "dir_action=navigate"
    return "https://www.google.com/maps/dir/?" + parts.joinToString("&")
}

/** The Share my trip duration for a route: the shortest option that covers the trip plus a quarter, else the longest. */
internal fun tripMinutesFor(etaMinutes: Int, options: List<Int> = TRIP_MINUTES): Int =
    options.firstOrNull { it >= etaMinutes * 1.25 } ?: options.last()

/** "22.5726, 88.3639" (or with a space, or from a pasted Google Maps link with @lat,lng) → a point, if valid. */
internal fun parseCoordinates(text: String): GeoPoint? {
    val match = Regex("""(-?\d{1,2}(?:\.\d+)?)\s*,\s*(-?\d{1,3}(?:\.\d+)?)""").find(text.trim()) ?: return null
    val lat = match.groupValues[1].toDoubleOrNull() ?: return null
    val lng = match.groupValues[2].toDoubleOrNull() ?: return null
    return if (lat in -90.0..90.0 && lng in -180.0..180.0) GeoPoint(lat, lng) else null
}

/** India, generously (the server checks the same box). */
internal fun inIndia(p: GeoPoint): Boolean = p.lat in 6.0..37.6 && p.lng in 68.0..97.5

/** A box of about [km] around a point, as the server's "s,w,n,e" bbox (at most 0.3° a side). */
internal fun bboxAround(p: GeoPoint, km: Double = 5.0): String {
    val d = (km / 111.0).coerceAtMost(0.149)
    return "%.5f,%.5f,%.5f,%.5f".format(Locale.ROOT, p.lat - d, p.lng - d, p.lat + d, p.lng + d)
}

/** "2 police · 1 hospital · 1 pharmacy", or null when there are none. */
internal fun safePlaceSummary(counts: Map<String, Int>?): String? {
    if (counts == null) return null
    val parts = listOfNotNull(
        counts["POLICE"]?.takeIf { it > 0 }?.let { if (it == 1) tr("1 police station") else tr("{0} police stations", it) },
        counts["HOSPITAL"]?.takeIf { it > 0 }?.let { if (it == 1) tr("1 hospital") else tr("{0} hospitals", it) },
        counts["PHARMACY"]?.takeIf { it > 0 }?.let { if (it == 1) tr("1 pharmacy (24 h)") else tr("{0} pharmacies (24 h)", it) })
    return parts.takeIf { it.isNotEmpty() }?.joinToString(" · ")
}
