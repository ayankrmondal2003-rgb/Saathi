package `in`.maitri.app

import `in`.maitri.app.network.TestIncidentRequest
import `in`.maitri.app.network.clientBuild
import org.junit.Assert.assertEquals
import org.junit.Test

/** The build type sent with every SOS: the server never reports beta or debug SOSes to the police. */
class PoliceReportBuildTest {
    @Test fun debugBuildsAreDebug() {
        assertEquals("debug", clientBuild(debug = true, versionName = "1.0.0"))
        assertEquals("debug", clientBuild(debug = true, versionName = "0.9.5-beta.6"))
    }

    @Test fun betaVersionsAreBeta() {
        assertEquals("beta", clientBuild(debug = false, versionName = "0.9.5-beta.6"))
        assertEquals("beta", clientBuild(debug = false, versionName = "1.0.0-BETA"))
    }

    @Test fun otherReleaseBuildsAreRelease() {
        assertEquals("release", clientBuild(debug = false, versionName = "1.0.0"))
    }

    @Test fun everySosCarriesTheBuild() {
        val json = com.google.gson.Gson().toJson(TestIncidentRequest(test = false, clientBuild = "release"))
        assert(json.contains("\"client_build\":\"release\"")) { json }
    }
}
