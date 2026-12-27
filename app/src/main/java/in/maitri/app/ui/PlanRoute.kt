package `in`.maitri.app.ui

import android.Manifest
import android.content.Intent
import android.net.Uri
import android.widget.Toast
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material.icons.outlined.DirectionsCar
import androidx.compose.material.icons.automirrored.outlined.DirectionsWalk
import androidx.compose.material.icons.outlined.EditLocationAlt
import androidx.compose.material.icons.outlined.TwoWheeler
import androidx.compose.material.icons.rounded.Add
import androidx.compose.material.icons.rounded.MyLocation
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.RectangleShape
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.google.android.gms.location.CurrentLocationRequest
import com.google.android.gms.location.LocationServices
import com.google.android.gms.location.Priority
import com.google.android.gms.tasks.CancellationTokenSource
import `in`.maitri.app.R
import `in`.maitri.app.data.RoutePreferences
import `in`.maitri.app.data.SavedPlace
import `in`.maitri.app.location.locationAllowed
import `in`.maitri.app.network.BackendClient
import `in`.maitri.app.network.ExpectedAccount
import `in`.maitri.app.network.PlannedRouteDto
import `in`.maitri.app.network.RoutePointDto
import `in`.maitri.app.network.RouteRequestDto
import `in`.maitri.app.network.RoutesResponseDto
import `in`.maitri.app.network.RouteInsightsApi
import `in`.maitri.app.network.SafePlaceDto
import `in`.maitri.app.network.TripDestinationDto
import `in`.maitri.app.network.routeError
import `in`.maitri.app.tr
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.tasks.await
import kotlinx.coroutines.withTimeoutOrNull

/** What the route panel shows. */
internal sealed interface RoutePanelState {
    data object NeedDestination : RoutePanelState
    data object NeedStart : RoutePanelState
    data object Loading : RoutePanelState
    data class Routes(val response: RoutesResponseDto) : RoutePanelState
    data class Failed(val message: String) : RoutePanelState
}

private enum class PointField { FROM, TO }

internal const val PLAN_ROUTE_PANEL_TAG = "plan-route-panel"
internal const val ROUTE_CARD_TAG = "route-card"

/**
 * Plan my route (Phase 0): the routes openrouteservice finds between two points, with the safe places along each.
 * Go opens the chosen route in the Google Maps app; Share this route starts Share my trip with the destination.
 * Nothing about the trip is kept: the points live in this screen's memory only (saved places stay on the phone).
 */
@Composable
internal fun MaitriPlanRoute(uid: String?, sharing: Boolean, onBack: () -> Unit, onShareRoute: (TripDestinationDto) -> Unit,
                             onSos: () -> Unit, api: RouteInsightsApi = BackendClient.routes, startAt: GeoPoint? = null,
                             goTo: GeoPoint? = null) {
    val p = maitriPalette()
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val prefs = remember(uid) { uid?.let { RoutePreferences(context, it) } }
    var mode by remember { mutableStateOf(prefs?.mode ?: TravelMode.WALK) }
    val showPlaces = remember { prefs?.showSafePlaces ?: true }
    var saved by remember { mutableStateOf(prefs?.places() ?: emptyMap()) }
    var here by remember { mutableStateOf<GeoPoint?>(null) }
    var locating by remember { mutableStateOf(false) }
    var start by remember { mutableStateOf(startAt) }  // null: the phone's location
    var destination by remember { mutableStateOf(goTo) }
    var destinationName by remember { mutableStateOf<String?>(null) }
    var editing by remember { mutableStateOf(PointField.TO) }
    var panel by remember { mutableStateOf<RoutePanelState>(RoutePanelState.NeedDestination) }
    var selected by remember { mutableStateOf<String?>(null) }
    var nearby by remember { mutableStateOf<List<SafePlaceDto>>(emptyList()) }
    var why by remember { mutableStateOf<PlannedRouteDto?>(null) }
    var typing by remember { mutableStateOf<PointField?>(null) }
    var handOff by remember { mutableStateOf<PlannedRouteDto?>(null) }
    var lastRequest by remember { mutableLongStateOf(0L) }
    var attempt by remember { mutableIntStateOf(0) }

    @android.annotation.SuppressLint("MissingPermission") // checked first
    suspend fun locate() {
        if (!context.locationAllowed()) return
        locating = true
        val cancel = CancellationTokenSource()
        try {
            val fix = withTimeoutOrNull(15000) {
                LocationServices.getFusedLocationProviderClient(context).getCurrentLocation(
                    CurrentLocationRequest.Builder().setPriority(Priority.PRIORITY_HIGH_ACCURACY)
                        .setMaxUpdateAgeMillis(60_000).build(), cancel.token).await()
            }
            if (fix != null) here = GeoPoint(fix.latitude, fix.longitude)
        } catch (e: CancellationException) { throw e } catch (_: Exception) { } finally { cancel.cancel(); locating = false }
    }
    val permission = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) {
        if (context.locationAllowed()) scope.launch { locate() }
    }
    LaunchedEffect(Unit) {
        if (startAt != null) return@LaunchedEffect  // a fixed start (screenshots): the phone's location isn't needed
        if (context.locationAllowed()) locate()
        else permission.launch(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION))
    }
    val origin = start ?: here

    // Plan whenever both points and the mode are set, at most once every 3 s (the server's per-account gap).
    LaunchedEffect(origin, destination, mode, attempt) {
        val from = origin
        val to = destination
        when {
            to == null -> { panel = RoutePanelState.NeedDestination; return@LaunchedEffect }
            from == null -> { panel = RoutePanelState.NeedStart; return@LaunchedEffect }
        }
        val account = uid?.let(::ExpectedAccount) ?: return@LaunchedEffect
        panel = RoutePanelState.Loading
        delay(maxOf(300L, 3100L - (System.currentTimeMillis() - lastRequest)))
        lastRequest = System.currentTimeMillis()
        panel = try {
            val response = api.routes(RouteRequestDto(RoutePointDto(from!!.lat, from.lng),
                RoutePointDto(to!!.lat, to.lng), mode.api), account)
            selected = response.routes.firstOrNull()?.id
            RoutePanelState.Routes(response)
        } catch (e: CancellationException) { throw e } catch (e: Exception) { RoutePanelState.Failed(routeError(e)) }
    }
    // Safe places near the start until there are routes (the routes bring their own).
    LaunchedEffect(origin?.let { "%.3f,%.3f".format(java.util.Locale.ROOT, it.lat, it.lng) }) {
        val at = origin ?: return@LaunchedEffect
        val account = uid?.let(::ExpectedAccount) ?: return@LaunchedEffect
        if (!showPlaces || !inIndia(at)) return@LaunchedEffect
        nearby = runCatching { api.safePlaces(bboxAround(at, 3.0), account).places }.getOrDefault(nearby)
    }

    val routes = (panel as? RoutePanelState.Routes)?.response?.routes.orEmpty()
    val places = if (!showPlaces) emptyList() else (if (routes.isNotEmpty()) routes.flatMap { it.safePlaces.orEmpty() } else nearby)
        .distinctBy { it.id }.mapNotNull { it.toMapPlace() }
    val markers = listOfNotNull(origin?.let { MapMarker(it.lat, it.lng, MarkerKind.YOU) },
        destination?.let { MapMarker(it.lat, it.lng, MarkerKind.DESTINATION) })
    val mapRoutes = routes.mapIndexed { i, r ->
        MapRoute(r.id, r.geometry.coordinates.map { GeoPoint(it[1], it[0]) }, routeLine(i), r.id == selected)
    }

    fun setPoint(point: GeoPoint, name: String? = null) {
        if (editing == PointField.FROM) { start = point; editing = PointField.TO }
        else { destination = point; destinationName = name }
    }

    // The map fits its routes into the part the top card and the route panel leave visible.
    val density = androidx.compose.ui.platform.LocalDensity.current
    var topHeight by remember { mutableIntStateOf(0) }
    var panelHeight by remember { mutableIntStateOf(0) }
    val mapPadding = with(density) { PaddingValues(top = topHeight.toDp(), bottom = panelHeight.toDp()) }
    Box(Modifier.fillMaxSize().background(p.background)) {
        MaitriMapCard(markers, Modifier.fillMaxSize(), emptyLabel = tr("Tap the map to choose where you're going"),
            expandable = false, surround = p.background, shape = RectangleShape, routes = mapRoutes, places = places,
            onTap = { setPoint(it) }, onRouteTap = { selected = it }, mapPadding = mapPadding)
        Column(Modifier.fillMaxWidth().onSizeChanged { topHeight = it.height }.statusBarsPadding()
            .padding(horizontal = 16.dp, vertical = 10.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                IconButton(onClick = onBack, Modifier.size(44.dp).background(p.surface, CircleShape)) {
                    Icon(Icons.AutoMirrored.Rounded.ArrowBack, tr("Back"), tint = p.primary)
                }
                Spacer(Modifier.width(12.dp))
                Text(tr("Plan my route"), Modifier.background(p.surface.copy(alpha = 0.92f), RoundedCornerShape(12.dp))
                    .padding(horizontal = 12.dp, vertical = 6.dp), color = p.primary, fontSize = 18.sp, fontWeight = FontWeight.SemiBold)
            }
            Spacer(Modifier.height(10.dp))
            Column(Modifier.fillMaxWidth().background(p.surface, RoundedCornerShape(20.dp)).padding(vertical = 4.dp)) {
                PointRow(p, tr("From"), when {
                    start != null -> tr("Point on the map")
                    here != null -> tr("Your location")
                    locating -> tr("Finding your location…")
                    else -> tr("Tap the map to set your start")
                }, MarkerKind.YOU, editing == PointField.FROM, onSelect = { editing = PointField.FROM },
                    onType = { typing = PointField.FROM },
                    trailing = if (start != null || (here == null && context.locationAllowed())) ({
                        IconButton(onClick = { start = null; editing = PointField.TO; scope.launch { locate() } }, Modifier.size(40.dp)) {
                            Icon(Icons.Rounded.MyLocation, tr("Start from my location"), tint = p.accent)
                        }
                    }) else null)
                HorizontalDivider(Modifier.padding(start = 48.dp, end = 16.dp), color = p.divider)
                PointRow(p, tr("To"), destinationName ?: if (destination != null) tr("Point on the map") else tr("Tap the map to choose"),
                    MarkerKind.DESTINATION, editing == PointField.TO, onSelect = { editing = PointField.TO },
                    onType = { typing = PointField.TO })
            }
            Spacer(Modifier.height(8.dp))
            Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                SavedPlace.entries.forEach { place ->
                    val point = saved[place]
                    SavedPlaceChip(p, place.label(), point != null) {
                        if (point != null) setPoint(point, place.label())
                        else {
                            val here2 = destination
                            if (here2 == null) Toast.makeText(context, tr("Choose a point on the map first, then tap + {0} to save it.", place.label()),
                                Toast.LENGTH_LONG).show()
                            else {
                                prefs?.setPlace(place, here2); saved = prefs?.places() ?: saved
                                destinationName = place.label()
                                Toast.makeText(context, tr("Saved as {0}, on this phone only.", place.label()), Toast.LENGTH_SHORT).show()
                            }
                        }
                    }
                }
            }
        }
        RoutePanel(p, panel, mode, selected, sharing, showPlaces,
            Modifier.align(Alignment.BottomCenter).heightIn(max = (LocalConfiguration.current.screenHeightDp * 0.4f).dp)  // leaves the map room for the routes
                .onSizeChanged { panelHeight = it.height },
            onMode = { mode = it }, onSelect = { selected = it }, onGo = { route ->
                if (prefs?.handOffNoteShown == true) openRoute(context, route, destination, mode) else handOff = route
            }, onShare = { route ->
                val to = destination ?: return@RoutePanel
                onShareRoute(TripDestinationDto(to.lat, to.lng, (route.durationS + 59) / 60, mode.api))
            }, onWhy = { why = it }, onRetry = { lastRequest = 0; attempt++ })
    }

    why?.let { route ->
        val response = (panel as? RoutePanelState.Routes)?.response
        WhyThisRouteSheet(p, route, response, onDismiss = { why = null }, onSos = { why = null; onSos() })
    }
    handOff?.let { route ->
        AlertDialog(modifier = Modifier.dialogEnter(), onDismissRequest = { handOff = null }, containerColor = p.surface,
            titleContentColor = p.primary, textContentColor = p.secondary,
            title = { Text(tr("Open in Google Maps")) },
            text = { Text(tr("Google Maps may change the route while you travel. Maitri can't see the route there. Keep Share my trip on if you want your circle to follow.")) },
            confirmButton = { TextButton(onClick = {
                prefs?.handOffNoteShown = true; handOff = null; openRoute(context, route, destination, mode)
            }) { Text(tr("Open Google Maps"), color = p.accent, fontWeight = FontWeight.SemiBold) } },
            dismissButton = { TextButton(onClick = { handOff = null }) { Text(tr("Cancel"), color = p.accent) } })
    }
    typing?.let { field ->
        CoordinatesDialog(p, onDismiss = { typing = null }) { point ->
            editing = field; setPoint(point); typing = null
        }
    }
}

private fun SafePlaceDto.toMapPlace(): MapPlace? {
    val kind = when (type) { "POLICE" -> PlaceKind.POLICE; "HOSPITAL" -> PlaceKind.HOSPITAL; "PHARMACY" -> PlaceKind.PHARMACY; else -> return null }
    return MapPlace(id, lat, lng, kind, name)
}

/** Go ▸: the Google Maps app with the route's waypoints; any maps app with the destination when Maps isn't there. */
private fun openRoute(context: android.content.Context, route: PlannedRouteDto, destination: GeoPoint?, mode: TravelMode) {
    val to = destination ?: return
    val url = mapsDirectionsUrl(to, mode, handOffWaypoints(route.geometry.coordinates, route.distanceM))
    try {
        context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)).setPackage("com.google.android.apps.maps")
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    } catch (_: android.content.ActivityNotFoundException) {
        if (!openNavigation(context, to.lat, to.lng))
            Toast.makeText(context, tr("No maps app found on this phone."), Toast.LENGTH_LONG).show()
    }
}

@Composable
private fun PointRow(p: MaitriPalette, label: String, value: String, kind: MarkerKind, active: Boolean, onSelect: () -> Unit,
                     onType: () -> Unit, trailing: (@Composable () -> Unit)? = null) {
    Row(Modifier.fillMaxWidth().heightIn(min = 52.dp).clip(RoundedCornerShape(16.dp))
        .background(if (active) p.subtle else Color.Transparent)
        .clickable(role = Role.Button, onClickLabel = tr("Choose on the map"), onClick = onSelect)
        .semantics { selected = active }
        .padding(start = 16.dp, end = 4.dp), verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.size(14.dp).background(if (kind == MarkerKind.YOU) Color(0xFF1A73E8) else Color.White, CircleShape)
            .border(if (kind == MarkerKind.YOU) 2.dp else 3.5.dp, if (kind == MarkerKind.YOU) Color.White else Color(0xFFC91F59), CircleShape))
        Spacer(Modifier.width(18.dp))
        Column(Modifier.weight(1f).padding(vertical = 6.dp)) {
            Text(label, color = p.secondary, fontSize = 11.sp)
            Text(value, color = p.primary, fontSize = 14.sp, fontWeight = FontWeight.Medium, maxLines = 1, overflow = TextOverflow.Ellipsis)
            if (active) Text(tr("Tap the map to set"), color = p.accent, fontSize = 10.sp)
        }
        trailing?.invoke()
        IconButton(onClick = onType, Modifier.size(40.dp)) {
            Icon(Icons.Outlined.EditLocationAlt, tr("Enter coordinates for {0}", label), tint = p.secondary)
        }
    }
}

@Composable
private fun SavedPlaceChip(p: MaitriPalette, label: String, isSaved: Boolean, onClick: () -> Unit) {
    Row(Modifier.heightIn(min = 36.dp).background(p.surface, CircleShape)
        .border(1.dp, if (isSaved) p.accent else p.divider, CircleShape).clip(CircleShape)
        .clickable(role = Role.Button, onClick = onClick).padding(horizontal = 14.dp),
        verticalAlignment = Alignment.CenterVertically) {
        if (!isSaved) Icon(Icons.Rounded.Add, null, Modifier.size(16.dp), tint = p.accent)
        Text(if (isSaved) label else tr("Save {0}", label), Modifier.semantics {
            contentDescription = if (isSaved) tr("Go to {0}", label) else tr("Save the destination as {0}", label)
        }, color = if (isSaved) p.accent else p.secondary, fontSize = 12.sp, fontWeight = FontWeight.Medium)
    }
}

/** The bottom panel: mode chips, then the state (hint, loading, error) or the route cards. */
@Composable
internal fun RoutePanel(p: MaitriPalette, state: RoutePanelState, mode: TravelMode, selected: String?, sharing: Boolean,
                        showPlaces: Boolean, modifier: Modifier = Modifier, onMode: (TravelMode) -> Unit,
                        onSelect: (String) -> Unit, onGo: (PlannedRouteDto) -> Unit, onShare: (PlannedRouteDto) -> Unit,
                        onWhy: (PlannedRouteDto) -> Unit, onRetry: () -> Unit) {
    Column(modifier.fillMaxWidth().testTag(PLAN_ROUTE_PANEL_TAG)
        .background(p.surface, RoundedCornerShape(topStart = 24.dp, topEnd = 24.dp))
        .navigationBarsPadding().padding(start = 16.dp, end = 16.dp, top = 14.dp, bottom = 10.dp)) {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.horizontalScroll(rememberScrollState())) {
            TravelMode.entries.forEach { m -> ModeChip(p, m, m == mode) { onMode(m) } }
        }
        if (mode == TravelMode.TWO_WHEELER) Text(tr("Two-wheeler uses car roads for now."), Modifier.padding(top = 6.dp),
            color = p.secondary, fontSize = 11.sp)
        Spacer(Modifier.height(10.dp))
        Column(Modifier.weight(1f, fill = false).verticalScroll(rememberScrollState())
            .semantics { liveRegion = LiveRegionMode.Polite }) {
            when (state) {
                RoutePanelState.NeedDestination -> PanelNote(p, tr("Tap the map to choose where you're going, or pick a saved place."))
                RoutePanelState.NeedStart -> PanelNote(p, tr("Allow location, or tap From and then the map, to set where you start."))
                RoutePanelState.Loading -> Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.padding(vertical = 10.dp)) {
                    CircularProgressIndicator(Modifier.size(20.dp), color = p.accent, strokeWidth = 2.dp)
                    Spacer(Modifier.width(12.dp))
                    Text(tr("Finding routes…"), color = p.secondary, fontSize = 13.sp)
                }
                is RoutePanelState.Failed -> Column {
                    PanelNote(p, state.message, accent = true)
                    TextButton(onClick = onRetry) { Text(tr("Try again"), color = p.accent, fontWeight = FontWeight.SemiBold) }
                }
                is RoutePanelState.Routes -> {
                    val response = state.response
                    if (response.routes.isEmpty()) PanelNote(p, tr("No route found between these places. Try a point on a nearby road."), accent = true)
                    else {
                        if (response.region.status == "NONE") Text(tr("No past-report data for this area. Routes and safe places only."),
                            Modifier.padding(bottom = 8.dp), color = p.secondary, fontSize = 11.sp)
                        response.notices.filter { it != "Two-wheeler uses car roads for now." }.forEach {
                            Text(tr(it), Modifier.padding(bottom = 6.dp), color = p.secondary, fontSize = 11.sp)
                        }
                        val fastest = response.routes.minOf { it.durationS }
                        response.routes.forEachIndexed { index, route ->
                            RouteCard(p, route, index, fastest, route.id == selected, sharing, showPlaces,
                                onSelect = { onSelect(route.id) }, onGo = { onGo(route) }, onShare = { onShare(route) },
                                onWhy = { onWhy(route) })
                            Spacer(Modifier.height(10.dp))
                        }
                        Text(response.attribution.joinToString(" · "), color = p.secondary, fontSize = 9.sp, lineHeight = 12.sp)
                    }
                }
            }
        }
    }
}

@Composable
private fun PanelNote(p: MaitriPalette, text: String, accent: Boolean = false) {
    Text(text, Modifier.padding(vertical = 8.dp), color = if (accent) p.accent else p.secondary, fontSize = 13.sp, lineHeight = 18.sp)
}

@Composable
private fun ModeChip(p: MaitriPalette, mode: TravelMode, on: Boolean, onClick: () -> Unit) {
    val icon = when (mode) { TravelMode.WALK -> Icons.AutoMirrored.Outlined.DirectionsWalk; TravelMode.TWO_WHEELER -> Icons.Outlined.TwoWheeler
        TravelMode.CAR -> Icons.Outlined.DirectionsCar }
    Row(Modifier.heightIn(min = 40.dp).clip(CircleShape).background(if (on) p.accent else Color.Transparent, CircleShape)
        .border(1.dp, if (on) p.accent else p.divider, CircleShape)
        .clickable(role = Role.RadioButton, onClick = onClick).semantics { selected = on }
        .padding(horizontal = 14.dp), verticalAlignment = Alignment.CenterVertically) {
        Icon(icon, null, Modifier.size(18.dp), tint = if (on) p.onAccent else p.accent)
        Spacer(Modifier.width(6.dp))
        Text(mode.label(), color = if (on) p.onAccent else p.primary, fontSize = 13.sp, fontWeight = FontWeight.Medium)
    }
}

/** A small sample of the route's line style, so routes differ by pattern and not only by colour. */
@Composable
private fun LineSample(p: MaitriPalette, line: RouteLine, selected: Boolean) {
    val color = if (selected) p.accent else p.secondary
    Canvas(Modifier.size(width = 30.dp, height = 10.dp)) {
        val y = size.height / 2
        val width = 3.dp.toPx()
        val effect = when (line) {
            RouteLine.SOLID -> null
            RouteLine.DASHED -> PathEffect.dashPathEffect(floatArrayOf(width * 2.4f, width * 1.4f))
            RouteLine.DOTTED -> PathEffect.dashPathEffect(floatArrayOf(0.1f, width * 1.8f))
        }
        drawLine(color, Offset(width, y), Offset(size.width - width, y), strokeWidth = width, cap = StrokeCap.Round, pathEffect = effect)
    }
}

@Composable
private fun RouteCard(p: MaitriPalette, route: PlannedRouteDto, index: Int, fastest: Int, isSelected: Boolean, sharing: Boolean,
                      showPlaces: Boolean, onSelect: () -> Unit, onGo: () -> Unit, onShare: () -> Unit, onWhy: () -> Unit) {
    val title = if ("FASTEST" in route.labels) tr("Fastest") else tr("Route {0}", index + 1)
    val time = durationLabel(route.durationS)
    val extra = extraLabel(route.durationS, fastest)
    val places = if (showPlaces) safePlaceSummary(route.safePlaceCounts) else null
    val summary = listOfNotNull(title, time, distanceLabel(route.distanceM.toDouble()), extra, places).joinToString(", ")
    Column(Modifier.fillMaxWidth().testTag(ROUTE_CARD_TAG).clip(RoundedCornerShape(18.dp))
        .background(if (isSelected) p.subtle else p.background)
        .border(if (isSelected) 2.dp else 1.dp, if (isSelected) p.accent else p.divider, RoundedCornerShape(18.dp))
        .clickable(role = Role.RadioButton, onClick = onSelect)
        .semantics(mergeDescendants = false) { this.selected = isSelected; contentDescription = summary }
        .padding(14.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            LineSample(p, routeLine(index), isSelected)
            Spacer(Modifier.width(8.dp))
            Text(title, Modifier.background(p.card, RoundedCornerShape(8.dp)).padding(horizontal = 8.dp, vertical = 2.dp),
                color = p.accent, fontSize = 11.sp, fontWeight = FontWeight.SemiBold)
            Spacer(Modifier.weight(1f))
            extra?.let { Text(it, color = p.secondary, fontSize = 12.sp) }
        }
        Spacer(Modifier.height(8.dp))
        Text(time + " · " + distanceLabel(route.distanceM.toDouble()), color = p.primary, fontSize = 17.sp, fontWeight = FontWeight.SemiBold)
        if (showPlaces) Text(places ?: tr("No safe places listed near this route"), Modifier.padding(top = 2.dp),
            color = p.secondary, fontSize = 12.sp)
        if (isSelected) {
            Spacer(Modifier.height(10.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                val go: @Composable () -> Unit = { Text(tr("Go ▸"), fontWeight = FontWeight.SemiBold) }
                val share: @Composable () -> Unit = { Text(tr("Share this route"), fontWeight = FontWeight.SemiBold, maxLines = 1) }
                if (sharing) {
                    Button(onClick = onShare, colors = ButtonDefaults.buttonColors(containerColor = p.accent, contentColor = p.onAccent),
                        modifier = Modifier.heightIn(min = 44.dp)) { share() }
                    OutlinedButton(onClick = onGo, border = BorderStroke(1.dp, p.accent), modifier = Modifier.heightIn(min = 44.dp),
                        colors = ButtonDefaults.outlinedButtonColors(contentColor = p.accent)) { go() }
                } else {
                    Button(onClick = onGo, colors = ButtonDefaults.buttonColors(containerColor = p.accent, contentColor = p.onAccent),
                        modifier = Modifier.heightIn(min = 44.dp)) { go() }
                    OutlinedButton(onClick = onShare, border = BorderStroke(1.dp, p.accent), modifier = Modifier.heightIn(min = 44.dp),
                        colors = ButtonDefaults.outlinedButtonColors(contentColor = p.accent)) { share() }
                }
            }
            TextButton(onClick = onWhy, contentPadding = PaddingValues(horizontal = 4.dp)) {
                Text(tr("Why this route?"), color = p.accent, fontSize = 13.sp)
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun WhyThisRouteSheet(p: MaitriPalette, route: PlannedRouteDto, response: RoutesResponseDto?, onDismiss: () -> Unit,
                              onSos: () -> Unit) {
    val context = LocalContext.current
    val all = response?.routes.orEmpty()
    val fastest = all.minOfOrNull { it.durationS } ?: route.durationS
    ModalBottomSheet(onDismissRequest = onDismiss, containerColor = p.surface) {
        Column(Modifier.padding(start = 24.dp, end = 24.dp, bottom = 28.dp).verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text(tr("Why this route?"), color = p.primary, fontSize = 18.sp, fontWeight = FontWeight.SemiBold)
            Text(if (route.durationS == fastest) tr("Fastest of {0} routes.", all.size.coerceAtLeast(1))
                else tr("{0} longer than the fastest route.", durationLabel(route.durationS - fastest)), color = p.primary, fontSize = 14.sp)
            Text(tr("Past reports: no past-report data for this area yet, so routes are compared by time only. Fewer reports would never mean a place is safe."),
                color = p.secondary, fontSize = 13.sp, lineHeight = 18.sp)
            val near = route.safePlaces.orEmpty()
            if (near.isNotEmpty()) {
                Text(tr("Safe places along this route"), color = p.primary, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
                near.take(6).forEach { place ->
                    val kind = place.toMapPlace()?.kind
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        if (kind != null) Icon(painterResource(placeIcon(kind)), null, Modifier.size(18.dp), tint = p.accent)
                        Spacer(Modifier.width(8.dp))
                        Text(listOfNotNull(place.name, place.distanceM?.let { tr("within {0} m", it) }).joinToString(" · "),
                            color = p.secondary, fontSize = 13.sp, maxLines = 2)
                    }
                }
            }
            response?.notices?.forEach { Text(tr(it), color = p.secondary, fontSize = 12.sp) }
            Text(tr("Routes come from OpenStreetMap data and can miss paths, closures or works. Use your own judgement."),
                color = p.secondary, fontSize = 12.sp, lineHeight = 16.sp)
            Text(response?.attribution.orEmpty().joinToString(" · "), color = p.secondary, fontSize = 10.sp, lineHeight = 13.sp)
            Spacer(Modifier.height(4.dp))
            Button(onClick = onSos, Modifier.fillMaxWidth().heightIn(min = 50.dp),
                colors = ButtonDefaults.buttonColors(containerColor = Color(0xFFC91F59), contentColor = Color.White)) {
                Text(tr("In danger? Hold SOS"), fontWeight = FontWeight.SemiBold)
            }
            OutlinedButton(onClick = { runCatching { context.startActivity(Intent(Intent.ACTION_DIAL, Uri.parse("tel:112"))) } },
                Modifier.fillMaxWidth().heightIn(min = 48.dp), border = BorderStroke(1.dp, p.accent),
                colors = ButtonDefaults.outlinedButtonColors(contentColor = p.accent)) { Text(tr("Call 112")) }
        }
    }
}

@Composable
private fun CoordinatesDialog(p: MaitriPalette, onDismiss: () -> Unit, onPoint: (GeoPoint) -> Unit) {
    var text by remember { mutableStateOf("") }
    val point = parseCoordinates(text)
    val error = when {
        text.isBlank() -> null
        point == null -> tr("Enter latitude, longitude, for example 22.5726, 88.3639")
        !inIndia(point) -> tr("Choose a place in India.")
        else -> null
    }
    AlertDialog(modifier = Modifier.dialogEnter(), onDismissRequest = onDismiss, containerColor = p.surface,
        titleContentColor = p.primary, textContentColor = p.secondary,
        title = { Text(tr("Enter coordinates")) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(tr("Paste coordinates or a Google Maps link."), fontSize = 13.sp)
                OutlinedTextField(text, { text = it.take(300) }, singleLine = true, placeholder = { Text("22.5726, 88.3639") },
                    isError = error != null, supportingText = error?.let { { Text(it) } })
            }
        },
        confirmButton = { TextButton(enabled = point != null && error == null, onClick = { point?.let(onPoint) }) {
            Text(tr("Use this point"), color = p.accent, fontWeight = FontWeight.SemiBold) } },
        dismissButton = { TextButton(onClick = onDismiss) { Text(tr("Cancel"), color = p.accent) } })
}
