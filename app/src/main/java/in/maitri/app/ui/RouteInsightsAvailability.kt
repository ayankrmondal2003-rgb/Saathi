package `in`.maitri.app.ui

import android.content.Context
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalContext
import `in`.maitri.app.BuildConfig
import `in`.maitri.app.network.BackendClient
import `in`.maitri.app.network.ExpectedAccount
import `in`.maitri.app.network.TripDestinationDto
import kotlinx.coroutines.flow.MutableStateFlow
import retrofit2.HttpException

/**
 * Whether Plan my route shows: the app flag (beta builds) and the server's ROUTE_INSIGHTS_ENABLED, which answers 404
 * when off. The last answer is remembered on the phone, so Home doesn't jump when it opens; a network error keeps it.
 */
internal object RouteInsightsAvailability {
    private fun prefs(context: Context) = context.applicationContext.getSharedPreferences("route_insights", Context.MODE_PRIVATE)

    fun cached(context: Context, uid: String?): Boolean =
        BuildConfig.ROUTE_INSIGHTS && uid != null && prefs(context).getBoolean("$uid:available", false)

    suspend fun refresh(context: Context, uid: String): Boolean {
        if (!BuildConfig.ROUTE_INSIGHTS || BuildConfig.API_BASE_URL.isBlank()) return false
        val available = try { BackendClient.routes.status(ExpectedAccount(uid)).enabled }
            catch (e: HttpException) { if (e.code() == 404 || e.code() == 403) false else return cached(context, uid) }
            catch (e: kotlinx.coroutines.CancellationException) { throw e }
            catch (_: Exception) { return cached(context, uid) }
        prefs(context).edit().putBoolean("$uid:available", available).apply()
        return available
    }
}

/** Set only by screenshot tests, to show Plan my route's entry points without asking the server. */
internal val LocalRouteInsightsAvailable = androidx.compose.runtime.staticCompositionLocalOf<Boolean?> { null }

@Composable
internal fun rememberRouteInsightsAvailable(uid: String?): Boolean {
    LocalRouteInsightsAvailable.current?.let { return it }
    val context = LocalContext.current
    var available by remember(uid) { mutableStateOf(RouteInsightsAvailability.cached(context, uid)) }
    LaunchedEffect(uid) { uid?.takeIf { it.isNotBlank() }?.let { available = RouteInsightsAvailability.refresh(context, it) } }
    return available
}

/** "Share this route": the destination waits here until Home opens Share my trip with it. */
internal object TripShareHandoff {
    val pending = MutableStateFlow<TripDestinationDto?>(null)
}
