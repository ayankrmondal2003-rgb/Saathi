# Plan my route ("Route insights")
## Implementation plan for Maitri, all-India

**Prepared for:** Team 4 LOOPS: Ayan Kumar Mondal, Arpan Biswas, Aritra Adak and Aritra Pal
**Document version:** 2.1, 27 December 2026 (Part A approved with changes: openrouteservice as the routing provider,
saved places instead of paid search)
**Replaces:** version 1.1, which assumed a React web app, MapLibre and a separate microservice. That copy is kept
next to this file as `Crime_Aware_Navigation_A_to_Z_Implementation_Plan.original.md`, because the original was never
committed to git.

> **What this is.** "Plan my route" lets a Maitri user compare the normal routes a routing provider gives them. It
> shows safe places along each route (police stations, hospitals, 24-hour pharmacies), and, only in regions with
> approved data, how much of each route passes through areas with **fewer past reports**.
>
> **What it is not.** It is not crime prediction, not a promise that a route is safe, and not live emergency help. In
> danger, the user holds SOS or calls 112. Missing or hidden data is **never** shown as zero or as "safe".

---

## Contents

1. [What we are building](#1-what-we-are-building)
2. [What we keep from version 1.1](#2-what-we-keep-from-version-11)
3. [Constraints we design for](#3-constraints-we-design-for)
4. [Architecture for Maitri](#4-architecture-for-maitri)
5. [All-India design: regions, readiness and the hexagon grid](#5-all-india-design-regions-readiness-and-the-hexagon-grid)
6. [Data sources for India, honestly](#6-data-sources-for-india-honestly)
7. [Database design](#7-database-design)
8. [Routing provider](#8-routing-provider)
9. [Safe places layer](#9-safe-places-layer)
10. [Scoring: past reports along a route](#10-scoring-past-reports-along-a-route)
11. [API contracts](#11-api-contracts)
12. [App screens and UI spec](#12-app-screens-and-ui-spec)
13. [Integration points](#13-integration-points)
14. [Navigation hand-off to Google Maps](#14-navigation-hand-off-to-google-maps)
15. [Free-tier budget](#15-free-tier-budget)
16. [Privacy, security and legal](#16-privacy-security-and-legal)
17. [Phased plan, acceptance criteria and tests](#17-phased-plan-acceptance-criteria-and-tests)
18. [Risks and open questions](#18-risks-and-open-questions)
19. [Later, and not planned](#19-later-and-not-planned)
20. [References](#20-references)

---

## 1. What we are building

### In simple words

A user opens **Plan my route** from Home or from Share my trip. They choose where they are going and how they're
travelling (walk, two-wheeler or car). Maitri shows up to three normal routes on the map, each with its time and
distance, and the safe places it passes. **Go** opens the chosen route in the Google Maps app. **Share this route**
starts Share my trip with that destination, so the user's circle can follow along.

In regions where we have approved historical data, each route card can also show how much of the route runs through
areas with **fewer past reports**. The card then says how many extra minutes that costs, and how much of the route
the data covers. Everywhere else, the user still gets the normal routes and the safe places, with a plain note:
"No past-report data for this area."

### The user journey

1. Home → **Plan my route** (or Share my trip → **Plan a route first**).
2. From: current location (default), or a point tapped on the map. To: a point tapped on the map. See §12 for search.
3. Mode chips: **Walk** / **Two-wheeler** / **Car** (default from Profile → Safety, your way).
4. Route cards in a bottom sheet: time, distance, safe places passed. In ready regions, also "Fewer past reports"
   with coverage. Each route has its own line style on the map.
5. **Why this route?** opens a sheet with the data source, dates, coverage and limits. It also shows "In danger? Hold
   SOS".
6. **Go ▸** → the Google Maps app, with the route's waypoints. **Share this route** → Share my trip.

### What success looks like

- **Phase 0:** routes, safe places and route sharing work all over India, with no past-report data at all.
- **Phase 1:** scoring works end to end in clearly labelled demo regions.
- **Phase 2:** scoring is live in one real region with a data partner, and that region has passed the readiness gate.
- **Throughout:** everything stays inside the free tiers in §15, and no route endpoint or coordinate is ever stored or
  logged.

---

## 2. What we keep from version 1.1

These parts of the original plan were right and stay as rules:

- **Re-rank, don't route.** The MVP compares the alternatives a routing provider returns. We don't build our own
  routing engine.
- **Unknown is unknown.** Unknown, suppressed or stale data is never scored as zero or as "safe". Coverage is always
  shown next to any score.
- **Coverage thresholds** for comparing routes (§10). These are a minimum coverage, a maximum coverage difference
  between routes, and a freshness limit.
- **Privacy aggregation.** Only aggregated cells are used, small counts are suppressed, and no exact incident points
  are shown to users.
- **Honest wording.** We say "fewer past reports", never "safest" or "X% safer". Demo mode is always clearly
  labelled. There is no crime prediction, and no labelling of neighbourhoods or communities as dangerous.
- **No route history by default.** Origins, destinations and routes are processed in memory and then dropped.
- **The scoring core** (§10): the length-weighted index over known parts of a route, coverage, and the balanced cost.

Dropped from 1.1: MapLibre and the web stack, the separate service, the UK and Chicago pilots, a public incident
explorer with free filters, and self-hosted routing graphs.

---

## 3. Constraints we design for

| Area | Constraint | Consequence for this feature |
|---|---|---|
| App | Native Android, Kotlin + Jetpack Compose, Material 3, Navigation Compose | New Compose screen and components; no WebView |
| Maps | Google Maps through **maps-compose 7.0.0**, via our shared `MaitriMapCard` / `MaitriMap` (custom light and dark styles) | Polylines, markers and polygons are drawn with maps-compose. **No MapLibre, no WebView map** |
| Backend | One FastAPI app (async SQLAlchemy + asyncpg + GeoAlchemy2), Alembic, **one Render free web service** (0.1 CPU, 512 MB RAM) | A `route_insights` package inside `backend/app`. **No new service.** Heavy work runs in PostGIS or offline scripts |
| Database | **Supabase free**: PostgreSQL 17 + PostGIS 3.3.7, **500 MB**, 5 GB egress a month, session pooler, pool capped at 10 | Sparse tables, simplified polygons, capped responses. Database CPU does the geometry |
| Budget | Students: free tiers only | Any paid API is optional, behind a flag, with server-side quotas. **Ask before enabling anything that can bill** |
| Users | All of India, 6 app languages (English, Hindi, Bengali, Marathi, Tamil, Telugu), metric, IST | Two-wheeler is a first-class mode. Strings in all 6 languages, with the non-English ones marked for native review |
| Reuse | Share my trip, the circle, SOS, `police_stations`, `/admin` (`admin` and `ops` claims), the beta and feature-flag pattern used for police reporting, `/health`, `/ready`, `/health/db` | No duplicates. Police stations stay in `police_stations` |

---

## 4. Architecture for Maitri

```mermaid
flowchart LR
  subgraph Phone["Android app"]
    PR["PlanRouteScreen\n(Compose + MaitriMapCard)"]
    GM["Google Maps app\n(hand-off)"]
  end
  subgraph Render["Render: FastAPI (one process)"]
    RI["backend/app/route_insights\nrouters · services · provider adapter"]
  end
  DB[("Supabase Postgres + PostGIS\nregions · datasets · cells · safe_places · police_stations")]
  RP["openrouteservice (HeiGIT)\nStandard plan, server key"]
  Admin["/admin → Map data (admin claim)"]
  Script["Offline scripts (dev machine)\nOSM import · dataset build"]

  PR -- "POST /api/route-insights/routes\n(Bearer token)" --> RI
  PR -- "GET /api/route-insights/safe-places?bbox=" --> RI
  RI -- "directions/{profile}/geojson\n(up to 3 alternatives)" --> RP
  RI -- "SQL: ST_DWithin, ST_Intersection, ST_Length" --> DB
  PR -- "Maps URLs intent" --> GM
  Admin -- "/api/admin/route-insights/..." --> RI
  Script -- "COPY / upsert" --> DB
```

### App (Kotlin, Compose)

New files under `app/src/main/java/in/maitri/app/`:

| File | What it holds |
|---|---|
| `ui/PlanRoute.kt` | `PlanRouteScreen` (screen A), the route sheet (B), "Why this route?" (C), the no-data and demo states (D) |
| `ui/RouteCards.kt` | `RouteCard`, `RouteLegend`, coverage chip, safe-place chips |
| `ui/MaitriMap.kt` (extend) | `MapContent` gains `routes: List<MapRoute>` (drawn as `Polyline` with per-route `pattern`, width and `zIndex`), `safePlaces` (outlined-icon markers) and an optional `cells` overlay (Phase 1, `Polygon`s). Camera fit covers every route |
| `network/RouteInsightsApi.kt` | Retrofit interface and DTOs for §11 |
| `state/RouteInsightsViewModel.kt` | Request state, cancellation (a new request cancels the old one), mode, selected route |
| `navigation/SafetyApp.kt` | New route `PlanRoute?purpose=plan|share`, wrapped in `SettledScreen` like other map screens |

The existing `MaitriMapCard` keeps doing its job: light and dark styles, corner masking, page-scroll lock and the
settled-screen rule. Plan my route uses it full screen.

### Backend (inside `backend/app`)

```
backend/app/route_insights/
  __init__.py          # router registration, feature flag guard (404 when off)
  router.py            # /api/route-insights/*  (user endpoints)
  admin_router.py      # /api/admin/route-insights/*  (admin claim)
  schemas.py           # Pydantic request/response models
  providers/
    base.py            # RoutingProvider protocol, ProviderRoute, ProviderError
    ors.py             # openrouteservice adapter (default, §8)
    google_routes.py   # later, optional and disabled until billing is approved (not in Phase 0)
    fake.py            # deterministic provider for tests and offline demos
  routes_service.py    # validate, rate-limit, call provider, dedupe, attach safe places
  scoring.py           # PostGIS scoring queries + the pure scoring core (§10)
  regions.py           # which region a point/route is in, readiness lookup
  usage.py             # per-user and daily counters (no coordinates)
backend/alembic/versions/00xx_route_insights_*.py
backend/scripts/import_safe_places_osm.py
backend/scripts/import_regions.py
backend/scripts/build_region_dataset.py     # Phase 1+: aggregate a source into cells, offline
```

The package is registered in `main.py` like the other routers. Settings are added to `config.py` (see §11), next to
`police_reporting_enabled`.

### One request, step by step (`POST /api/route-insights/routes`)

1. Check the flag. When it's off, the endpoint returns 404, the same as an unknown route.
2. Authenticate with the existing `core.py: identity` dependency.
3. Validate the request. Both points must be inside India's bounding box, and the straight-line distance must be
   under the mode's limit (walk 15 km, two-wheeler and car 150 km in the MVP). The mode must be one of the three.
4. **Usage check** (`usage.py`): this user's daily limit and minimum gap, and the server's per-minute and daily caps
   (§8). Over a limit → 429 with "Route planning is busy, try again later".
5. **Call the provider** with a hard timeout (8 s). **No database session is held during the call**, so the
   10-connection pool isn't tied up by a slow network.
6. **Dedupe the alternatives.** Drop routes whose geometry overlaps another by more than 90%, then keep up to three.
7. **One SQL round-trip** for safe places within ~300 m of each route (`ST_DWithin` on geography, GIST indexes).
   From Phase 1, the same query also scores routes in DEMO or LIVE regions (§10).
8. Respond. The origin, the destination and the route geometry are discarded; none of them is written anywhere.

### Why PostGIS does the geometry

The Render instance has 0.1 CPU and 512 MB, so Shapely or GeoPandas on the server would be slow and use a lot of
memory. PostGIS already does our distance searches, and `ST_Intersection` and `ST_Length` on geography give accurate
metres. Route lines are sent to the database as encoded GeoJSON parameters. Nothing is stored.

### Provider adapter

```python
class RoutingProvider(Protocol):
    name: str
    async def routes(self, origin: LatLng, destination: LatLng, mode: Mode,
                     alternatives: int = 3) -> list[ProviderRoute]: ...

@dataclass(frozen=True)
class ProviderRoute:
    polyline: list[tuple[float, float]]  # (lat, lng), decoded
    distance_m: int
    duration_s: int
    warnings: list[str]                  # e.g. provider beta notices we must show
```

The adapter maps our modes to the provider's modes, normalises errors (no route, timeout, quota, bad response), and
never logs coordinates. Switching providers is a config value (`ROUTE_PROVIDER=ors|fake`).

---

## 5. All-India design: regions, readiness and the hexagon grid

### Regions

A **region** is a place where past-report data could be scored: a city, a district, a campus, or a whole state. The
`regions` table (§7) has one row per region with:

- **Identity.** Country (IN), state, district or city, and the official **LGD code** (Local Government Directory) where
  one exists, so a region is identified the same way as in government data.
- **Boundary.** A simplified polygon, used **only on the server** to decide which region a route is in. It's
  simplified to about 50–100 m so it stays small.
- **Readiness status.** One of `NONE`, `DEMO`, `PILOT`, `LIVE` or `STALE` (below).
- **Its own dataset snapshots,** with coverage and a scoring manifest (§7).

**Boundary sources and licences.** These are needed for the server-side lookup only:

| Source | Licence | Use |
|---|---|---|
| OpenStreetMap admin boundaries (`boundary=administrative`; states are `admin_level=4`, districts usually `admin_level=5`) | ODbL 1.0, attribution "© OpenStreetMap contributors" | Default source. Imported offline by `import_regions.py` from the Geofabrik India extract |
| Survey of India administrative boundaries | Check the terms on the Survey of India portal before use | Preferred if a boundary is ever **shown** to users |
| LGD codes (`lgdirectory.gov.in`) | Government data; codes only, not polygons | The stable identifier for a state or district |
| Campus or city polygons drawn with a data partner | As agreed with the partner | Pilot regions smaller than a district |

**Rule:** we never draw region boundaries on the map. India's external boundaries are sensitive, and the lookup
doesn't need them. If a boundary is ever displayed, it must come from Survey of India-compliant data. Coverage is
shown as cells, not as administrative outlines.

### Readiness gate (per region)

Scoring is turned on per region, only after it passes this gate. It is checked by an admin on the Map data page and
recorded with who approved it and when.

| Check | Rule |
|---|---|
| Permission | A written data-sharing agreement or an open licence that allows aggregated geographic use |
| Precision | The location precision is known and fine enough for the cell size (cell edge ≥ 2 × precision) |
| Coverage | A coverage polygon, a time window of complete months, categories and an update cadence are all known |
| Volume | Enough records for stable aggregates after suppression (at least 70% of the cells inside coverage are not suppressed) |
| Freshness | The newest data is no older than the configured limit (default 18 months) |
| Documentation | Source, dates, known reporting limits and the licence are written into the dataset manifest |
| Review | The method and wording were checked by someone outside the build team, and by the partner for real data |

| Status | Meaning | What the user sees |
|---|---|---|
| `NONE` | No approved data | Normal routes + safe places, "No past-report data for this area" |
| `DEMO` | A synthetic dataset, labelled | Scoring, with the permanent **"DEMO – simulated data"** strip; opt-in per user in settings |
| `PILOT` | Real partner data, internal testers only | Scoring for `ops` and `admin` claims and allowlisted testers |
| `LIVE` | Real data, gate passed | Scoring for everyone with the feature |
| `STALE` | Past the freshness limit | Like `NONE`, plus "Past-report data for this area is out of date" |

### The India-wide hexagon grid

We use PostGIS **`ST_HexagonGrid`**, so no new dependency is needed. It's available in PostGIS 3.1+, and Supabase has
3.3.7.

- **One projection for all of India:** EPSG:7755, "WGS 84 / India NSF LCC". It is a metre-based projection covering
  the whole country, already in Supabase's `spatial_ref_sys`. `ST_HexagonGrid` anchors its grid to the projection's
  origin, so cells of the same size line up across every region. A cell is identified by `(size_m, i, j)`.
- **The grid is never stored India-wide.** Only cells that hold data or coverage for a dataset are kept. A
  30 × 30 km city at a 250 m edge is about 5,000 cells.
- **Resolution is chosen per region from data precision:**

| Location precision of the source | Hexagon edge |
|---|---|
| Exact or within 50 m (partner data with points) | 150–250 m |
| Snapped to street segments or within 100–200 m | 300–500 m |
| Ward or locality level | 1–2 km; scoring only for long routes, and coverage shown as coarse |
| District level (NCRB) | Not used for scoring (see §6) |

---

## 6. Data sources for India, honestly

| Source | What it can be used for | What it can't do |
|---|---|---|
| **NCRB "Crime in India"** via data.gov.in (Government Open Data Licence – India) | State and district **context** on the "Why this route?" sheet, at most ("District figures are annual totals") | **No route scoring.** Annual district totals say nothing about streets. Never spread them over a map |
| **State or city police, municipalities** (partnership) | The only realistic source of street-level, aggregated past reports. Ask for cell-level aggregates or points rounded to the agreed precision, with categories and months | Needs a written agreement. Availability and licence vary by state. Don't assume a public API exists |
| **Colleges and campuses** (partnership) | Small pilot regions, such as a campus and its approach roads, from security logs aggregated by the college | Small numbers mean heavy suppression. Needs privacy review with the college |
| **Synthetic demo** (made by us) | Showing the workflow in a chosen region | Always labelled "DEMO – simulated data". Never mixed with real data. Never presented as describing real streets |
| **Maitri's own SOS data** | **Never used as "crime data"** | An SOS is a person asking for help, not a verified incident. Using it would expose users and create a feedback loop: busy routes get more SOSes, so they look worse, so users are steered away, and so on. At most a far-future research idea: aggregated, real SOSes only (never practice), with explicit consent and an independent review |

**Synthetic demo rules.** Demo datasets are generated per region by `build_region_dataset.py --synthetic`, with a
fixed seed and a smooth random field. They are not shaped by any real place, business or community, and every
response, card and map layer says DEMO. A demo region is shown only to users who turn on "Show demo data" (off by
default), and to testers.

---

## 7. Database design

Migrations go in `backend/alembic/versions/` and follow the existing idempotent style (`CREATE ... IF NOT EXISTS`,
cascades so account deletion keeps working). Geometry stays out of the API's ORM models where raw SQL is clearer,
like `admin_incidents.py`.

```sql
-- Regions: server-side lookup only (never sent to the app as polygons).
CREATE TABLE regions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  country char(2) NOT NULL DEFAULT 'IN',
  state varchar(80) NOT NULL,
  district varchar(120),
  name varchar(160) NOT NULL,                       -- display name, translated in the app
  level varchar(12) NOT NULL CHECK (level IN ('STATE','DISTRICT','CITY','CAMPUS')),
  lgd_code varchar(16),
  boundary geography(MultiPolygon, 4326) NOT NULL,  -- simplified
  boundary_source varchar(40) NOT NULL,             -- 'OSM', 'SOI', 'PARTNER'
  boundary_licence varchar(80) NOT NULL,
  status varchar(8) NOT NULL DEFAULT 'NONE' CHECK (status IN ('NONE','DEMO','PILOT','LIVE','STALE')),
  active_dataset_id uuid,                           -- FK added below
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_regions_boundary ON regions USING gist (boundary);

-- One immutable snapshot of one source for one region.
CREATE TABLE region_datasets (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  region_id uuid NOT NULL REFERENCES regions(id) ON DELETE CASCADE,
  kind varchar(10) NOT NULL CHECK (kind IN ('SYNTHETIC','PARTNER','OPEN')),
  source_name varchar(160) NOT NULL,
  licence varchar(120) NOT NULL,
  period_from date NOT NULL, period_to date NOT NULL,   -- complete months
  location_precision_m integer,
  cell_size_m integer NOT NULL,
  min_count integer NOT NULL DEFAULT 5,                 -- suppression threshold
  d_ref double precision NOT NULL,                      -- fixed reference density (manifest)
  manifest jsonb NOT NULL,                              -- categories, method version, limits, notes
  approved_by uuid REFERENCES users(id) ON DELETE SET NULL,
  approved_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE regions ADD CONSTRAINT fk_regions_dataset
  FOREIGN KEY (active_dataset_id) REFERENCES region_datasets(id) ON DELETE SET NULL;

-- Aggregated cells. Only cells inside the dataset's coverage are stored.
CREATE TABLE exposure_cells (
  dataset_id uuid NOT NULL REFERENCES region_datasets(id) ON DELETE CASCADE,
  i integer NOT NULL, j integer NOT NULL,
  geom geometry(Polygon, 7755) NOT NULL,                -- from ST_HexagonGrid(cell_size_m, ...)
  cell_index real,                                       -- 0–100; NULL = suppressed or unknown, never 0
  PRIMARY KEY (dataset_id, i, j)
);
CREATE INDEX ix_exposure_cells_geom ON exposure_cells USING gist (geom);

-- Safe places other than police (police stay in police_stations).
CREATE TABLE safe_places (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  type varchar(10) NOT NULL CHECK (type IN ('HOSPITAL','PHARMACY')),
  name varchar(200) NOT NULL,
  phone varchar(32),
  open_24h boolean NOT NULL DEFAULT false,
  location geography(Point, 4326) NOT NULL,
  source varchar(8) NOT NULL DEFAULT 'OSM' CHECK (source IN ('OSM','ADMIN')),
  osm_id varchar(40) UNIQUE,
  licence varchar(40) NOT NULL DEFAULT 'ODbL-1.0',
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_safe_places_location ON safe_places USING gist (location);

-- Usage counters: counts only, no coordinates. Rows older than 7 days are deleted by the retention loop.
CREATE TABLE route_insights_usage (
  day date NOT NULL,
  user_id uuid REFERENCES users(id) ON DELETE CASCADE,   -- NULL row = the global daily total
  count integer NOT NULL DEFAULT 0,
  last_at timestamptz,                                   -- for the per-user minimum gap
  UNIQUE NULLS NOT DISTINCT (day, user_id)
);
```

**One query for all safe places.** This is a view, `safe_places_all`, so the app and scoring see one list:

```sql
CREATE VIEW safe_places_all AS
  SELECT id, 'POLICE'::varchar AS type, name, phone, true AS open_24h, location, source FROM police_stations
   WHERE active
  UNION ALL
  SELECT id, type, name, phone, open_24h, location, source FROM safe_places;
```

Police stations keep their existing admin flow (`/admin` → Police stations, verify, deactivate).
`import_safe_places_osm.py` fills `police_stations` the same way `import_police_osm.py` does today: OSM rows are
unverified, and verified or edited rows are never overwritten.

---

## 8. Routing provider

Checked on the official pages on **27 December 2026**. They show no "last updated" date, so check again before
launch: openrouteservice.org/plans (now `account.heigit.org/info/plans`), the Terms of Service
(`account.heigit.org/info/tos`) and the hosted API restrictions (`giscience.github.io/openrouteservice/hosted-api-restrictions`).

### Decision: openrouteservice (HeiGIT) is the primary provider

openrouteservice ("ORS") is run by HeiGIT gGmbH, a non-profit in Heidelberg, Germany. Its routing is built on
OpenStreetMap.

| | **openrouteservice Standard plan (what we use)** |
|---|---|
| Price | **0 €**: "Free to use for everyone". No billing account and no card |
| Directions V2 | **2,000 requests a day, 40 a minute** |
| Geocoding (search, autocomplete, reverse share one limit) | **3,000 a day, 100 a minute** |
| POIs | 500 a day, 60 a minute (we don't use it: safe places are imported offline, §9) |
| Alternative routes | Up to **3** alternatives (`alternative_routes.target_count`). Only for routes up to **100 km** ("Distance for alternative and round-trip routes: 100 km") |
| Maximum route distance | 6,000 km for foot and driving profiles; 50 waypoints |
| Profiles we use | Walk → `foot-walking`; Car → `driving-car`; **Two-wheeler → `driving-car` for now** (ORS has no motorcycle or scooter profile), with the note "Two-wheeler uses car roads for now" |
| Attribution (terms, exact text) | **"© openrouteservice by HeiGIT \| Data from OpenStreetMap"**. Shown on the map screen and in "Why this route?" |
| Licence of results | "Results obtained from openrouteservice in any context are licensed under CC-BY-SA 4.0". So we **may** score a route against our own cells and show it on any map, with attribution and share-alike for the results |
| Caching | The terms don't restrict caching; results are CC-BY-SA 4.0. **We still don't cache routes**, because every route starts or ends at a user's location (§16). Phase 0 caches nothing from ORS |
| Over the limit | "the API will return an error message. If you repeatedly exceed the limits, your access to the API will be temporarily blocked". That's why our own caps sit well below theirs |
| Safety disclaimer | ORS advises against use "as your primary or sole information source for crucial … routing and navigation applications, such as emergency and rescue". Plan my route is trip planning, not emergency routing: SOS never depends on it, and the screen says "In danger? Hold SOS" |
| Personal data | The terms list as prohibited: "Transmit personal data (apart from the data required by the HeiGIT account management)". We send **only two coordinate pairs and a profile**: no user ID, name, phone, token or device ID, and the requests come from our server, not the phone. See §18 risk 1 |

**API details** (ORS Core 10.2.0 docs and the API playground):
- `POST {ORS_BASE_URL}/v2/directions/{profile}/geojson`, key in the `Authorization` header.
- The playground lists the server as `https://api.heigit.org/openrouteservice`. The base URL is a setting, so the
  older `https://api.openrouteservice.org` host can be used if needed.
- Body: `coordinates` ([lng, lat] pairs), `instructions: false`, and, for routes up to 100 km,
  `alternative_routes: {target_count: 3, weight_factor: 1.4, share_factor: 0.6}`. The docs give 1.4 and 0.6 as the
  defaults: alternatives up to 1.4× the cost of the best route, sharing at most 60% of it.

### Collaborative plan (to apply for)

"If your application is in a humanitarian, academic, governmental, or not-for-profit organisation, you may be eligible
for the collaborative plan." It's also 0 €, with **Directions 10,000 a day / 60 a minute** and **Geocoding 15,000 a
day / 150 a minute**. You apply in the HeiGIT dashboard "using your organisation email". As a student team we
could apply with a college email once Phase 0 works. The caps below then go up by changing settings, not code.

### Caps that keep us inside the free limits

| Limit | Ours (default) | ORS Standard |
|---|---|---|
| Server, per day | **1,500** route requests (`ROUTE_INSIGHTS_DAILY_CAP`) | 2,000 |
| Server, per minute | **30** (`ROUTE_INSIGHTS_PER_MINUTE`) | 40 |
| Per user, per day | **30** (`ROUTE_INSIGHTS_USER_DAILY`) | – |
| Per user, gap between requests | **3 s** (`ROUTE_INSIGHTS_MIN_GAP_S`) | – |

- One app request is **one** ORS request: the alternatives come back in the same response.
- The day is counted in UTC, because ORS resets on its own clock; our cap leaves 25% headroom.
- When a cap is hit, the app shows **"Route planning is busy, try again later"**, plus "Open Google Maps" (the free
  Maps URLs hand-off, §14).
- If ORS answers 429 anyway, we stop calling it for 60 s and show the same message.
- The counters are in the database, so they hold across restarts, and they store counts only, never places.

### Google Routes API: optional and disabled

Kept as a second adapter for **real two-wheeler routes later**, because ORS has none. It stays **off** ("fake" or
unset) until you approve a billing account. The figures checked today, for when we decide:
- India pricing has large free monthly caps: Essentials 70,000, Pro 35,000, Enterprise 7,000.
- Two-wheeler routing is billed as Enterprise. Walking and two-wheeler routes are beta and need a warning in the app.
- Google's terms allow caching only lat/lng (for 30 days), and say "Customer will not create content based on Google
  Maps Content", so scoring Google routes would need a legal check first.

GraphHopper is not planned. Its free plan is non-commercial only, and its terms exclude emergency-service use.

### The adapter

```python
class RoutingProvider(Protocol):
    name: str
    attribution: str
    async def routes(self, origin: LatLng, destination: LatLng, mode: Mode) -> ProviderResult: ...
```

- `providers/ors.py`: the default. It maps modes to profiles, asks for alternatives only when the straight-line
  distance is under 100 km, and has an 8 s timeout. Errors become `NoRoute`, `ProviderTimeout`, `ProviderBusy` or
  `ProviderError`.
- `providers/fake.py`: deterministic routes, for tests and for running without a key.
- `providers/google_routes.py`: later, behind approval. Not written in Phase 0.
- `ROUTE_PROVIDER=ors|fake`, key in `ORS_API_KEY` (a Render secret). The app never sees the key.

### Place search (optional)

No Google Places. Phase 0 has:
- **Saved places:** Home, College and Work, set by tapping the map, stored **on the phone only**.
- **Tap on the map,** or paste coordinates.

**Optional later:** ORS geocoding (Pelias) autocomplete through our server.
- It fits the free limits: 3,000 a day and 100 a minute, a separate limit from directions.
- ORS asks that "Requests should be throttled when using this endpoint".
- We would wait 400 ms after typing stops, need at least 3 characters, limit to India (`boundary.country=IN`), and
  cap it at 20 searches per user per day and 2,000 a day overall.
- The search text is sent to HeiGIT and not logged by us. Results are OpenStreetMap, OpenAddresses, GeoNames and
  Who's On First data, so the OSM attribution applies.
- Proposed for B2 or later, if you approve; not in B1.

---

## 9. Safe places layer

**What we include:**
- **Police stations:** our existing `police_stations` rows plus OSM `amenity=police`.
- **Hospitals:** OSM `amenity=hospital`.
- **24-hour pharmacies:** OSM `amenity=pharmacy` with `opening_hours=24/7`. Other pharmacies are left out, to keep the
  layer small and useful at night.

**Import: offline, never at request time.** `backend/scripts/import_safe_places_osm.py` (built in B1):
- **Overpass, one state per request,** by its ISO 3166-2 code (West Bengal is `IN-WB`), with at least 30 s (default
  60 s) between states, a back-off on 429 or 504, and a generic User-Agent.
- **Each answer is cached for 7 days** in `backend/.osm_import/` (gitignored), so a dry run followed by an import
  asks Overpass once. `--all` records finished states and resumes where it stopped.
- **Deduplication:**
  - By `osm_id`.
  - The same kind of place with the same name within 50 m: OSM often maps one hospital as a point and a building.
  - An OSM police station within 50 m of one an admin added.
  - Verified or edited police stations are never overwritten, and unchanged rows aren't rewritten.
- **We never call Overpass while the app is running.** Refresh monthly at most, by hand.
- **Alternative for all of India:** the Geofabrik extract (1.6 GB; six zones, for example Eastern 237 MB), filtered
  with `osmium tags-filter`. It needs no shared API, but needs osmium installed.

**Size against the 500 MB limit.** Measured on 27 December 2026 (B1, on a local copy of the database; OSM data of
that day):

| West Bengal | Rows | Size with indexes |
|---|---|---|
| Police stations | 166 (20 with a phone number) | `police_stations` ~0.1 MB |
| Hospitals | 1,191 (164 with a phone number) | `safe_places` ~0.5 MB |
| 24-hour pharmacies | 6 | (in `safe_places`) |
| **Total** | **1,363** | **~0.6 MB, about 450 bytes a row** |

At that rate, even 100,000 rows for all of India would be about 45 MB. OSM coverage is thin: 166 police stations is
far fewer than West Bengal really has, and few rows have phone numbers. Admins can add and verify stations on
/admin, as today.

**Attribution (ODbL 1.0):** "© OpenStreetMap contributors". It goes in the "Why this route?" sheet, under the safe-place
list, and on the Privacy & data and licences page. The `licence` column records it per row. Rows changed by an admin
remain a derived database under ODbL. Contributing fixes back to OSM is encouraged, but it's done in OSM, not
automatically.

---

## 10. Scoring: past reports along a route

The scoring core from version 1.1 stays. Only the implementation moves into PostGIS.

### Cell index (per dataset, computed offline)

```
D(c) = record_count(c) / (cell_area_km2 × observed_months)     # selected categories, plain counts in MVP
I(c) = 100 × min(D(c) / D_ref, 1)                               # D_ref fixed in the dataset manifest
```

- **Suppression:** cells with `0 < count < min_count` (default 5) get `cell_index = NULL`, which means unknown.
- **Zero:** cells inside coverage with 0 records get `I = 0`. That's a known zero, and it's still shown with coverage.
- **Outside coverage:** cells aren't stored at all, so that part of the route counts as unknown.
- **Time of day:** used only if a dataset has reliable hour-level times and enough records. Month-level data is never
  split into "night" and "day".

### Route index and coverage, in PostGIS

The intersection is computed in EPSG:7755, and lengths are measured on geography, so they're in true metres. Each
part of the route is counted once, because the hexagons don't overlap.

```sql
WITH r AS (
  SELECT ST_Transform(ST_SetSRID(ST_GeomFromGeoJSON(:route_geojson), 4326), 7755) AS g
),
pieces AS (
  SELECT c.cell_index,
         ST_Length(ST_Transform(ST_Intersection(c.geom, r.g), 4326)::geography) AS len_m
    FROM exposure_cells c, r
   WHERE c.dataset_id = :dataset_id AND ST_Intersects(c.geom, r.g)
)
SELECT (SELECT ST_Length(ST_Transform(g, 4326)::geography) FROM r)        AS total_m,
       COALESCE(SUM(len_m) FILTER (WHERE cell_index IS NOT NULL), 0)       AS known_m,
       SUM(len_m * cell_index) FILTER (WHERE cell_index IS NOT NULL)       AS weighted
  FROM pieces;
```

```
coverage       = known_m / total_m
exposure_index = weighted / known_m            # only if coverage ≥ min_coverage, else unavailable
```

The pure functions `score_route` and `balanced_cost` from version 1.1 §9.6 move to `route_insights/scoring.py`
unchanged and are unit-tested on their own. A route that crosses two regions is scored only if both are DEMO or LIVE,
with the same method version. Otherwise it's unavailable.

### Fair comparison policy (kept from 1.1, with the starting defaults)

| Situation | Behaviour |
|---|---|
| Region `NONE` or `STALE` | Normal routes + safe places; "No past-report data for this area" (or "out of date") |
| Coverage below 90% for a route | No index for that route; show its coverage, never a low number |
| Coverage differs by more than 5 percentage points between routes | No "Fewer past reports" label; the cards say "Not enough data to compare" |
| Routes within 5 index points | "Similar past reports"; the faster route is preferred |
| Detour more than 40% longer than the fastest | Not labelled "Fewer past reports" or "Balanced"; still listed |
| Label unstable (the winner changes when unknown parts are set to 0 or 100) | No recommendation; the routes are shown neutrally |

### Labels

| Label | Meaning |
|---|---|
| **Fastest** | The shortest duration among the valid routes. Always shown |
| **Fewer past reports** | The lowest exposure index among comparable routes within the detour limit |
| **Balanced** | The lowest `w × duration/fastest + (1 − w) × index/100`. `w` comes from the user's setting (Fastest ↔ Fewer past reports), default 0.5 |

If one route wins two labels, it carries both. We never invent a third route to fill a label.

**Wording** (all 6 languages): "8 min longer · fewer past reports on 94% of the route we have data for". Never
"safest", "safe", "dangerous" or "X% safer".

---

## 11. API contracts

All endpoints need a Firebase ID token, return **404 when `ROUTE_INSIGHTS_ENABLED` is false**, and send
`Cache-Control: no-store` unless stated otherwise. They're added to `API_DOCUMENTATION.md` by `scripts/api_docs.py`.

| Method and path | Purpose | Phase |
|---|---|---|
| `POST /api/route-insights/routes` | Up to 3 routes + safe places along each (+ scores from Phase 1) | 0 |
| `GET /api/route-insights/safe-places?bbox=s,w,n,e` | Safe places in a bounded box, max 200, `Cache-Control: private, max-age=86400` | 0 |
| `GET /api/route-insights/cells?bbox=…&dataset=…` | Aggregated cells for the overlay (DEMO or LIVE only), max 500, cached per dataset version | 1 |
| `GET /api/admin/route-insights/regions` | Regions, status, coverage, dataset versions (admin claim) | 1 |
| `POST /api/admin/route-insights/datasets` | Register a dataset built offline (manifest + cells uploaded through R2) | 1 |
| `POST /api/admin/route-insights/regions/{id}/status` | Change status (DEMO / PILOT / LIVE / NONE), audited | 1 |

**Request**

```json
{ "origin": {"lat": 22.0667, "lng": 88.0698},
  "destination": {"lat": 22.0451, "lng": 88.0752},
  "mode": "WALK" }
```

**Response** (synthetic values)

```json
{
  "provider": "ors",
  "mode": "TWO_WHEELER",
  "notices": ["Two-wheeler uses car roads for now."],
  "region": {"status": "NONE", "name": null},
  "routes": [
    {"id": "r1", "labels": ["FASTEST"], "distance_m": 2410, "duration_s": 1800,
     "polyline": "<encoded polyline>",
     "safe_places": [{"type": "POLICE", "name": "…", "distance_m": 120}],
     "score": null}
  ],
  "attribution": ["© openrouteservice by HeiGIT | Data from OpenStreetMap", "Safe places: © OpenStreetMap contributors"]
}
```

From Phase 1, `score` is either `null` (with a `reason`) or:
`{"coverage": 0.94, "index": 25, "dataset": {"name": "…", "kind": "SYNTHETIC", "period": "2025-01/2025-12"}}`.

**Errors:** `400 INVALID_POINTS` (outside India or too far for the mode), `404` (flag off), `429 ROUTE_LIMIT`
(per user) or `429 ROUTE_DAILY_CAP` (server), `502 PROVIDER_ERROR`, `504 PROVIDER_TIMEOUT`, and `200` with
`routes: []` when there is no route. None of these responses contains coordinates in a message, and coordinates are
never logged (the request body is excluded from Sentry by the existing `telemetry.py: scrub`, extended to these
paths).

**Settings** (`config.py`, all optional):

| Variable | Default | Notes |
|---|---|---|
| `ROUTE_INSIGHTS_ENABLED` | `false` | The server flag. With it off, every endpoint is 404 |
| `ROUTE_PROVIDER` | `ors` | `fake` for tests and for running without a key. A Google adapter is not built until billing is approved |
| `ORS_API_KEY` | unset | A secret in Render. Without it, the routes endpoint answers 503 "Route planning isn't set up" |
| `ORS_BASE_URL` | `https://api.heigit.org/openrouteservice` | As listed in the ORS API playground |
| `ROUTE_INSIGHTS_USER_DAILY`, `ROUTE_INSIGHTS_MIN_GAP_S` | `30`, `3` | Per user |
| `ROUTE_INSIGHTS_DAILY_CAP`, `ROUTE_INSIGHTS_PER_MINUTE` | `1500`, `30` | Under ORS Standard's 2,000 a day and 40 a minute. Raise for the Collaborative plan |
| `ROUTE_INSIGHTS_SAFE_PLACE_RADIUS_M` | `300` | |

**App flag:** `BuildConfig.ROUTE_INSIGHTS` (true in beta builds), and the server's `features.route_insights` in the
profile response. The Home card and entry points appear only when both are true.

---

## 12. App screens and UI spec

The screens follow Maitri's look: the palette (`maitriPalette()`), the Inter font, rounded cards, and **outlined
icons** like the Profile → Safety, your way rows. Everything has light and dark versions and supports larger text
(`FitText`).

### A. Plan my route (full-screen map)

- **The map:** `MaitriMapCard` full screen, with the light or dark style. Safe-place markers use outlined icons: a
  shield-star badge for police (`ic_police_badge_outline`), a cross for hospitals, a pill for pharmacies.
- **Top card, From:** "Your location" (default) or "Point on map".
- **Top card, To:** "Tap the map to choose", or one of the **saved places** chips: Home, College, Work (set once by
  tapping the map, stored on the phone only). Coordinates can be pasted too. No Google Places. ORS autocomplete is an
  optional later step (§8).
- **Mode chips:** Walk · Two-wheeler · Car. They're outlined when off and filled with the accent when on, and each has
  a content description.
- **Bottom sheet:** collapsed shows the best two cards; expanded shows all of them.

### B. Route comparison cards

- **Header:** a label chip ("Fastest", "Fewer past reports", "Balanced"; one card can show two).
- **Time and distance:** "34 min · 2.7 km", plus "+4 min" against the fastest.
- **Safe places passed:** "2 police · 1 hospital".
- **Past reports** (Phase 1, ready regions only): coverage "Data covers 94% of this route". If unavailable: "No
  past-report data here".
- **Line style:** the fastest route is a solid line; fewer past reports is long dashes; balanced is dots. Widths and
  `zIndex` differ, and a legend under the sheet explains them. Colour is never the only difference.
- **Actions:** **Go ▸** (§14) · **Share this route** · **Why this route?**

### C. "Why this route?" sheet

- **Plain reasons:** "Fastest of 3 routes." "8 min longer, fewer past reports on the parts of the route we have data
  for."
- **Source:** dataset name, kind (DEMO / partner), period ("Jan–Dec 2025"), and "updated monthly".
- **Limits:** "Past reports depend on what was reported and recorded. Fewer reports doesn't mean a place is safe."
- **Notices:** for example, "Two-wheeler uses car roads for now."
- **Attribution:** "© openrouteservice by HeiGIT | Data from OpenStreetMap". Also shown in small text on the map
  screen.
- **At the bottom:** a red "In danger? Hold SOS" button that goes to Home's SOS, plus "Call 112".

### D. No-data and demo states

- **No data:** a neutral banner, "No past-report data for this area. Routes and safe places only." Cards show no
  labels except "Fastest".
- **Demo region:** a permanent strip at the top, **"DEMO – simulated data"**. It can't be dismissed, and it's repeated
  on every card and in the sheet.
- **Over a limit:** "Route planning is busy, try again later", with **Open Google Maps**.
- **Two-wheeler:** a small note under the mode chips, "Two-wheeler uses car roads for now".
- **Offline:** "You're offline. Routes need a connection." The safe places already loaded stay visible.

### Wording and languages

All text goes through `tr("…")` and `tools/i18n.py`, in all 6 languages. Non-English strings get a `review: native`
note in `app/src/main/assets/i18n/` until a native speaker has checked them. Short sentences, no jargon. Units: km
and m, minutes; times in IST.

### Accessibility

- Every chip, marker and card has a content description.
- Route styles differ by pattern, not only colour.
- Touch targets are at least 48 dp.
- TalkBack reads cards in order: label, time, distance, safe places, data.

---

## 13. Integration points

| Where | What |
|---|---|
| **Home** | A third quick-action card, **"Plan my route"**, next to Share my trip and Check in, with an outlined route icon. Shown only when the flag is on |
| **Share my trip** | A new first step, **"Plan a route first (optional)"**. It opens Plan my route with `purpose=share`. The chosen destination and a route summary (time and mode, not the line) are added to the trip session, so the circle sees "Heading to (point on map), about 25 min". They're stored only for the session's lifetime and deleted when it ends, the same as trip locations today |
| **Profile → Safety, your way** | Three rows in the existing style: **Default travel mode** (Walk / Two-wheeler / Car); **Route preference**, a slider from Fastest to Fewer past reports (default the middle, shown from Phase 1); **Show safe places** (on); and **Saved places** (Home, College, Work). Saved on the phone. In Phase 1, a **Show demo data** switch (off) |
| **/admin → Map data** | A new tab for the `admin` claim. It shows regions and status, coverage per dataset (a cells map using the existing Google Maps JS setup, no boundaries), datasets awaiting approval, a demo on/off toggle per region, and status changes. Every action goes into `admin_audit_log` |
| **Privacy & data** (app) and the privacy page (`docs/site`) | New paragraphs: what is sent to the routing provider, that we store nothing about routes, and the data sources and attribution (§16) |
| **Health** | `/health` and `/ready` unchanged. `/health/db` stays as it is. No new keep-alive traffic |

---

## 14. Navigation hand-off to Google Maps

After the user picks a route, **Go ▸** opens the Google Maps app with a **Maps URLs** directions link. "You don't need
a Google API key" and opening one "doesn't incur Google Maps Platform usage charges".

```
https://www.google.com/maps/dir/?api=1
  &destination=<lat>,<lng>
  &travelmode=walking | two-wheeler | driving
  &waypoints=<lat,lng>%7C<lat,lng>%7C<lat,lng>
  &dir_action=navigate
```

- **Waypoints:** up to **3**, sampled from the chosen route at about 25%, 50% and 75% of its length, and nudged to the
  route's own vertices. That's the limit Google gives for mobile browsers ("up to three waypoints supported on mobile
  browsers"); the page doesn't state a separate limit for the Android app, so we use the safe number.
- **Origin:** left out, so Maps starts from the phone's location and can begin turn-by-turn.
- **Two-wheeler:** works in India. Google notes it "works only if you're physically located in the country that
  supports two-wheelers".
- **Length:** URLs are limited to 2,048 characters.
- **Fallback:** if Google Maps isn't installed, we use the existing `openNavigation` fallback (a `geo:` link to the
  destination, with no waypoints).
- **Warning,** shown once before leaving the app: "Google Maps may change the route while you travel. Maitri can't see
  the route there. Keep Share my trip on if you want your circle to follow."
- **Our coordinates:** the waypoints come from an ORS route (CC-BY-SA 4.0 results, OSM data). A Maps URLs link
  needs no key and calls no paid API. Google Maps may route differently between the waypoints; we keep nothing.

---

## 15. Free-tier budget

| Resource | Limit | Expected use | How we stay inside |
|---|---|---|---|
| **Supabase database** | 500 MB | Today about 20 MB. Safe places: West Bengal measured at ~0.6 MB; all of India estimated ≤ 45 MB. Regions (simplified) ≤ 15 MB. Cells ~1–3 MB per region snapshot, keeping 2 snapshots per region. Usage counters < 1 MB | The feature's budget is ≤ 150 MB. Polygons are simplified, only covered cells are stored, and old snapshots are deleted. An admin warning at 350 MB total (`pg_database_size`) |
| **Supabase egress** | 5 GB a month (database → Render counts) | Safe places ≤ 200 rows × ~100 B; scoring returns 3 small rows | Capped `LIMIT`s, only the needed columns, aggregates computed in SQL |
| **Supabase inactivity** | Free projects pause after 1 week of inactivity | Unchanged by this feature | The daily `/health/db` ping (see `DEPLOYMENT.md`) |
| **Render bandwidth** | Not stated on Render's free-tier page (it's shown in the dashboard); we plan against **5 GB a month** | A route response is about 10–20 KB gzipped (3 encoded polylines). A safe-places response is ≤ 20 KB. A cells response is ≤ 60 KB | That's about 150,000 route responses a month within 5 GB. Encoded polylines rather than GeoJSON. Cells and safe places are fetched only on camera idle, for the visible box, cached per dataset version on the phone, and capped per response |
| **Render CPU and RAM** | 0.1 CPU, 512 MB, one worker | Per comparison: JSON parsing, polyline decoding (3 × ≤ 2,000 points), one SQL query | No geometry libraries in Python. No database session held during the provider call. Polylines simplified to ≤ 500 points before SQL (`ST_Simplify` in SQL from Phase 1) |
| **Supabase pool** | 10 connections | ≤ 1 connection per comparison, for < 100 ms | No concurrency changes |
| **openrouteservice** | Standard: Directions 2,000 a day / 40 a minute; Geocoding 3,000 / 100 | ≤ 1 ORS call per comparison | Our caps: 1,500 a day, 30 a minute, 30 per user a day (§8). No billing account exists, so nothing can bill |
| **Google Maps SDK (app)** | Current setup | Plan my route adds map loads | Unchanged: only the Maps SDK for Android is used on the phone |

---

## 16. Privacy, security and legal

- **DPDP Act 2023:** collect only what's needed, for a stated purpose.
  - Route endpoints are processed in memory to answer one request, then dropped. No route history is kept.
  - The user's settings (mode, preference) stay on the phone.
  - The Digital Personal Data Protection Rules were notified in **November 2025** and apply in phases, so check the
    current status before a public launch. This document is not legal advice.
- **No logging of coordinates:**
  - Request bodies and coordinates are never logged, and never sent to Sentry. The `telemetry.py: scrub` coverage is
    extended, and a test checks it (§17).
  - Usage counters store only counts.
- **Provider disclosure:** the in-app Privacy & data text and the web privacy page say "When you plan a route, the
  start and end points are sent to openrouteservice (HeiGIT, Germany) to find routes, without your name or account.
  Maitri doesn't keep them."
- **Data partners:**
  - We receive aggregates or rounded points only, under a written agreement that states the purpose, retention and
    deletion.
  - Raw partner files are processed offline and deleted after the dataset is built. They're never stored in R2 or the
    database.
- **Small counts** are suppressed (`min_count`). The cells endpoint uses fixed category sets only, so users can't run
  difference queries. Cells are returned only for DEMO or LIVE datasets.
- **No stigma:** no area names with scores, no "unsafe area" labels, no demographic data, and no notifications about
  areas.
- **Licences and attribution:**
  - **OSM:** ODbL 1.0, "© OpenStreetMap contributors".
  - **openrouteservice:** "© openrouteservice by HeiGIT | Data from OpenStreetMap"; results CC-BY-SA 4.0.
  - **Google:** the map, attribution as the SDK shows it.
  - **NCRB and data.gov.in:** GODL-India, cited where used.
  - **Partners:** per agreement.
  - All of these are listed on a licences page in Privacy & data.
- **Boundaries:** region polygons are used only on the server and never displayed (§5).
- **Security:**
  - The existing Firebase token check runs on every request, and the admin claim is checked on every admin call.
  - The provider key exists only in Render env vars.
  - SQL is parameterised, and inputs are strictly validated (India bounding box, distance limit, mode enum).

---

## 17. Phased plan, acceptance criteria and tests

### Phase 0: routes, safe places, share route (no incident data)

**Build:**
- **Backend:**
  - Migrations for `regions` (table only, all `NONE`), `safe_places`, `safe_places_all` and `route_insights_usage`.
  - `import_safe_places_osm.py`: West Bengal first, then all of India after reporting the size.
  - The provider adapter (openrouteservice + fake), `POST /routes` and `GET /safe-places`.
- **App:**
  - Screens A, B and the "no data" state of D.
  - The Home card, the Share my trip step, the settings rows (default mode, show safe places, saved places), and the
    Go ▸ hand-off.
- **Flags:** both off by default; on for beta testers.

**Acceptance criteria:**
- In any Indian city, up to 3 de-duplicated routes for walk, two-wheeler and car, with safe places within 300 m.
- Two-wheeler requests use `driving-car` and carry the "Two-wheeler uses car roads for now" notice. Google is never
  called.
- No coordinates appear in logs, Sentry or the database after a run. Verified by a test and by inspecting the tables.
- Daily caps and per-user limits work, and the 429 messages are clear.
- Go ▸ opens Google Maps with ≤ 3 waypoints. Share this route starts a trip with the destination.
- The safe places import adds ≤ 45 MB, measured and reported.
- With the flag off, every endpoint is 404 and the app shows no entry points. All existing tests pass.

**Tests:**
- **Provider adapter, with mocks:** one route, three routes with duplicates, no route, timeout, quota error,
  malformed JSON.
- **Limits:** the per-user limit, the minimum gap and the daily cap.
- **Validation:** bbox (too large, outside India, inverted) and request validation.
- **Safe places:** distances, the 200 cap, and the view merging police.
- **Flag off:** every endpoint returns 404.
- **Logs:** a log and Sentry scrub test with coordinates in the request.
- **App:** UI tests for the happy path, no route, error and over-the-limit; screenshots in light and dark at 100% and
  130% text.

### Phase 1: synthetic demo regions + exposure scoring + comparison

**Build:**
- **Data:** `import_regions.py` (simplified OSM boundaries for the states and the demo districts) and
  `build_region_dataset.py --synthetic`. Cells are made with `ST_HexagonGrid` in EPSG:7755.
- **Backend:** scoring SQL + `scoring.py`, labels, and the `/cells` overlay.
- **App:** "Why this route?" (C), the demo strip (D), the route preference slider and the Show demo data switch.
- **Admin:** a minimal "Map data" page: list regions, approve a dataset, toggle DEMO.

**Acceptance criteria:**
- **Labelling:** in a DEMO region, scores appear only with the DEMO strip, and only for users with Show demo data
  on.
- **Unknown handling:** unknown and suppressed cells never count as zero, verified by tests. The coverage rules in §10
  are enforced.
- **Wording:** no "safest" anywhere (a string test fails on banned words in all 6 languages).
- **Speed:** scoring 3 routes takes < 300 ms in SQL for a city-size dataset.

**Tests:**
- **Scoring core:** the pure functions with the worked example from 1.1 §9.5 (A 0.810, B 0.7583, C 0.7617).
- **SQL scoring:** against a fixture grid, covering known and unknown lengths, a route along a cell edge (counted
  once), a route leaving coverage, and a two-region route.
- **Comparison policy:** a table test for every row of §10.
- **Admin:** claim checks and audit rows.

### Phase 2: first real data partner region

**Build:**
- **Agreement:** a data-sharing agreement with one partner, such as a city police unit, a municipality or a college,
  and a privacy review.
- **Dataset:** `build_region_dataset.py --partner` (offline; raw files deleted after the build). The region becomes
  `PILOT` (testers) and then `LIVE` after the gate.
- **Context:** optional NCRB district context on the sheet.

**Acceptance criteria:**
- The readiness gate in §5 is documented and approved for the region, and the partner has signed off on the wording.
- `PILOT` is visible only to the `ops` and `admin` claims and allowlisted testers.
- A rollback to `NONE` takes one admin action and is audited.

**Tests:**
- **Status visibility:** a status matrix (who sees what in NONE, DEMO, PILOT, LIVE and STALE).
- **Freshness:** a dataset past its limit turns the region to STALE.
- **Suppression:** suppression on the partner fixture.

### Phase 3: more regions and admin tooling

**Build:**
- **Admin:** dataset upload through R2, coverage maps per dataset, and freshness reminders.
- **Data:** more partner regions, and region search on the admin page.
- **Optional:** a GraphHopper adapter, if needed (§18).

**Acceptance criteria:**
- Adding a region takes no code change.
- The database stays ≤ 150 MB for the feature, with 10 regions.

**Tests:**
- **Load:** a test of 50 comparisons a minute on a free-tier-sized setup.
- **Retention:** old snapshots are deleted when a new one is activated.

---

## 18. Risks and open questions

| # | Question or risk | Plan |
|---|---|---|
| 1 | ORS terms prohibit transmitting "personal data". Are a start and end point, sent by our server with no identity, personal data? | We send only coordinates and a profile, never an account, token or device ID, and we don't store or log them. Before a public launch, ask HeiGIT support to confirm this use is fine, and say so in our privacy text |
| 2 | ORS is a free shared service with no uptime promise, and repeated over-limit use can get the key blocked | Our caps sit 25% under theirs; on a 429 we back off for 60 s. Plan my route is optional: SOS and Share my trip never depend on it |
| 3 | Alternatives only up to 100 km, and sometimes ORS finds fewer than 3 | Over 100 km we ask for one route and say "One route found". The app never invents routes |
| 4 | No real two-wheeler routing (ORS has no such profile) | `driving-car` with a visible note. Google's two-wheeler routing stays an optional, disabled adapter until billing is approved |
| 5 | OSM counts for India weren't shown on taginfo | Measure with `--dry-run` for West Bengal, then estimate India before importing |
| 6 | Render's free bandwidth figure isn't on its docs page | Check the dashboard. Responses are capped regardless |
| 7 | Partner data may never arrive | Phase 0 and the DEMO mode still deliver a useful feature: routes, safe places, sharing |
| 8 | Place search | Saved places and map taps in Phase 0. ORS autocomplete (free, 3,000 a day) is optional and needs your approval. Google Places is not used |
| 9 | Higher limits | Apply for the ORS Collaborative plan (academic or non-profit; Directions 10,000 a day) with a college email |

---

## 19. Later, and not planned

**Later, with review:**
- **Community reporting,** with the moderation flow from 1.1 §16: reports go to a restricted queue, only approved
  aggregates enter a separate, labelled source, and nothing is real-time.
- **Exposure-aware route generation** (1.1 §17): only if re-ranking proves too limiting. It needs a routing engine we
  can't host on the free tier.

**Not planned:**
- Crime prediction or "risk forecasts".
- Facial recognition, scraping or news-based incident maps.
- Push notifications about areas.
- Using SOS data as incident data (§6).

---

## 20. References

All read on 27 December 2026 unless noted.

- **openrouteservice (HeiGIT):**
  - Plans: https://account.heigit.org/info/plans (from openrouteservice.org/plans)
  - Terms of Service: https://account.heigit.org/info/tos
  - Hosted API restrictions: https://giscience.github.io/openrouteservice/hosted-api-restrictions
  - API reference and playground (Core 10.2.0): https://giscience.github.io/openrouteservice/api-reference/ , https://playground.heigit.org/
- **Google Maps Platform pricing (global):** https://developers.google.com/maps/billing-and-pricing/pricing
- **Google Maps Platform pricing (India):** https://developers.google.com/maps/billing-and-pricing/pricing-india
- **Routes API:**
  - Usage and billing: https://developers.google.com/maps/documentation/routes/usage-and-billing
  - SKU details: https://developers.google.com/maps/billing-and-pricing/sku-details/routes
  - Alternative routes: https://developers.google.com/maps/documentation/routes/alternative-routes
  - Two-wheeler routes and their beta notice: https://developers.google.com/maps/documentation/routes/route_two_wheel
  - Two-wheeler coverage: https://developers.google.com/maps/documentation/routes/coverage-two-wheeled
- **Google Maps Platform terms:**
  - Terms of Service: https://cloud.google.com/maps-platform/terms
  - Service Specific Terms (Routes API caching, B.20): https://cloud.google.com/maps-platform/terms/maps-service-terms
- **Maps URLs:** https://developers.google.com/maps/documentation/urls/get-started
- **GraphHopper:**
  - Pricing: https://www.graphhopper.com/pricing/
  - Terms (version 9, last modified 9 Aug 2021): https://www.graphhopper.com/terms/
  - Docs: https://docs.graphhopper.com/
- **Supabase pricing:** https://supabase.com/pricing (Free: 500 MB database, 5 GB egress, pause after 1 week of
  inactivity)
- **Render free tier:** https://render.com/docs/free (0.1 CPU / 512 MB, 750 instance hours, spin-down after 15 min)
- **Geofabrik:**
  - India extract (1.6 GB; six zones): https://download.geofabrik.de/asia/india.html
  - taginfo for India: https://taginfo.geofabrik.de/asia:india/
- **OpenStreetMap:**
  - Licence and attribution (ODbL): https://www.openstreetmap.org/copyright
  - Overpass usage policy: https://wiki.openstreetmap.org/wiki/Overpass_API
- **PostGIS:** `ST_HexagonGrid`: https://postgis.net/docs/ST_HexagonGrid.html
- **NCRB and data.gov.in:**
  - Crime in India: https://data.gov.in/
  - Methodology: https://www.ncrb.mha.gov.in/
- **Local Government Directory (LGD codes):** https://lgdirectory.gov.in/
- **Digital Personal Data Protection Act, 2023, and Rules (MeitY):** https://www.meity.gov.in/
- **Maitri internals:** `PROJECT_HANDBOOK.md`, `DEPLOYMENT.md`, `backend/alembic/versions/0021_police_and_incident_history.py`,
  `backend/scripts/import_police_osm.py`, `app/src/main/java/in/maitri/app/ui/MaitriMapCard.kt`, `ui/MaitriMap.kt`
