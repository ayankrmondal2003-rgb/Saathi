# Maitri API reference

The endpoint table below is generated from the server code by `backend/scripts/api_docs.py`. Don't edit it by hand:
`backend/tests/test_api_docs.py` fails when it no longer matches the routes.

## Basics

- **Base URL:** the Render service, for example `https://surakshanet-api.onrender.com`. The app reads it from
  `maitriProdApiUrl` (release) or `maitriDevApiUrl` (debug) in `local.properties`.
- **Sign-in:** every `/api/...` call except the public ones in the table needs `Authorization: Bearer <Firebase ID
  token>`. The server verifies the token with Firebase Admin and finds or creates the account. Accounts must be
  active; in `ENVIRONMENT=beta` any verified account may use the service, otherwise only `TEST_ACCOUNT_UIDS`.
- **Admin:** `/api/admin/...` additionally needs the Firebase custom claim `{"admin": true}`
  (`backend/scripts/set_admin_claim.py`). The `/admin` page itself is public HTML that signs in with Firebase.
- **Safety ops:** `/api/admin/incidents...` needs the custom claim `{"ops": true}` instead
  (`set_admin_claim.py --role ops`); an account can hold both. Coordinates only for open SOSes (a closed one is
  410 `INCIDENT_CLOSED`), only for responders still helping, and every view is written to `admin_audit_log`.
- **Idempotency:** `POST /api/incidents` and `POST /api/circle-sharing/sessions` take an `Idempotency-Key` header
  (a UUID). Repeating a request with the same key returns the original result instead of creating a second one.
- **Errors:** JSON `{"detail": ...}`. Where the app needs to react to a specific case, `detail` is
  `{"code": "...", "message": "..."}`, for example `SOS_RATE_LIMITED` (429), `STORAGE_NOT_CONFIGURED` (503),
  `MEDICAL_NOTES_UNAVAILABLE` (503), `INVITE_NOT_FOUND` (404). Messages are safe to show; they never contain
  other people's data. Rate limits answer 429.
- **Real time:** `POST /api/incidents/{id}/ws-ticket` returns a short-lived ticket for the `/ws/...` WebSocket, which
  streams incident updates. Pushes go through Firebase Cloud Messaging as data messages.
- **Live links:** `/l/{token}` is a public page with a person's live location during their SOS; the token is an
  HMAC (LIVE_LINK_SECRET) and stops working when the SOS ends.
- **Files:** uploads go straight to private Cloudflare R2 storage with a presigned URL from
  `POST /api/files/upload-url`, then `POST /api/files/{id}/complete`. Downloads use short-lived presigned URLs.
  SOS photos and voice notes are visible to the sender and to the circle members who got that SOS's alert;
  volunteer responders never see them.

## Endpoints

Access: **public** (no sign-in), **account** (Firebase ID token), **admin** (token with the admin claim),
**ops** (token with the ops claim), **admin or ops** (either claim).


### `app.admin`

| Method | Path | Access | What it does |
|---|---|---|---|
| GET | `/admin` | public | Admin page (HTML): Volunteer review (admin claim) and Live incidents (ops claim). Signs in with Firebase. |
| GET | `/admin/assets/inter.ttf` | public | The app's Inter font for the /admin page. Public and long-cached: it's the same file the app ships. |
| GET | `/api/admin/applications` | admin | Volunteer applications waiting for review, newest first. |
| GET | `/api/admin/applications/{application_id}` | admin | One application with its documents' metadata. |
| POST | `/api/admin/applications/{application_id}/decision` | admin | Approve or reject an application, with a note to the applicant. |
| POST | `/api/admin/applications/{application_id}/documents/{file_id}/url` | admin | Short-lived download link for one document of the application. Logged. |

### `app.admin_incidents`

| Method | Path | Access | What it does |
|---|---|---|---|
| GET | `/api/admin/incidents` | ops | OPEN / ALL_RECENT: the live list (open SOSes, plus ended ones in the last 24 h / 7 / 30 days with include_test), as a plain array. ALL / ACTIVE / ESCALATED / ENDED: the paged history, filtered by q (name, email, phone), from/to (start time, to exclusive) and type; ended SOSes newest first, cursor-paged (limit <= 50), every open SOS pinned on the first page whatever the filters, and counts for the whole filtered range. |
| GET | `/api/admin/incidents/{incident_id}/detail` | ops | Summary, nearest police station, police report, timeline and accepted responders' volunteer applications, for an open SOS or one that ended in the last INCIDENT_SUMMARY_RETENTION_DAYS; for an ended one also the last known points and the 60 s trail. Audited (INCIDENT_DETAIL_VIEWED / INCIDENT_HISTORY_VIEWED, once per 5 min per person). |
| POST | `/api/admin/incidents/{incident_id}/escalate` | ops | Records, once per open SOS, that ops escalated it outside Maitri (112, local police); the note goes to the audit log. The SOS stays as it is: ops can't change, close or resolve it. |
| GET | `/api/admin/incidents/{incident_id}/live` | ops | Latest location of the SOS user and of the responders still helping, with distances and the last 20 event types. 410 INCIDENT_CLOSED once the SOS ends. Audited (once per 5 min per person). |
| POST | `/api/admin/incidents/{incident_id}/responders/{application_id}/documents/{file_id}/url` | ops | A 5-minute link to one verification document of a volunteer who accepted this SOS. Every opening is audited (RESPONDER_DOCUMENT_VIEWED with the incident and file); the page only asks on a click. |
| POST | `/api/admin/incidents/{incident_id}/responders/{user_id}/photo` | ops | The profile photo of a volunteer who accepted this SOS, as a data: URL (so the page needs no storage host in its CSP). Only on a click; audited as RESPONDER_DOCUMENT_VIEWED with the photo's file id. |

### `app.circle`

| Method | Path | Access | What it does |
|---|---|---|---|
| POST | `/api/circle/invites` | account | Creates an 8-character invite code for one trusted contact (valid 7 days). |
| POST | `/api/circle/invites/accept` | account | The contact enters the code: links their account to that trusted contact. Rate limited. |
| GET | `/api/circle/memberships` | account | Circles this account belongs to (whose SOS alerts it receives), and whether it has added each owner back. |
| POST | `/api/circle/memberships/{link_id}/add-back` | account | Save the circle's owner as my contact and send them a circle request (their choice to accept). |
| GET | `/api/circle/requests` | account | Circle requests waiting for this account's answer (made by phone-number match). |
| POST | `/api/circle/requests/{request_id}/{decision}` | account | Accept or decline a circle request (`decision` is accept or decline). |

### `app.circle_sharing`

| Method | Path | Access | What it does |
|---|---|---|---|
| GET | `/api/circle-sharing/links` | account | This account's linked contacts (people who receive its alerts in the app). |
| POST | `/api/circle-sharing/links` | account | Links a contact using a pairing code. |
| DELETE | `/api/circle-sharing/links/{link_id}` | account | Removes a link; that person stops receiving alerts and shared locations. |
| POST | `/api/circle-sharing/pairing-code` | account | Creates a short-lived pairing code for a contact. |
| GET | `/api/circle-sharing/requests/{key}` | account | Looks up a trip or check-in by the Idempotency-Key it was created with (retry after a lost reply). |
| GET | `/api/circle-sharing/sessions` | account | Trips and check-ins shared with this account or started by it. |
| POST | `/api/circle-sharing/sessions` | account | Starts a shared trip or a timed check-in for chosen contacts. Needs Idempotency-Key. |
| GET | `/api/circle-sharing/sessions/{session_id}` | account | A trip or check-in: status, due time and, while active, the latest location. |
| PUT | `/api/circle-sharing/sessions/{session_id}/location` | account | The owner's latest location for an active trip. |
| POST | `/api/circle-sharing/sessions/{session_id}/opened` | account | A recipient opened the shared trip or check-in (shown to the owner). |
| POST | `/api/circle-sharing/sessions/{session_id}/stop` | account | Ends a trip, or checks in safely. |

### `app.files`

| Method | Path | Access | What it does |
|---|---|---|---|
| GET | `/api/files/incidents/{incident_id}/media` | account | Uploaded SOS photos and voice notes for one SOS, oldest first, for its owner and their alerted circle. |
| GET | `/api/files/profile-photo` | account | Download link for this account's profile photo, if one is set. |
| POST | `/api/files/profile-photo` | account | Makes an uploaded image the profile photo (the previous one is deleted). |
| POST | `/api/files/upload-url` | account | Presigned upload to private storage for a volunteer document, SOS photo or voice note, or profile photo. |
| DELETE | `/api/files/{file_id}` | account | Deletes one of this account's files from storage. |
| POST | `/api/files/{file_id}/complete` | account | Confirms an upload: the server checks the stored object's size before the file is usable. |
| GET | `/api/files/{file_id}/download-url` | account | Short-lived download link: own files, or SOS media from an SOS this account was alerted to. |

### `app.inbox`

| Method | Path | Access | What it does |
|---|---|---|---|
| GET | `/api/inbox` | account | Inbox items: circle SOS alerts, SOS ended, circle requests, check-in reminders and missed check-ins. |
| POST | `/api/inbox/read-all` | account | Marks every inbox item read. |
| POST | `/api/inbox/{item_id}/delivered` | account | The app calls this when the push reached the phone: the only honest basis for "Delivered". |
| POST | `/api/inbox/{item_id}/read` | account | Marks one inbox item read. |

### `app.live_link`

| Method | Path | Access | What it does |
|---|---|---|---|
| GET | `/l/{token}` | public | Public live-location page for an active SOS (map, last update). Stops working when the SOS ends. |
| GET | `/l/{token}/location` | public | The live-location page's data: latest position and time, while the SOS is active. |

### `app.main`

| Method | Path | Access | What it does |
|---|---|---|---|
| GET | `/health` | public | Liveness: the process is up. |
| GET | `/health/db` | public | Deep check: one PostGIS query. A once-a-day ping keeps a free Supabase project from pausing; do not poll it often. |
| GET | `/ready` | public | Cheap: answers from this process only and never opens a database connection, so Render's health check and the cron-job.org keep-alive keep the API warm without waking a suspended Neon compute. Database problems surface on the first API call and on /health/db. |

### `app.police`

| Method | Path | Access | What it does |
|---|---|---|---|
| GET | `/api/admin/police-stations` | admin or ops | Police stations for the safety team's directory, verified first, then by name. Inactive ones only on request. |
| POST | `/api/admin/police-stations` | admin or ops | Add a police station by hand (source ADMIN). Audited. |
| PATCH | `/api/admin/police-stations/{station_id}` | admin or ops | Edit, verify or deactivate a station. Each kind of change is audited separately. |

### `app.privacy`

| Method | Path | Access | What it does |
|---|---|---|---|
| DELETE | `/api/users/me` | account | Deletes the account everywhere: database rows, private files in R2, and the Firebase sign-in. |
| GET | `/api/users/me/export` | account | Everything Maitri keeps about this account, as JSON. Files are listed, not included (they're private). |
| GET | `/api/users/me/medical-notes` | account | The account's medical notes (stored encrypted; shown to an accepted responder during an SOS). |
| PUT | `/api/users/me/medical-notes` | account | Saves medical notes (encrypted with MEDICAL_NOTES_KEY; 503 if the key isn't set). |

### `app.responder_history`

| Method | Path | Access | What it does |
|---|---|---|---|
| GET | `/api/responders/history` | account | This volunteer's SOS requests, newest first, from the last RESPONDER_HISTORY_DAYS days. Pass `next_cursor` back as `cursor` for the next page. `incident_id` returns just that request (the app uses it when an SOS ends). |

### `app.route_insights.api`

| Method | Path | Access | What it does |
|---|---|---|---|
| POST | `/api/route-insights/routes` | account | Up to 3 de-duplicated routes (GeoJSON LineString, distance, duration) with the safe places within ROUTE_INSIGHTS_SAFE_PLACE_RADIUS_M of each. Nothing about the trip is stored or logged. |
| GET | `/api/route-insights/safe-places` | account | Police stations, hospitals and 24-hour pharmacies in a box of at most 0.3° a side, nearest the centre first, at most 200 (truncated says whether there were more). |
| GET | `/api/route-insights/status` | account | Whether Plan my route is on for this server (a 404 means off), the provider and the per-account limits. |

### `app.routes`

| Method | Path | Access | What it does |
|---|---|---|---|
| POST | `/api/devices/register` | account | Registers this phone's push token for the account. |
| POST | `/api/devices/{device_id}/test-alert` | account | Sends a test push to one of the account's phones. |
| DELETE | `/api/devices/{token}` | account | Removes a push token (sign-out). |
| POST | `/api/incidents` | account | Starts an SOS with the first location. Needs Idempotency-Key; at most SOS_PER_HOUR real SOS per hour. |
| GET | `/api/incidents/active` | account | The caller's own open (non-CLOSED) incident, so the app can resume it after losing local state. |
| POST | `/api/incidents/{incident_id}/invitations/{invitation_id}/revoke` | account | The owner removes a responder who accepted. |
| GET | `/api/incidents/{incident_id}/location` | account | Latest location of the person in need, for the owner and authorized responders. |
| POST | `/api/incidents/{incident_id}/location` | account | The owner's new location fix during the SOS. |
| POST | `/api/incidents/{incident_id}/report` | account | An accepted responder flags an SOS (e.g. a false alarm). Recorded for review; nothing changes for the owner. |
| POST | `/api/incidents/{incident_id}/request-help` | account | An authorized responder asks for more nearby responders ("Bring in help"). |
| POST | `/api/incidents/{incident_id}/resolve` | account | Ends the SOS with the safety PIN. A duress PIN looks the same but escalates. |
| PUT | `/api/incidents/{incident_id}/responders/status` | account | A responder's status: on the way, helping, can't help. |
| GET | `/api/incidents/{incident_id}/snapshot` | account | Full incident state for the owner: responders with names, distance and status; location; circle delivery. |
| GET | `/api/incidents/{incident_id}/trusted-contacts` | account | Delivery status of the SOS for each trusted contact. |
| POST | `/api/incidents/{incident_id}/trusted-contacts/alert` | account | Alerts trusted contacts: pushes to linked ones, returns the others for an SMS from the phone. |
| POST | `/api/incidents/{incident_id}/trusted-contacts/sms-prepared` | account | The owner's messaging app was opened with these contacts and came back. Not proof of sending. |
| POST | `/api/incidents/{incident_id}/ws-ticket` | account | One-time ticket for the incident WebSocket. |
| GET | `/api/responders/invitations` | account | Pending SOS requests for this volunteer. |
| POST | `/api/responders/invitations/{invitation_id}/response` | account | Accept or decline an SOS request. |
| PUT | `/api/responders/location` | account | A volunteer's current location, used to find nearby responders. |
| POST | `/api/security/safety-pin/change` | account | Changes the safety and duress PINs (needs the current PIN). |
| POST | `/api/security/safety-pin/recover` | account | Resets the PINs after a fresh sign-in. |
| POST | `/api/security/safety-pin/setup` | account | Sets the safety PIN (and optional duress PIN) for the first time. |
| GET | `/api/security/safety-pin/status` | account | Whether PINs are set, and any lockout. |
| GET | `/api/trusted-contacts` | account | The account's trusted contacts. |
| POST | `/api/trusted-contacts` | account | Adds a trusted contact. |
| DELETE | `/api/trusted-contacts/{contact_id}` | account | Removes a trusted contact (and its circle link). |
| PUT | `/api/trusted-contacts/{contact_id}` | account | Edits a trusted contact, including whether they get SOS alerts. |
| POST | `/api/trusted-contacts/{contact_id}/primary` | account | Makes a contact the primary one. |
| GET | `/api/users/me` | account | The signed-in account: profile, responder settings, volunteer status. |
| PATCH | `/api/users/me` | account | Updates part of the profile. |
| PUT | `/api/users/me` | account | Updates the profile and responder availability. |
| WS | `/api/ws/incidents/{incident_id}` | ticket | Live incident updates (same as /ws/incidents/...; kept for older app builds). |
| WS | `/ws/incidents/{incident_id}` | ticket | Live incident updates for the owner and authorized responders. Needs a ws-ticket. |

### `app.volunteer`

| Method | Path | Access | What it does |
|---|---|---|---|
| POST | `/api/volunteer/consent` | account | Records consent to document verification and the volunteer declaration. |
| POST | `/api/volunteer/intent` | account | "Yes, I'd like to help" or "Not now" on the volunteer screen. |
| GET | `/api/volunteer/status` | account | Volunteer application status and which documents are uploaded. |
| POST | `/api/volunteer/submit` | account | Submits the application for review (all five documents and consent required). |
| POST | `/api/volunteer/upload-document` | account | Per Security Policy 2.3 identity documents go only to private storage with short-lived signed URLs. Returns a presigned upload (see app/files.py); 503 while that storage is not configured. |
