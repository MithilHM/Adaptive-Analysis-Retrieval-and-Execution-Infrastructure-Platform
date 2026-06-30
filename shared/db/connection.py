import os
from typing import AsyncGenerator, Tuple, Dict, Any
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import declarative_base

_DEFAULT_URL = "postgresql+asyncpg://aarex:aarex_password@postgres:5432/aarex"


def normalize_db_url(raw: str) -> Tuple[str, Dict[str, Any]]:
    """Make any pasted Postgres URL safe for SQLAlchemy + asyncpg.

    Handles the common Neon copy-paste (which is psycopg/libpq-flavoured):
      - forces the asyncpg driver (postgresql:// -> postgresql+asyncpg://)
      - strips libpq-only query params (sslmode, channel_binding) that asyncpg rejects
      - enables TLS for any remote host (Neon requires it)
      - disables asyncpg's prepared-statement cache on PgBouncer ('-pooler') endpoints,
        which otherwise errors under transaction pooling.
    Returns (sqlalchemy_url, connect_args).
    """
    url = (raw or "").strip()
    if url.startswith("postgresql://"):
        url = "postgresql+asyncpg://" + url[len("postgresql://"):]
    elif url.startswith("postgres://"):
        url = "postgresql+asyncpg://" + url[len("postgres://"):]

    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query))
    sslmode = query.pop("sslmode", None)
    query.pop("channel_binding", None)
    cleaned = urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))

    host = parts.hostname or ""
    connect_args: Dict[str, Any] = {}
    is_local = host in ("postgres", "localhost", "127.0.0.1", "")
    if not is_local and sslmode not in ("disable", "allow"):
        connect_args["ssl"] = True
    if "-pooler" in host or "neon.tech" in host:
        connect_args["statement_cache_size"] = 0
    return cleaned, connect_args


DATABASE_URL, _CONNECT_ARGS = normalize_db_url(os.getenv("DATABASE_URL", _DEFAULT_URL))

engine = create_async_engine(DATABASE_URL, echo=False, future=True, connect_args=_CONNECT_ARGS)
AsyncSessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

Base = declarative_base()

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
