# Maitri beta test report

Build: `0.9.0-beta.1` (versionCode 900), signed release APK, R8 on, Inter typeface.
Server: Render Free, branch `beta-complete`, `ENVIRONMENT=beta`, Neon + R2.

## Devices

| Device | Model | Android | OpenGL ES | Notes |
|---|---|---|---|---|
| A | Samsung Galaxy F62 (SM-E625F) | 14 | 3.2 | One UI |
| B | Xiaomi/Redmi 22041216I | 14 | — | HyperOS 2.0, text size 150%, enlarged display size |
| Emulator | Pixel 10 Pro (API 37 image) | 17 | 3.0 | Design-width captures (390 dp) |
| Emulator | Maitri_API26 (Google Play image, x86) | 8.0 (API 26) | 2.0 | The app's minimum Android version |

## Responder history, screen 07 map, Google Maps: 2026-11-26/27 (night)

Build: release from `responder-history-and-maps` (versionName still `0.9.4-beta.5`, not bumped, not uploaded) on B;
a local debug build on A whose SOS goes out as a **practice** SOS (a switch used only for this run, never committed).
Server: Render, `master` at `1330b16` then `f43780d` (migration 0019, practice count). Backend suite: 198 passed.

Phone A = person in need (Samsung SM-E625F, light). Phone B = volunteer (Xiaomi 22041216I, large text; light, then
dark). Every SOS was a practice SOS from A, whose circle is empty; B was the only volunteer who answered. No SMS was
composed. A's Safety PIN was typed by the owner. B was driven by hand (HyperOS blocks adb input even with "USB
debugging (Security settings)" on), with screenshots over adb. "Before" = 0.9.4-beta.5 as installed.

### Results

| # | Check | Result |
|---|---|---|
| 1 | Before: Recent requests on 0.9.4-beta.5 | ❌ five identical "Resume responder journey" buttons, still there after the SOS ended |
| 2 | Before: screen 07 opened from the Inbox | ❌ grey/white blobs half outside the map card; raw coordinates on "Person in need" |
| 3 | Notification → 06 → Accept → 07 | ✅ 06 shows only "Within 500 m of you" and a circle around B, no pin; 07 map on its card |
| 4 | Inbox → request → Accept → 07 | ✅ no blobs, rounded corners; "≈ 10 m away · approx. 1 min walk", "Last updated 5 s ago" |
| 5 | Locked phone: notification → unlock → Accept → 07 (dark) | ✅ with full-screen alerts off on B, Maitri fell back to a lock-screen notification as designed |
| 5b | Locked phone, full-screen request → Accept → unlock → 07 (dark) | ✅ after allowing full-screen notifications, "Show on lock screen" and background pop-ups on B: the full-screen request (band only, countdown, Accept / Decline / Silence) appeared over the lock screen |
| 6 | Responder tab "New request" card → Accept → 07 (dark) | ✅ |
| 7 | App restart / history card → 07 | covered by `JourneyEntryPointsScreenshotTest` (all entry points, light/dark) |
| 8 | A ends with the PIN while B is on 07 | ✅ green "Incident resolved. Thank you for helping", then the Responder tab (light and dark) |
| 9 | A ends with the PIN while B looks at Recent requests | ✅ the Active card turned into green "Incident resolved · person marked safe" within ~2 s, no refresh |
| 10 | Decline | ✅ grey "Declined", "You declined", only the band ("Under 500 m away") |
| 11 | Missed (request expired before B answered) | ✅ grey "Missed", "Not answered in time", band only |
| 12 | History: summary, groups, filters | ✅ "You've helped 4 times · Resolved 4 · + 5 practice"; Today / Yesterday; Declined & missed filter |
| 13 | Opening and closing a card's summary | ✅ no card stays grey afterwards |
| 14 | Map: drag, Re-centre, zoom, full screen, Copy location | ✅ the page doesn't scroll while dragging the map; full screen clears the navigation bar |
| 15 | Map with location permission off (A) | ✅ "Allow location to see where you are" card |
| 16 | Map offline (A: airplane mode, Wi-Fi off, fresh start) | ✅ map from Google's cache, blue dot and 1 km circle |
| 17 | Light and dark styles | ✅ soft light, Maitri dark; no Map ID |
| 18 | Release build (R8 on) | ✅ all of the above on B ran the R8 release build; no extra keep rules needed |
| 19 | Timed out / orphaned SOS (12 h) and paging past 20 | not on the phones (needs 12 h / 20+ SOSes); covered by the backend tests (`test_responder_history.py`) |
| 20 | Screenshot tests on A | ✅ `ResponderHistoryScreenshotTest`: Recent requests and History, light/dark, 360/600 dp, text 100/130 %, pill one line |

### Bugs found and fixed in this run

| Bug | Cause | Fix |
|---|---|---|
| Blobs around the 07/08 map (the reported bug) | The 07/08 (and 06) artwork still drew the illustrative map; its roads have round line caps that stuck 7.5 units past the card once the SVG's clip was lost in the vector conversion. Not a SurfaceView timing problem as first assumed in `96db297` | Illustrative map removed from the artwork (`08f8416`, `c71928f`) |
| All maps grey | The new Maps key was rejected (Authorization failure) | Fixed in the Cloud console by the owner |
| After "Incident resolved" B landed on Home | 07's guard popped the back stack during its exit animation | Guard only acts while 07 is current (`c71928f`) |
| 06 lines overlapping, 07 lines clipped at large text | Fixed-height labels | `c71928f` |
| Recent requests ran together in one white card; pill wrapped | Cards inside a card; long pill text | Separate cards like History; one-line pill (`72c95b6`) |
| Card stayed grey after closing its summary | Focus/ripple highlight | Press scale only while pressed (`72c95b6`) |
| Full-screen map under the navigation buttons | No inset padding | `0e2d68f` |
| Device tests didn't compile | New screen 06 parameters first in the list | `fd107f3` |

### Screenshots

Before → after, Recent requests (B): ![](docs/beta-test/rh-recent-before-after.jpg)
Before → after, screen 07 from the Inbox: ![](docs/beta-test/rh-07-inbox-before-after.jpg)
Screen 06 area map (B) and screen 08 with a responder (A): ![](docs/beta-test/rh-06-08-after.jpg)
Full-screen request over the lock screen, then 07 (dark): ![](docs/beta-test/rh-fullscreen-lockscreen-accept.jpg)
07 from the lock screen and from the Responder tab (dark): ![](docs/beta-test/rh-07-lockscreen-tab-dark.jpg)
End of SOS on B: 07 → banner → Responder tab (dark): ![](docs/beta-test/rh-banner-return-dark.jpg)
Live update of the Recent requests card (dark): ![](docs/beta-test/rh-live-update-dark.jpg)
History summary and Declined & missed filter: ![](docs/beta-test/rh-history-filter-summary.jpg)
Map: dragged (Re-centre shown) and full screen: ![](docs/beta-test/rh-map-interaction.jpg)
Map: location permission off, offline: ![](docs/beta-test/rh-map-location-off-offline.jpg)
Screenshot test, 360 dp at 130 % text, light and dark: ![](docs/beta-test/rh-screenshot-test-360-x13.jpg)

### Open

- The Maps key appeared once in a chat log during debugging; it is restricted to the app and the Maps SDK. Rotate it
  if you prefer.
- Translations for the new texts are machine-drafted and need native review.

## Responder alert tests, 2026-11-24/25 (night)

Phone A = person in need (Samsung SM-E625F). Phone B = volunteer (Xiaomi 22041216I, HyperOS), the only approved
volunteer, and also in A's circle. Server: Render, `master` after PR #4 (merge of `beta-complete`), `ENVIRONMENT=beta`.
Every SOS was real (beta mode) and reached only these two test accounts: confirmed in /admin that B is the only
approved volunteer, and A's only contact ("Ma") is B's account. No SMS was composed. Timings are from the SOS hold
starting on A to Android's `notification_alert` event on B.

### Pre-checks

| Check | Result |
|---|---|
| Server `/ready`, deployed `master` with PR #4, `ENVIRONMENT=beta` | ✅ |
| B: notifications allowed; SOS channel `urgent_sos_v2_steady` importance 4, sound + vibration | ✅ |
| B: battery optimisation exempt (deviceidle whitelist), standby bucket 5 | ✅ after fixing (was bucket 40 "rare") |
| B: location "Allow all the time" (new in this build) | ✅ |
| B: full-screen alerts allowed (Android 14 `USE_FULL_SCREEN_INTENT`) | ❌ off by default; see open items |
| A: precise location, location services on | ✅ |
| Same build on both phones | ✅ after updating B |
| B: old pre-Maitri app (`com.example.surakshanet`) registered for the same account | ❌ removed (it showed sample data and duplicated every alert) |

### Results (after the fixes below were deployed)

| Test | B's state | Circle alert | Volunteer request | Sound | Vibration | Screen | Result |
|---|---|---|---|---|---|---|---|
| 1 | Maitri in background, home screen | ~5 s | ~9–11 s, heads-up "Someone needs help · Under 500 m away" | ✅ | circle ✅ / request ❌ | on | ✅ |
| 2 | Maitri swiped out of Recents (process dead, not force-stopped) | ~6 s | ~10 s | ✅ | circle ✅ / request ❌ | on | ✅ |
| 3 | Screen off 60 s, forced deep Doze, process dead | 8.9 s | 12.3 s | ✅ | circle ✅ / request ❌ | **did not wake** | ⚠️ delivered with sound; no screen wake |
| 4 | Accept → live location | — | screen 06: "Under 500 m", no coordinates | — | — | — | ✅ accept, live position on B, "1 responder accepted" on A, B clears when SOS ends |

Pushes are sent with FCM `priority=high` (`outbox_worker.py`), which is why they arrive through Doze.

![Test 1 heads-up and screen 06](docs/beta-test/responder-t1-t4-request.jpg)

![Test 4 accepted](docs/beta-test/responder-t4-accepted.jpg)

![Test 4 live location and end](docs/beta-test/responder-t4-live-and-end.jpg)

### Failures found, root causes and fixes

1. **Volunteers were only reachable with the Responder tab open** (Test 1 failed, accept refused in Test 4). The app
   reported a volunteer's location only from that tab, and the server invited only volunteers with a fix under 2 minutes
   old. Fixed (`6f1cd52`, `03a4012`): the server uses the last location up to 30 minutes old to choose whom to invite;
   the app reports it when Maitri opens, every 15 minutes in the background for volunteers who allow "all the time",
   and right before Accept.
2. **The request said "Nearby SOS simulation"** for a real SOS. Fixed: "Someone needs help · Under 500 m away · Tap to
   respond if you can do so safely."; "Practice SOS nearby" only for test SOS (invitations now carry `is_test`).
3. **The old pre-Maitri app on B** received the same pushes and showed hard-coded sample data ("Kolkata, Sector V").
   Uninstalled with the owner's permission.
4. Close-together markers zoomed the map past street level, and "Medical notes ›" overlapped the coordinates at 150%
   text on screen 07. Fixed (in the next build).

### Follow-up, 2026-11-25 morning

- **Screen wake and vibration confirmed** with B as a pure volunteer (A's circle emptied): B's screen switched on and
  Maitri opened over the lock screen 0.1 s after the request (full-screen alerts allowed in the new Responder card);
  the request logged buzz=1, beep=1. The missing vibration earlier was the overlap with the circle alert.
- **SOS stuck on "Connecting…" for 11 minutes (fixed).** Cause: an SOS still open when an update force-stopped
  Maitri left a saved session marked "shared" whose server confirmation lived only in memory; `canStart()` then
  refused to restart tracking until the server re-confirmed it, and nothing restarted the send loop. The same happens
  after a reboot or a dead battery mid-SOS. Fix: while an SOS waits for its server incident, Home restarts the sync and
  tracking every 5 s; the send loop retries every 5 s (not doubling waits) for two minutes before WorkManager takes
  over; after 20 s the screen says "Still trying to reach Maitri… If you need help now, call 112."; the server now
  logs failed `POST /api/incidents`. Verified on phone A: SOS open → update installed over it (force-stop) → SOS held
  again → "SOS is active" in 6 s with the location service running.
- The server was kept awake by the cron-job.org keep-alive, so the server wasn't the cause.

### Open

- **Screen wake:** fixed by asking volunteers to allow full-screen alerts (Android 14 default is off); confirmed above.
- **Request vibration:** only missing when the request overlaps the circle alert's vibration (someone who is both in
  the circle and a volunteer); a pure volunteer gets sound and vibration.
- **Stale request:** fixed; requests clear when the SOS ends (circle members) or the invitation expires (5 min).
- **Measurement note:** `cmd notification cancel_all` does nothing on MIUI, so detection uses `notification_alert`
  events, not the shade.

## Device matrix, 2026-11-24 (evening)

| Check | Samsung A (Android 14) | API 26 emulator (Android 8.0) | API 37 emulator |
|---|---|---|---|
| Release build installs and launches | ✅ | ✅ | ✅ |
| Instrumented suite (24 tests) | ✅ **24/24** | ⚠️ 11/24: the other 13 can't read the screen through accessibility on this image (test-harness limit; screenshots below show the screens work) | ✅ 24/24 (before the OpenGL switch) |
| All 14 screens, light and dark | ✅ | ✅ | ✅ |
| All 14 screens at 150% text | ✅ | — | ✅ |
| All 14 screens in Hindi (normal and 150%) | ✅ | — | ✅ |
| Live map (screens 07, 08) | ✅ | ✅ fallback card (no OpenGL ES 3.0) | ✅ |
| Phone left as it was (release build, signed in, stay-awake restored) | ✅ | — | — |

How the Samsung run was done: the debug and test APKs were signed with the upload key (`-PsignDebugWithUpload=true`) and
installed over the release build, so nothing was uninstalled and the account stayed signed in. Tests ran with
`am instrument` (Gradle's connected task uninstalls the app afterwards). Afterwards the release build was installed
again the same way and the app's language and the phone's stay-awake setting were restored.

No SOS was created during the device matrix. The instrumented tests never contact the server: the SOS test uses a
stand-in callback, and the screen captures use fake account IDs that the network client refuses to send for. No
contact or volunteer was alerted and no SMS was composed.

### Screenshots from the Samsung (SM-E625F)

Light theme, English:

![Samsung, light](docs/beta-test/sm-e625f-light.jpg)

Dark theme, English:

![Samsung, dark](docs/beta-test/sm-e625f-dark.jpg)

150% text:

![Samsung, 150% text](docs/beta-test/sm-e625f-large-text.jpg)

Hindi:

![Samsung, Hindi](docs/beta-test/sm-e625f-hindi.jpg)

Hindi, 150% text, dark theme:

![Samsung, Hindi, 150% text, dark](docs/beta-test/sm-e625f-hindi-large-dark.jpg)

## Two-phone run, 2026-11-24 (afternoon)

| # | Test | Result | Notes |
|---|---|---|---|
| 0 | Install signed release, Google sign-in (both phones) | ✅ | Release key SHA-1 registered in Firebase |
| 0 | Runtime permissions via Profile → Permissions | ✅ | Android dialogs shown; status lines update |
| 1 | Medical note saved and read back | ✅ | `MEDICAL_NOTES_KEY` set |
| 2 | Profile photo upload | ✅ | R2 storage |
| 3 | Circle invite code A → B | ✅ | |
| 4 | SOS from A (hold 3 s) to the tester's own second account on B | ✅ | Beta mode accepts real SOS |
| 5 | Alert on B with the screen locked; map shows A | ✅ | Xiaomi: Autostart on, battery No restrictions |
| 6 | Live link opens | ✅ | `LIVE_LINK_SECRET`, `PUBLIC_URL` |
| 7 | Voice note + photo during SOS; B plays and views them; SOS ended with PIN | ✅ after fixes | See bugs 2–5 |
| 8 | B's inbox shows "SOS ended"; media still viewable | ✅ | |
| — | Hourly SOS limit message | ✅ | Hit at 3/hour; raised to 20 for testing |

## Two-phone run, 2026-12-10: safety-ops Live incidents (PR #16)

Server: Render `surakshanet-api.onrender.com` with PR #16 (migration 0020) deployed. A = Samsung SM-E625F (person in
need), B = Xiaomi 22041216I (approved volunteer). Both ran a debug build pointing at the Render server whose only
change was sending the SOS as a **practice** one (`is_test=true`); the switch was local and never committed, and the
release build was put back afterwards. A's circle is empty, so no circle alerts went out. `/admin` was opened in a
desktop browser with `ayankr.mondal056@gmail.com` (claims `admin` + `ops`).

| # | Test | Result | Notes |
|---|---|---|---|
| 1 | Ops claim granted with `set_admin_claim.py --role ops`; `admin` kept | ✅ | Firebase shows `{admin: true, ops: true}` |
| 2 | Volunteer review only, until signing in again | ✅ as designed | The browser kept its pre-grant ID token (no revocation on grant). After sign-out/in both tabs showed. Fixed afterwards: see bug 10 |
| 3 | `/admin` CSP and headers on Render | ✅ | `img-src data: https://tile.openstreetmap.org`, unpkg for script/style, `X-Frame-Options: DENY` |
| 4 | Practice SOS from A (hold 3 s) | ✅ | "SOS is active", location ±17–20 m |
| 5 | B gets "Practice SOS nearby · Under 500 m away" | ✅ | Only after Maitri was opened on B: installing the test build force-stops the app, and Android holds pushes for a force-stopped app |
| 6 | Live incidents list shows the SOS (test toggle on) and the map shows the pink marker | ✅ | |
| 7 | B accepts; teal marker and dashed line to A appear on `/admin` | ✅ | A shows "1 responder accepted · ≈ 10 m away"; B shows "On your way" |
| 8 | A ends the SOS with the Safety PIN; `/admin` map clears with "This SOS has ended – location hidden" | ✅ | B goes back to its idle Responder screen |

Screenshots (phones; the `/admin` page was checked on the desktop browser):

![B: practice SOS alert](docs/beta-test/live-incidents-1-xiaomi-alert.png)
![A: one responder accepted](docs/beta-test/live-incidents-2-samsung-accepted.png)
![B: on your way](docs/beta-test/live-incidents-3-xiaomi-on-the-way.png)
![A: Safety PIN to end the SOS](docs/beta-test/live-incidents-4-samsung-pin.png)
![B: after the SOS ended](docs/beta-test/live-incidents-5-xiaomi-after-end.png)

## Bugs found and fixed

1. **Startup crash in the first release build.** R8 removed WorkManager's Room database constructor.
   Fixed with `app/proguard-rules.pro` (`173a1f0`).
2. **Take photo closed the app.** FileProvider had no root for `files/sos-media/` (`b760b6e`).
   Now covered by `FileProviderPathsTest`.
3. **Circle couldn't see SOS media.** It was owner-only by design. Changed so that the alerted circle members can
   list, play and view it, and volunteer responders can't (`3977fca`, `f5a9758`).
4. **Play/Stop on phone B crashed.** A local `stop()` shadowed `MediaPlayer.stop()` and recursed (`6c8811e`).
5. **Photo upload status shown under Voice.** The SOS screen now shows each tile's uploads separately (`6c8811e`).
6. **Large text (150%) broke Home and cut text elsewhere** (phone B): fixed in P10 (`97bc82e`, `b1bdd6c`).
7. **Maps crashed the app on phones without Vulkan** (found on the API 26 emulator): MapLibre's default artifact
   renders with Vulkan and kills the process with "No Vulkan compatible GPU found". Switched to the OpenGL ES
   artifact.
8. **Maps crashed on GPUs with only OpenGL ES 2.0** (API 26 emulator; also older budget "Android Go" phones):
   MapLibre needs ES 3.0 and fails natively. Phones below 3.0 now get a card with the coordinates and Open in Maps.
9. **Location-queue cleanup failed on Android 8–9:** `use { }` on a SQLiteOpenHelper threw ClassCastException
   (that class only became AutoCloseable later). The queue now implements Closeable itself.
10. **`/admin` hid the Live incidents tab after the ops claim was granted** (2026-12-10 run): the page chose its tabs
    from the browser's cached ID token, so a new ops person had to sign out and in again. It now fetches a fresh
    token at sign-in (`getIdTokenResult(true)`), so a reload is enough (#18, deployed on Render 2026-12-10).

## Open

- **Before inviting testers, delete `SOS_PER_HOUR` in Render** (or set it to 3).
- **Not run end to end yet:** check-in reminders (needs a second account to receive the missed check-in) and the
  volunteer responder flow (needs an approved volunteer account near a test SOS). Both are covered by backend tests.
- **Phone B** was disconnected for the evening run; its 150% text fixes were confirmed on Home earlier.
- **Translations** are machine-drafted and marked for review by native speakers.
- **Live incidents, not checked by eye on 2026-12-10:** that "location updated N s ago" keeps resetting every ~5 s
  (page polling; no automated test), and the Escalate button (backend tests only).
