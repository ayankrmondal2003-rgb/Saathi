"""One place that turns DATABASE_URL into an engine, for the API, Alembic and maintenance.

Hosted Postgres hands out libpq-style URLs: `?sslmode=require&channel_binding=require`. asyncpg rejects both
keywords, so they are translated here. A Supabase host gets `ssl=require` when the URL names no TLS mode, so a
pasted `postgresql://…pooler.supabase.com:5432/postgres` never falls back to plaintext.

PgBouncer-style transaction pooling (Neon's `-pooler` hosts, Supabase's pooler on port 6543) breaks asyncpg's
prepared-statement cache, so it is turned off there. Supabase's session pooler (port 5432) keeps one server
connection per client and needs no change.
"""
from uuid import uuid4

from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import create_async_engine

# libpq sslmode values that mean "use TLS"; asyncpg takes them through its own `ssl` argument.
_TLS_MODES = {"require", "verify-ca", "verify-full", "prefer", "allow"}
_SUPABASE_SUFFIXES = (".supabase.com", ".supabase.co")
_SUPABASE_TRANSACTION_PORT = 6543
POOL_SIZE = 5
MAX_OVERFLOW = 5


def _is_supabase(url: URL) -> bool:
    return bool(url.host) and url.host.lower().endswith(_SUPABASE_SUFFIXES)


def normalize_url(url: URL) -> URL:
    query = dict(url.query)
    mode = query.pop("sslmode", None)
    query.pop("channel_binding", None)  # libpq-only; asyncpg negotiates SCRAM itself
    if mode in _TLS_MODES and "ssl" not in query:
        query["ssl"] = mode if mode != "allow" else "prefer"
    elif mode == "disable" and "ssl" not in query:
        query["ssl"] = "disable"
    if "ssl" not in query and _is_supabase(url):
        query["ssl"] = "require"
    return url.set(query=query)


def is_pooled(url: URL) -> bool:
    """True for transaction-mode poolers, where prepared statements cannot be cached per connection."""
    if not url.host:
        return False
    if "-pooler" in url.host:
        return True
    return _is_supabase(url) and url.port == _SUPABASE_TRANSACTION_PORT


def make_engine(database_url: str, **options):
    url = normalize_url(make_url(database_url))
    # At most POOL_SIZE + MAX_OVERFLOW = 10 connections per engine (one uvicorn worker), safely under the
    # Supabase Free session pooler's client limit. Startup migrations use their own engine and close it first.
    options.setdefault("pool_size", POOL_SIZE)
    options.setdefault("max_overflow", MAX_OVERFLOW)
    if is_pooled(url):
        connect_args = dict(options.pop("connect_args", {}))
        connect_args.update(statement_cache_size=0,
                            prepared_statement_name_func=lambda: f"__asyncpg_{uuid4()}__")
        options["connect_args"] = connect_args
    return create_async_engine(url, hide_parameters=True, **options)
