import pytest
from unittest.mock import AsyncMock, patch
from app.services.rainviewer import RainViewerService

MOCK_MAPS_RESPONSE = {
    "version": "2.0",
    "generated": 1609402525,
    "host": "https://tilecache.rainviewer.com",
    "radar": {
        "past": [
            {"time": 1609401000, "path": "/v2/radar/1609401000"},
            {"time": 1609401600, "path": "/v2/radar/1609401600"},
        ],
        "nowcast": [
            {"time": 1609402200, "path": "/v2/radar/1609402200"},
        ],
    },
}


@pytest.fixture
def service():
    return RainViewerService()


@pytest.mark.asyncio
async def test_get_frames(service):
    mock_response = AsyncMock()
    mock_response.json = lambda: MOCK_MAPS_RESPONSE
    mock_response.raise_for_status = lambda: None
    with patch.object(service.client, "get", return_value=mock_response):
        frames = await service.get_frames()
    assert frames["host"] == "https://tilecache.rainviewer.com"
    assert len(frames["past"]) == 2
    assert len(frames["nowcast"]) == 1
    assert frames["past"][0]["time"] == 1609401000


@pytest.mark.asyncio
async def test_get_tile_url(service):
    url = service.get_tile_url(
        host="https://tilecache.rainviewer.com",
        path="/v2/radar/1609401600",
        z=3, x=2, y=1,
    )
    assert url == "https://tilecache.rainviewer.com/v2/radar/1609401600/256/3/2/1/2/1_1.png"


@pytest.mark.asyncio
async def test_fetch_tile(service):
    mock_response = AsyncMock()
    mock_response.content = b"\x89PNG fake tile data"
    mock_response.raise_for_status = lambda: None
    with patch.object(service.client, "get", return_value=mock_response):
        tile = await service.fetch_tile("https://tilecache.rainviewer.com/v2/radar/123/256/3/2/1/2/1_1.png")
    assert tile == b"\x89PNG fake tile data"
