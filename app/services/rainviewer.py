import httpx

MAPS_URL = "https://api.rainviewer.com/public/weather-maps.json"
TILE_SIZE = 256
COLOR_SCHEME = 2
OPTIONS = "1_1"  # smoothed + snow colors


class RainViewerService:
    def __init__(self):
        self.client = httpx.AsyncClient(timeout=10.0)

    async def get_frames(self) -> dict:
        resp = await self.client.get(MAPS_URL)
        resp.raise_for_status()
        data = resp.json()
        return {
            "host": data["host"],
            "past": data["radar"].get("past", []),
            "nowcast": data["radar"].get("nowcast", []),
        }

    def get_tile_url(self, host: str, path: str, z: int, x: int, y: int) -> str:
        return f"{host}{path}/{TILE_SIZE}/{z}/{x}/{y}/{COLOR_SCHEME}/{OPTIONS}.png"

    async def fetch_tile(self, url: str) -> bytes:
        resp = await self.client.get(url)
        resp.raise_for_status()
        return resp.content

    async def close(self):
        await self.client.aclose()
