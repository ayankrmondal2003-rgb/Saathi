import json
from typing import Annotated, Literal
from urllib.parse import urlsplit
from pydantic import Field, SecretStr, ValidationError, field_validator
from pydantic_core import PydanticCustomError
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from sqlalchemy.exc import ArgumentError
from sqlalchemy.engine import make_url


class ConfigurationError(RuntimeError):
    """Safe to display during startup."""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)
    database_url: SecretStr
    firebase_project_id: str = Field(min_length=1)
    google_application_credentials: str | None = None
    environment: Literal["development", "test", "beta", "production"] = "development"
    # Sentry project DSN for server error reports; unset means no reporting.
    sentry_dsn: SecretStr | None = None
    # SENTRY_TEST=1: send one test message to Sentry at startup, to check reports arrive. Remove it afterwards.
    sentry_test: bool = False
    # Firebase web app config for the /admin sign-in page (public values from the Firebase console).
    firebase_web_api_key: str | None = None
    firebase_auth_domain: str | None = None
    # Signs /l/<token> live-location links. Without it links break on every restart.
    live_link_secret: SecretStr | None = None
    # Public https origin used in live links (e.g. https://surakshanet-api.onrender.com); request host if empty.
    public_url: str = ""
    # Real SOS per owner per rolling hour (beta abuse control).
    sos_per_hour: int = Field(default=3, ge=1, le=100)
    allowed_origins: Annotated[list[str], NoDecode] = []
    test_account_uids: Annotated[set[str], NoDecode] = Field(default_factory=set)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    redis_url: SecretStr | None = None
    worker_id: str | None = None
    max_accuracy_meters: float = Field(100, gt=0, le=1000)
    max_location_age_seconds: int = Field(120, gt=0, le=600)
    # How old a volunteer's last reported location may be when choosing whom to invite. Phones report it when
    # Maitri opens and every ~15 min in the background (if allowed); accepting still needs a fix under
    # max_location_age_seconds, which the app sends right before accepting.
    responder_location_max_age_seconds: int = Field(1800, ge=60, le=7200)
    # Volunteers needed per SOS. 0 = no limit (every invited volunteer may accept). With N > 0, once N have accepted,
    # the other open requests close and their phones show "Help is already on the way".
    responders_needed: int = Field(0, ge=0, le=20)
    # Victim SOS fixes: kept even when coarse ("Approximate" is 1-3 km); geofence matching still needs
    # max_accuracy_meters. The first SOS fix may be a last-known fix up to max_last_known_age_seconds old.
    max_sos_accuracy_meters: float = Field(5000, gt=0, le=10000)
    max_last_known_age_seconds: int = Field(600, gt=0, le=1800)

    radius_meters: int = Field(1000, gt=0, le=1000)
    min_search_interval_seconds: float = Field(2, ge=0, le=30)
    movement_threshold_meters: float = Field(30, gt=0, le=1000)
    reevaluation_seconds: int = Field(30, ge=1, le=600)
    invitation_ttl_seconds: int = Field(300, ge=1, le=3600)
    # SOS locations are erased this long after the SOS closes (7 days).
    closed_location_hours: int = Field(168, ge=1)
    # SOS photos and voice notes are deleted this many days after upload.
    sos_media_days: int = Field(30, ge=1)
    # 32 bytes, base64: encrypts medical notes at rest. Losing it makes stored notes unreadable.
    medical_notes_key: SecretStr | None = None
    # Responder history (GET /api/responders/history) and the volunteer requests behind it: kept this many days after
    # the request, then deleted once the SOS is closed. The privacy policy promises SOS records for 30 days, so
    # keeping them longer needs a privacy-policy change first; the limit stops a longer value by accident.
    responder_history_days: int = Field(30, ge=1, le=30)
    expired_grant_days: int = Field(7, ge=1)
    audit_days: int = Field(30, ge=1)
    # Ended SOSes, for the safety-ops team (maintenance.py deletes per these; the privacy policy states both):
    # - the summary (the incident row, timeline events, counts, police-report status, who responded; no locations, no
    #   documents) for INCIDENT_SUMMARY_RETENTION_DAYS (12 months) after the SOS ends, then the SOS is deleted;
    # - the locations (snapshots, the 60 s trail, the police message preview with its map link) for
    #   INCIDENT_LOCATION_RETENTION_DAYS (30). Capped so a typo can't keep data longer than the policy says.
    incident_summary_retention_days: int = Field(365, ge=30, le=365)
    incident_location_retention_days: int = Field(30, ge=1, le=30)
    # Google Maps JavaScript API on /admin: a browser key restricted to the admin page's origin (never the Android
    # key), and an optional Map ID for vector maps and advanced markers. Unset: the page shows "Map unavailable".
    google_maps_browser_key: str | None = None
    google_maps_map_id: str | None = None
    # Automatic report to the nearest verified police station. OFF until police approval and DLT registration; even
    # when on, a report needs every condition in police.py: a real SOS from a release build, the user's own switch on,
    # a verified station with a phone, and the SOS still active after the grace period. Only a no-op sender exists.
    police_reporting_enabled: bool = False
    police_report_channel: Literal["none", "sms"] = "none"
    police_report_grace_seconds: int = Field(60, ge=30, le=600)
    # Plan my route (route insights, app/route_insights). OFF by default: every /api/route-insights endpoint is a 404.
    # Routes come from openrouteservice (HeiGIT), Standard plan: free, no billing account. Its limits on 27 Dec 2026:
    # Directions 2,000 a day and 40 a minute; our caps below stay under them. ROUTE_PROVIDER=fake gives
    # deterministic routes without a key (tests, local runs). No origin, destination or route is stored or logged.
    route_insights_enabled: bool = False
    route_provider: Literal["ors", "fake"] = "ors"
    ors_api_key: SecretStr | None = None
    ors_base_url: str = "https://api.heigit.org/openrouteservice"
    route_provider_timeout_seconds: float = Field(8, ge=1, le=30)
    route_insights_user_daily: int = Field(30, ge=1, le=500)
    route_insights_min_gap_seconds: float = Field(3, ge=0, le=60)
    route_insights_daily_cap: int = Field(1500, ge=1, le=10000)
    route_insights_per_minute: int = Field(30, ge=1, le=60)
    route_insights_safe_place_radius_m: int = Field(300, ge=50, le=1000)
    # ACTIVE incidents with no fix and no responder activity for this long are closed (orphaned sessions).
    orphaned_incident_hours: int = Field(12, ge=1, le=168)
    # Background loops touch the database only while the API had a request in the last db_idle_seconds,
    # plus one sweep per idle_sweep_seconds, so a free Neon compute can suspend when nobody uses Maitri.
    db_idle_seconds: int = Field(900, ge=60, le=86400)
    idle_sweep_seconds: int = Field(3600, ge=300, le=86400)

    # Private file storage: Cloudflare R2 (or any S3-compatible store) through short-lived presigned URLs.
    # Files never pass through, or are written to, this server. Unset = uploads stay disabled (503).
    r2_account_id: str | None = None
    r2_access_key_id: str | None = None
    r2_secret_access_key: SecretStr | None = None
    r2_bucket: str | None = None
    r2_endpoint: str | None = None  # override for other S3 stores; defaults to the R2 account endpoint
    upload_url_seconds: int = Field(300, ge=30, le=3600)
    download_url_seconds: int = Field(300, ge=30, le=3600)
    max_upload_bytes: int = Field(10 * 1024 * 1024, gt=0, le=100 * 1024 * 1024)

    @property
    def storage_configured(self) -> bool:
        return bool(self.r2_access_key_id and self.r2_secret_access_key and self.r2_bucket
                    and (self.r2_endpoint or self.r2_account_id))

    @field_validator("database_url")
    @classmethod
    def postgres_only(cls, value: SecretStr):
        try:
            url = make_url(value.get_secret_value())
        except (ArgumentError, ValueError):
            raise PydanticCustomError("postgres_url", "Invalid PostgreSQL URL") from None
        if url.drivername in {"postgres", "postgresql"}:
            url = url.set(drivername="postgresql+asyncpg")
            value = SecretStr(url.render_as_string(hide_password=False))
        if url.drivername != "postgresql+asyncpg" or not url.database:
            raise PydanticCustomError("postgres_url", "Invalid PostgreSQL URL")
        return value

    @property
    def open_access(self) -> bool:
        """Beta: any verified account may use the service. Every other environment keeps the allowlist."""
        return self.environment == "beta"

    @property
    def real_incidents(self) -> bool:
        return self.environment == "beta"

    def allowed_uids(self) -> list[str] | None:
        """For SQL: None means everyone (beta); otherwise the allowlist."""
        return None if self.open_access else sorted(self.test_account_uids)

    @field_validator("allowed_origins", "test_account_uids", mode="before")
    @classmethod
    def parse_json_array(cls, value):
        # Decode in the validator so malformed environment JSON retains its field location.
        if isinstance(value, str):
            try:
                items = json.loads(value)
            except ValueError:
                raise PydanticCustomError("json_invalid", "Invalid JSON") from None
            if not isinstance(items, list):
                raise PydanticCustomError("json_array", "Expected a JSON array")
            return items
        return value

    @field_validator("ors_base_url")
    @classmethod
    def https_provider(cls, value: str):
        url = urlsplit(value)
        if url.scheme != "https" or not url.hostname:
            raise PydanticCustomError("https_url", "Use an https URL")
        return value

    @field_validator("redis_url")
    @classmethod
    def redis_endpoint(cls, value: SecretStr | None):
        if value is None or not value.get_secret_value():
            return None
        try:
            url = urlsplit(value.get_secret_value())
            if url.scheme == "unix" and url.path:
                return value
            if url.scheme in {"redis", "rediss"} and url.hostname and url.port != 0:
                return value
        except ValueError:
            pass
        raise PydanticCustomError("redis_url", "Invalid Redis URL")


def load_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as error:
        problems = []
        for item in error.errors(include_input=False, include_context=False, include_url=False):
            field, *indices = item["loc"]
            # Only schema-defined names and numeric positions belong in deployment logs.
            location = field.upper() if field in Settings.model_fields else "SETTINGS"
            location += "".join(f"[{i}]" for i in indices if isinstance(i, int))
            problems.append(f"{location} ({item['type']})")
        raise ConfigurationError("Invalid settings: " + ", ".join(problems)) from None
