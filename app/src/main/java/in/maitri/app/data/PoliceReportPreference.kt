package `in`.maitri.app.data

import android.content.Context

/**
 * The user's "Report SOS to nearest police station" switch, cached per account so Profile & settings and the
 * SOS-active screen show it without waiting for the network. The server copy (users.police_report_opt_in, via
 * GET/PATCH /api/users/me) is the one that counts: it is read when an SOS starts, and it follows the user to a
 * reinstall or another phone. Default off.
 */
internal object PoliceReportPreference {
    private const val FILE = "maitri_police_report"

    fun get(context: Context, uid: String?): Boolean =
        uid != null && context.getSharedPreferences(FILE, Context.MODE_PRIVATE).getBoolean(uid, false)

    fun set(context: Context, uid: String?, on: Boolean) {
        if (uid == null) return
        context.getSharedPreferences(FILE, Context.MODE_PRIVATE).edit().putBoolean(uid, on).apply()
    }
}
