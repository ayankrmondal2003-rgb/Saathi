# Controlled deployment settings

When startup reports `Invalid settings`, correct the named field in the Render web service's Environment tab. The text in parentheses is the validation rule. An index such as `TEST_ACCOUNT_UIDS[0]` identifies an array element. Field diagnostics omit rejected values.

- **DATABASE_URL (postgres_url)** — copy the complete Postgres Internal Database URL, including its database path, into the private field. The server accepts postgres, postgresql and postgresql+asyncpg schemes and normalizes the first two for asyncpg.
- **TEST_ACCOUNT_UIDS (json_invalid or json_array)** — enter a JSON array directly. `[]` is valid and denies all test users. For the rehearsal enter a JSON array of authorized UID strings. Avoid shell quotes around the whole array in the dashboard.
- **ENVIRONMENT (literal_error)** — use `development` for the controlled demo.
- **FIREBASE_PROJECT_ID (missing or string_too_short)** — set the project ID listed below. The credential path has its own setting.
- **REDIS_URL (redis_url)** — restore the private Key Value connectionString binding, including the provider-issued scheme.


| Setting | Source and handling |
|---|---|
| DATABASE_URL | Owner supplies the existing surakshanet_db Internal Database URL privately at the Blueprint prompt. Settings normalizes the PostgreSQL scheme for asyncpg. Alembic enables PostGIS through that same connection before applying migrations. |
| REDIS_URL | Private Key Value connectionString. Preserve the scheme and authentication material issued by the provider. Required for distributed operation. |
| FIREBASE_PROJECT_ID | surakshanet-c4ec1, matching the Android client. |
| GOOGLE_APPLICATION_CREDENTIALS | /etc/secrets/firebase-admin.json on the API service. Store the JSON contents in the Render secret file. |
| TEST_ACCOUNT_UIDS | Private JSON array of the three verified Firebase UIDs. Empty array denies protected API access and new invitation sends. Restart all workers when changing it. |
| ENVIRONMENT | development for synthetic demo positions. Test-only incident checks and the allowlist remain active. |
| PORT | Render supplies the web listening port. |
| ALLOWED_ORIGINS | Defaults to an empty list. Native Android needs no browser CORS exception. |
| LOG_LEVEL | INFO by default. Uvicorn access logging is disabled by the Blueprint to avoid WebSocket ticket URLs in application access logs. |
| WORKER_ID | Leave unset with multiple Uvicorn workers. Each hub generates its own ID. |
| RADIUS_METERS | Defaults to 1000 with a server-enforced upper bound of 1000. |
| MAX_LOCATION_AGE_SECONDS / MAX_ACCURACY_METERS | Defaults of 120 seconds / 100 metres for discovery. |
| CLOSED_LOCATION_HOURS / EXPIRED_GRANT_DAYS / AUDIT_DAYS | Maintenance defaults are 24 hours / 7 days / 30 days. Cleanup requires running the maintenance job. |
| RESPONDER_HISTORY_DAYS | Responder history length and how long volunteer requests of a closed SOS are kept: 30 days (the maximum; longer needs a privacy-policy change). Replaces EXPIRED_INVITATION_DAYS. |
| ROUTE_INSIGHTS_ENABLED | Plan my route. `false` by default: every /api/route-insights endpoint answers 404. Turn on only with the app flag. |
| ROUTE_PROVIDER / ORS_API_KEY / ORS_BASE_URL | `ors` (openrouteservice, HeiGIT, free Standard plan, no billing) or `fake` (simulated routes, no key). ORS_API_KEY is a secret in Render only; without it the routes endpoint answers 503. ORS_BASE_URL defaults to `https://api.heigit.org/openrouteservice`. |
| ROUTE_INSIGHTS_DAILY_CAP / ROUTE_INSIGHTS_PER_MINUTE | Server caps on route requests: 1500 a UTC day and 30 a minute, under ORS Standard's 2,000 and 40. Raise only after a plan upgrade (for example the ORS Collaborative plan). |
| ROUTE_INSIGHTS_USER_DAILY / ROUTE_INSIGHTS_MIN_GAP_SECONDS | Per account: 30 routes a UTC day, 3 seconds between requests. |
| ROUTE_INSIGHTS_SAFE_PLACE_RADIUS_M / ROUTE_PROVIDER_TIMEOUT_SECONDS | Safe places within 300 m of a route; provider timeout 8 s. |
| surakshaDevApiUrl | Android debug Gradle property or uncommitted root local.properties. Supply only the verified HTTPS origin. |

The server has no SOS_BROADCAST_MODE, SMS_MODE or FIREBASE_ADMIN_CREDENTIALS setting. Public responder discovery and emergency dispatch cannot be enabled by setting those names. TEST_DATABASE_URL and TEST_REDIS_URL are for the isolated test runner. Never point tests at hosted demo data.
