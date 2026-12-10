package `in`.maitri.app.ui

import `in`.maitri.app.tr

import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.AdminPanelSettings
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.google.firebase.auth.FirebaseAuth
import kotlinx.coroutines.tasks.await
import `in`.maitri.app.BuildConfig

/**
 * The safety team's way in from the app: both entry points open the web admin portal (`<API>/admin`) in the browser,
 * where staff sign in with Google. Nothing admin-only runs in the app; the server checks the admin / ops claim on
 * every call, so showing or hiding these is only tidiness.
 *
 * - Sign-in screen: "Safety team? Open the admin portal", for anyone (staff don't need a Maitri account on the phone).
 * - Profile: a "Safety team portal" row, only for an account whose Firebase token has the admin or ops claim.
 */
object AdminPortal {
    fun url(): String? = BuildConfig.API_BASE_URL.trim().trimEnd('/').takeIf { it.startsWith("https://") }?.plus("/admin")

    fun open(context: Context) {
        val url = url() ?: return
        runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }
    }

    /** True when the signed-in account has the admin or ops claim (from the cached ID token; it refreshes hourly). */
    suspend fun isStaff(): Boolean = runCatching {
        val claims = FirebaseAuth.getInstance().currentUser?.getIdToken(false)?.await()?.claims ?: return false
        claims["admin"] == true || claims["ops"] == true
    }.getOrDefault(false)
}

/** Sign-in screen: a quiet link under the terms. Hidden when the build has no API URL (demo builds). */
@Composable
internal fun AdminPortalLoginLink(p: MaitriPalette) {
    if (AdminPortal.url() == null) return
    val context = LocalContext.current
    Text(
        text = tr("Safety team? Open the admin portal"),
        color = p.accent,
        fontSize = 12.sp,
        fontWeight = FontWeight.SemiBold,
        textAlign = TextAlign.Center,
        modifier = Modifier
            .clip(RoundedCornerShape(12.dp))
            .clickable(role = Role.Button, onClickLabel = tr("Opens in your browser")) { AdminPortal.open(context) }
            .padding(horizontal = 12.dp, vertical = 10.dp)
    )
}

/** Profile footer: shown only to admin / ops accounts. */
@Composable
internal fun AdminPortalProfileRow(p: MaitriPalette, uid: String?) {
    if (AdminPortal.url() == null) return
    val context = LocalContext.current
    var staff by remember(uid) { mutableStateOf(false) }
    LaunchedEffect(uid) { staff = uid != null && AdminPortal.isStaff() }
    if (!staff) return
    Row(
        Modifier
            .padding(horizontal = 24.dp, vertical = 8.dp)
            .fillMaxWidth()
            .clip(RoundedCornerShape(16.dp))
            .background(p.surface)
            .clickable(role = Role.Button) { AdminPortal.open(context) }
            .padding(horizontal = 16.dp, vertical = 14.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Box(Modifier.size(32.dp).background(p.background, RoundedCornerShape(9.dp)), contentAlignment = Alignment.Center) {
            Icon(Icons.Rounded.AdminPanelSettings, null, Modifier.size(18.dp), tint = p.accent)
        }
        Spacer(Modifier.width(12.dp))
        Column(Modifier.weight(1f)) {
            Text(tr("Safety team portal"), color = p.primary, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
            Spacer(Modifier.height(2.dp))
            Text(tr("Live incidents and volunteer review. Opens in your browser."), color = p.secondary, fontSize = 11.sp, lineHeight = 14.sp)
        }
        Text("↗", color = p.secondary, fontSize = 16.sp)
    }
}
