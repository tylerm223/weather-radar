import pytest
from unittest.mock import AsyncMock, patch
from app.services.openmeteo import OpenMeteoService

MOCK_RESPONSE = {
    "current": {
        "time": "2026-02-17T12:00",
        "temperature_2m": 42.5,
        "relative_humidity_2m": 65,
        "wind_speed_10m": 8.2,
        "precipitation": 0.0,
    },
    "hourly": {
        "time": ["2026-02-17T12:00", "2026-02-17T13:00"],
        "temperature_2m": [42.5, 44.1],
        "precipitation_probability": [10, 25],
        "precipitation": [0.0, 0.1],
    },
}


@pytest.fixture
def service():
    return OpenMeteoService()


@pytest.mark.asyncio
async def test_get_weather(service):
    mock_resp = AsyncMock()
    mock_resp.json = lambda: MOCK_RESPONSE
    mock_resp.raise_for_status = lambda: None
    with patch.object(service.client, "get", return_value=mock_resp):
        data = await service.get_weather(39.8, -98.6)
    assert data["current"]["temperature_2m"] == 42.5
    assert len(data["hourly"]["time"]) == 2
