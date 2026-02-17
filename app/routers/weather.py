from fastapi import APIRouter, HTTPException
from app.services.openmeteo import OpenMeteoService
from app.cache import FileCache
from app.config import settings

router = APIRouter(prefix="/api/weather", tags=["weather"])
openmeteo = OpenMeteoService()
cache = FileCache(settings.cache_dir)


@router.get("/{lat}/{lon}")
async def get_weather(lat: float, lon: float):
    cache_key = f"weather_{lat:.2f}_{lon:.2f}"
    cached = await cache.get_json(cache_key)
    if cached:
        return cached
    try:
        data = await openmeteo.get_weather(lat, lon)
    except Exception:
        raise HTTPException(status_code=502, detail="Weather service unavailable")
    await cache.set_json(cache_key, data, settings.weather_ttl)
    return data
