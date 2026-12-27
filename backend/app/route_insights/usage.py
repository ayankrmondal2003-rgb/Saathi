"""Caps that keep Plan my route inside openrouteservice's free Standard plan (2,000 directions a day, 40 a minute).

- Per account: ROUTE_INSIGHTS_USER_DAILY routes a UTC day, and ROUTE_INSIGHTS_MIN_GAP_SECONDS between requests.
- Whole server: ROUTE_INSIGHTS_DAILY_CAP a UTC day (database, so it survives restarts) and ROUTE_INSIGHTS_PER_MINUTE
  provider calls a minute (in memory: Maitri runs exactly one worker, see start-render.sh).
- After the provider itself answers 429, nobody calls it for BACKOFF_SECONDS.
Only counts are stored (route_insights_usage): never an origin, destination or route.
"""
import time
from collections import deque
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import text

BACKOFF_SECONDS = 60
BUSY = {"code": "ROUTE_BUSY", "message": "Route planning is busy, try again later."}
USER_DAILY = {"code": "ROUTE_LIMIT", "message": "You've reached today's route planning limit. Try again tomorrow."}
WAIT = {"code": "ROUTE_WAIT", "message": "Please wait a few seconds before planning another route."}


def busy(retry_after: int = BACKOFF_SECONDS):
    return HTTPException(429, BUSY, headers={"Retry-After": str(retry_after)})


class ProviderGate:
    """In-process per-minute window and back-off for the provider."""

    def __init__(self, per_minute: int, clock=time.monotonic):
        self.per_minute = per_minute
        self.clock = clock
        self.calls: deque[float] = deque()
        self.backoff_until = 0.0

    def _trim(self, now):
        while self.calls and now - self.calls[0] >= 60:
            self.calls.popleft()

    def check(self):
        now = self.clock()
        if now < self.backoff_until:
            raise busy(int(self.backoff_until - now) + 1)
        self._trim(now)
        if len(self.calls) >= self.per_minute:
            raise busy(int(60 - (now - self.calls[0])) + 1)

    def record(self, calls: int = 1):
        now = self.clock()
        self.calls.extend([now] * calls)

    def back_off(self):
        self.backoff_until = self.clock() + BACKOFF_SECONDS


def utc_day():
    return datetime.now(timezone.utc).date()


async def take(sessions, firebase_uid: str, settings, day=None):
    """Counts one route request for the account and for the server, or raises 429 (nothing is counted then)."""
    day = day or utc_day()
    async with sessions.begin() as db:
        user = (await db.execute(text("SELECT id, account_status FROM users WHERE firebase_uid = :uid"),
                                 {"uid": firebase_uid})).mappings().first()
        if user is None or user["account_status"] != "ACTIVE":
            raise HTTPException(403, "Account unavailable")
        counted = await db.scalar(text("""INSERT INTO route_insights_usage AS u (day, user_id, count, last_at)
            VALUES (:day, :user, 1, now())
            ON CONFLICT (day, user_id) DO UPDATE SET count = u.count + 1, last_at = now()
            WHERE u.count < :limit AND u.last_at <= now() - make_interval(secs => :gap)
            RETURNING count"""), {"day": day, "user": user["id"], "limit": settings.route_insights_user_daily,
                                  "gap": settings.route_insights_min_gap_seconds})
        if counted is None:
            used = await db.scalar(text("SELECT count FROM route_insights_usage WHERE day = :day AND user_id = :user"),
                                   {"day": day, "user": user["id"]})
            if used is not None and used >= settings.route_insights_user_daily:
                raise HTTPException(429, USER_DAILY, headers={"Retry-After": "3600"})
            raise HTTPException(429, WAIT, headers={"Retry-After": str(int(settings.route_insights_min_gap_seconds) + 1)})
        total = await db.scalar(text("""INSERT INTO route_insights_usage AS u (day, user_id, count, last_at)
            VALUES (:day, NULL, 1, now())
            ON CONFLICT (day, user_id) DO UPDATE SET count = u.count + 1, last_at = now()
            WHERE u.count < :cap RETURNING count"""), {"day": day, "cap": settings.route_insights_daily_cap})
        if total is None:
            raise busy(3600)  # rolls back this account's count too
