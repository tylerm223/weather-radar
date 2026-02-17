import asyncio
import os
import pytest
from app.cache import FileCache


@pytest.fixture
def cache(tmp_path):
    return FileCache(cache_dir=str(tmp_path))


@pytest.mark.asyncio
async def test_get_miss(cache):
    result = await cache.get("nonexistent")
    assert result is None


@pytest.mark.asyncio
async def test_set_and_get(cache):
    await cache.set("mykey", b"hello world", ttl=60)
    result = await cache.get("mykey")
    assert result == b"hello world"


@pytest.mark.asyncio
async def test_expired_entry(cache):
    await cache.set("old", b"data", ttl=0)
    await asyncio.sleep(0.1)
    result = await cache.get("old")
    assert result is None


@pytest.mark.asyncio
async def test_set_and_get_json(cache):
    data = {"frames": [1, 2, 3]}
    await cache.set_json("frames", data, ttl=60)
    result = await cache.get_json("frames")
    assert result == data


@pytest.mark.asyncio
async def test_cleanup_old_files(cache):
    await cache.set("keep", b"fresh", ttl=3600)
    await cache.set("stale", b"old", ttl=0)
    await asyncio.sleep(0.1)
    removed = await cache.cleanup()
    assert removed >= 1
    assert await cache.get("keep") == b"fresh"
