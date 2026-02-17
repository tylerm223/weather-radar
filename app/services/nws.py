import httpx

BASE_URL = "https://api.weather.gov"
HEADERS = {
    "User-Agent": "(weather-radar, local-app)",
    "Accept": "application/geo+json",
}


class NWSService:
    def __init__(self):
        self.client = httpx.AsyncClient(timeout=10.0, headers=HEADERS)

    async def get_alerts(self, lat: float, lon: float) -> list[dict]:
        resp = await self.client.get(
            f"{BASE_URL}/alerts/active",
            params={"point": f"{lat},{lon}"},
        )
        resp.raise_for_status()
        data = resp.json()
        alerts = []
        for feature in data.get("features", []):
            props = feature.get("properties", {})
            alerts.append({
                "id": props.get("id"),
                "event": props.get("event"),
                "severity": props.get("severity"),
                "headline": props.get("headline"),
                "description": props.get("description"),
                "instruction": props.get("instruction"),
                "onset": props.get("onset"),
                "expires": props.get("expires"),
            })
        return alerts

    async def close(self):
        await self.client.aclose()
