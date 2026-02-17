import pytest
from unittest.mock import AsyncMock, patch
from app.services.nws import NWSService

MOCK_ALERT_RESPONSE = {
    "features": [
        {
            "properties": {
                "id": "urn:oid:2.49.0.1.840.0.abc",
                "event": "Winter Storm Warning",
                "severity": "Severe",
                "headline": "Winter Storm Warning until Tuesday",
                "description": "Heavy snow expected.",
                "instruction": "Stay indoors.",
                "onset": "2026-02-17T18:00:00-06:00",
                "expires": "2026-02-18T06:00:00-06:00",
            }
        }
    ]
}


@pytest.fixture
def service():
    return NWSService()


@pytest.mark.asyncio
async def test_get_alerts(service):
    mock_resp = AsyncMock()
    mock_resp.json = lambda: MOCK_ALERT_RESPONSE
    mock_resp.raise_for_status = lambda: None
    with patch.object(service.client, "get", return_value=mock_resp):
        alerts = await service.get_alerts(39.8, -98.6)
    assert len(alerts) == 1
    assert alerts[0]["event"] == "Winter Storm Warning"
    assert alerts[0]["severity"] == "Severe"
