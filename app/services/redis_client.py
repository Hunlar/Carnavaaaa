"""Optional Redis connection and distributed room lock helper."""
from __future__ import annotations

from contextlib import asynccontextmanager
from redis.asyncio import Redis
from app.config import get_settings

_client: Redis | None = None


async def get_redis() -> Redis | None:
    global _client
    url = get_settings().redis_url
    if not url:
        return None
    if _client is None:
        _client = Redis.from_url(url, decode_responses=True, socket_connect_timeout=3)
    return _client


async def close_redis() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


@asynccontextmanager
async def room_lock(room_code: str, timeout: int = 15):
    """Acquire a best-effort distributed lock; DB row locks remain authoritative."""
    client = await get_redis()
    if client is None:
        yield True
        return
    lock = client.lock(f"puffin:room:{room_code}", timeout=timeout, blocking_timeout=3)
    try:
        acquired = await lock.acquire()
    except Exception:
        # Redis is an optimization; PostgreSQL row locks remain authoritative.
        yield True
        return
    try:
        yield acquired
    finally:
        if acquired:
            try:
                await lock.release()
            except Exception:
                pass
