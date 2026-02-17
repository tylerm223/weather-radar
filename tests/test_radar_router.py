import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from httpx import AsyncClient, ASGITransport
from app.main import app

MOCK_FRAMES = {
    "host": "https://tilecache.rainviewer.com",
    "past": [{"time": 1609401600, "path": "/v2/radar/1609401600"}],
    "nowcast": [],
}


@pytest.mark.asyncio
async def test_get_frames():
    with patch("app.routers.radar.rainviewer") as mock_rv:
        mock_rv.get_frames = AsyncMock(return_value=MOCK_FRAMES)
        with patch("app.routers.radar.cache") as mock_cache:
            mock_cache.get_json = AsyncMock(return_value=None)
            mock_cache.set_json = AsyncMock()
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.get("/api/radar/frames")
    assert resp.status_code == 200
    data = resp.json()
    assert "past" in data
    assert "nowcast" in data


@pytest.mark.asyncio
async def test_get_tile():
    with patch("app.routers.radar.rainviewer") as mock_rv:
        mock_rv.get_tile_url = MagicMock(return_value="https://tilecache.rainviewer.com/tile.png")
        mock_rv.fetch_tile = AsyncMock(return_value=b"\x89PNG data")
        with patch("app.routers.radar.cache") as mock_cache:
            mock_cache.get = AsyncMock(return_value=None)
            mock_cache.set = AsyncMock()
            with patch("app.routers.radar.frames_cache", {"host": "https://tilecache.rainviewer.com", "paths": {1609401600: "/v2/radar/1609401600"}}):
                transport = ASGITransport(app=app)
                async with AsyncClient(transport=transport, base_url="http://test") as client:
                    resp = await client.get("/api/radar/tile/3/2/1/1609401600")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "image/png"
