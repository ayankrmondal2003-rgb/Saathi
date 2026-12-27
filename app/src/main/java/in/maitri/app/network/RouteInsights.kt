package `in`.maitri.app.network

import `in`.maitri.app.tr
import com.google.gson.JsonParser
import com.google.gson.annotations.SerializedName
import retrofit2.HttpException
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.Query
import retrofit2.http.Tag
import java.io.IOException

/**
 * Plan my route (server: backend/app/route_insights). Routes come from openrouteservice through Maitri's server; the
 * phone never talks to a routing provider and never holds a provider key. Nothing about a trip is stored.
 */
data class RoutePointDto(val lat: Double, val lng: Double)
data class RouteRequestDto(val origin: RoutePointDto, val destination: RoutePointDto, val mode: String)
data class RouteGeometryDto(val type: String, val coordinates: List<List<Double>>)  // [lng, lat]
data class SafePlaceDto(val id: String, val type: String, val name: String, val phone: String? = null,
    @SerializedName("open_24h") val open24h: Boolean = false, val lat: Double, val lng: Double,
    @SerializedName("distance_m") val distanceM: Int? = null)
data class PlannedRouteDto(val id: String, val labels: List<String> = emptyList(),
    @SerializedName("distance_m") val distanceM: Int, @SerializedName("duration_s") val durationS: Int,
    val mode: String, val geometry: RouteGeometryDto,
    @SerializedName("safe_places") val safePlaces: List<SafePlaceDto>? = null,
    @SerializedName("safe_place_counts") val safePlaceCounts: Map<String, Int>? = null)
data class RouteRegionDto(val status: String = "NONE")
data class RoutesResponseDto(val provider: String, val mode: String, val profile: String? = null,
    val routes: List<PlannedRouteDto> = emptyList(), val region: RouteRegionDto = RouteRegionDto(),
    val notices: List<String> = emptyList(), val attribution: List<String> = emptyList())
data class SafePlacesResponseDto(val places: List<SafePlaceDto> = emptyList(), val truncated: Boolean = false,
    val attribution: List<String> = emptyList())
data class RouteModeDto(val mode: String, val notice: String? = null)
data class RouteStatusDto(val enabled: Boolean, val provider: String, val attribution: List<String> = emptyList(),
    val modes: List<RouteModeDto> = emptyList())

interface RouteInsightsApi {
    /** 404 means the server has Plan my route switched off. */
    @GET("api/route-insights/status") suspend fun status(@Tag expected: ExpectedAccount): RouteStatusDto
    @POST("api/route-insights/routes") suspend fun routes(@Body body: RouteRequestDto, @Tag expected: ExpectedAccount): RoutesResponseDto
    /** bbox = "south,west,north,east", at most 0.3° a side. */
    @GET("api/route-insights/safe-places") suspend fun safePlaces(@Query("bbox") bbox: String, @Tag expected: ExpectedAccount): SafePlacesResponseDto
}

/** What went wrong, in words for the user. The server's own message is used when it sent one (limits, bad points). */
fun routeError(error: Throwable): String = when (error) {
    is HttpException -> serverMessage(error) ?: when (error.code()) {
        400, 422 -> tr("Choose a start and destination in India.")
        404 -> tr("Plan my route isn't available yet.")
        429 -> tr("Route planning is busy, try again later.")
        503 -> tr("Route planning isn't set up yet.")
        504 -> tr("Route planning took too long. Try again.")
        else -> tr("Route planning isn't available right now. Try again later.")
    }
    is IOException -> tr("You're offline. Routes need a connection.")
    else -> tr("Route planning isn't available right now. Try again later.")
}

/** The server's {"detail": {"code", "message"}} message, translated (the English text is the key). */
private fun serverMessage(error: HttpException): String? = runCatching {
    val body = error.response()?.errorBody()?.string() ?: return null
    val detail = JsonParser.parseString(body).asJsonObject.get("detail")
    if (detail != null && detail.isJsonObject) detail.asJsonObject.get("message")?.asString?.let { tr(it) } else null
}.getOrNull()

/**
 * Texts the server sends (error messages and notices), listed so tools/i18n.py gives them translations; the app shows
 * them with tr(text). Keep in step with backend/app/route_insights (api.py, usage.py, providers/ors.py).
 */
@Suppress("unused")
internal val ROUTE_SERVER_TEXTS = listOf(
    `in`.maitri.app.trKey("Route planning is busy, try again later."),
    `in`.maitri.app.trKey("You've reached today's route planning limit. Try again tomorrow."),
    `in`.maitri.app.trKey("Please wait a few seconds before planning another route."),
    `in`.maitri.app.trKey("Plan my route works for places in India only."),
    `in`.maitri.app.trKey("Start and destination are the same place."),
    `in`.maitri.app.trKey("That trip is too long for this travel mode."),
    `in`.maitri.app.trKey("Route planning isn't available right now. Try again later."),
    `in`.maitri.app.trKey("Route planning took too long. Try again."),
    `in`.maitri.app.trKey("Route planning isn't set up yet."),
    `in`.maitri.app.trKey("Two-wheeler uses car roads for now."),
    `in`.maitri.app.trKey("No route found between these places."),
    `in`.maitri.app.trKey("Only one route found."),
    `in`.maitri.app.trKey("Safe places aren't available right now."),
    `in`.maitri.app.trKey("Zoom in to see safe places."),
    `in`.maitri.app.trKey("Safe places are available in India only."),
)
