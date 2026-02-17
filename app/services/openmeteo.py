import httpx

BASE_URL = "https://api.open-meteo.com/v1/forecast"


class OpenMeteoService:
    def __init__(self):
        self.client = httpx.AsyncClient(timeout=10.0)

    async def get_weather(self, lat: float, lon: float) -> dict:
        params = {
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,precipitation",
            "hourly": "temperature_2m,precipitation_probability,precipitation",
            "temperature_unit": "fahrenheit",
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",
            "timezone": "auto",
            "forecast_hours": 12,
        }
        resp = await self.client.get(BASE_URL, params=params)
        resp.raise_for_status()
        return resp.json()

    async def close(self):
        await self.client.aclose()
