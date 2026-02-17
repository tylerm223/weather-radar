from fastapi import APIRouter, HTTPException
from app.services.nws import NWSService
from app.cache import FileCache
from app.config import settings

router = APIRouter(prefix="/api/alerts", tags=["alerts"])
nws = NWSService()
cache = FileCache(settings.cache_dir)


@router.get("/{lat}/{lon}")
async def get_alerts(lat: float, lon: float):
    cache_key = f"alerts_{lat:.2f}_{lon:.2f}"
    cached = await cache.get_json(cache_key)
    if cached is not None:
        return cached
    try:
        alerts = await nws.get_alerts(lat, lon)
    except Exception:
        raise HTTPException(status_code=502, detail="Alert service unavailable")
    await cache.set_json(cache_key, alerts, settings.alerts_ttl)
    return alerts
