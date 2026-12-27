package `in`.maitri.app.data

import android.content.Context
import `in`.maitri.app.tr
import `in`.maitri.app.ui.GeoPoint
import `in`.maitri.app.ui.TravelMode
import java.util.Locale

/** Saved places for Plan my route. Stored on this phone only, per account; never sent to Maitri's server. */
enum class SavedPlace { HOME, COLLEGE, WORK;
    fun label(): String = when (this) { HOME -> tr("Home"); COLLEGE -> tr("College"); WORK -> tr("Work") }
}

/**
 * Plan my route settings (Profile → Safety, your way → Plan my route): default travel mode, whether safe places show,
 * the saved places, and whether the "Google Maps may change the route" note was shown. Per account, on this phone.
 */
internal class RoutePreferences(context: Context, private val uid: String) {
    private val prefs = context.applicationContext.getSharedPreferences("route_insights", Context.MODE_PRIVATE)
    private fun key(name: String) = "$uid:$name"

    var mode: TravelMode
        get() = TravelMode.of(prefs.getString(key("mode"), null))
        set(value) { prefs.edit().putString(key("mode"), value.api).apply() }

    var showSafePlaces: Boolean
        get() = prefs.getBoolean(key("safe_places"), true)
        set(value) { prefs.edit().putBoolean(key("safe_places"), value).apply() }

    var handOffNoteShown: Boolean
        get() = prefs.getBoolean(key("handoff_note"), false)
        set(value) { prefs.edit().putBoolean(key("handoff_note"), value).apply() }

    fun place(place: SavedPlace): GeoPoint? = decodePoint(prefs.getString(key("place:" + place.name), null))

    fun setPlace(place: SavedPlace, point: GeoPoint?) {
        prefs.edit().apply { if (point == null) remove(key("place:" + place.name)) else putString(key("place:" + place.name), encodePoint(point)) }.apply()
    }

    fun places(): Map<SavedPlace, GeoPoint> = SavedPlace.entries.mapNotNull { p -> place(p)?.let { p to it } }.toMap()

    companion object {
        fun encodePoint(p: GeoPoint): String = "%.6f,%.6f".format(Locale.ROOT, p.lat, p.lng)
        fun decodePoint(text: String?): GeoPoint? {
            val parts = text?.split(",")?.mapNotNull { it.trim().toDoubleOrNull() } ?: return null
            if (parts.size != 2 || parts[0] !in -90.0..90.0 || parts[1] !in -180.0..180.0) return null
            return GeoPoint(parts[0], parts[1])
        }
    }
}
