import time as time_module
from fastapi import APIRouter, HTTPException, Response
from app.services.rainviewer import RainViewerService
from app.cache import FileCache
from app.config import settings

router = APIRouter(prefix="/api/radar", tags=["radar"])
rainviewer = RainViewerService()
cache = FileCache(settings.cache_dir)

# In-memory lookup for frame paths (refreshed with frames)
frames_cache: dict = {"host": "", "paths": {}}


@router.get("/frames")
async def get_frames():
    global frames_cache
    cached = await cache.get_json("radar_frames")
    if cached:
        return cached

    data = await rainviewer.get_frames()

    # Build path lookup
    frames_cache["host"] = data["host"]
    frames_cache["paths"] = {}
    for frame in data["past"] + data["nowcast"]:
        frames_cache["paths"][frame["time"]] = frame["path"]

    response = {
        "past": data["past"],
        "nowcast": data["nowcast"],
        "generated": int(time_module.time()),
    }
    await cache.set_json("radar_frames", response, settings.radar_frames_ttl)
    return response


@router.get("/tile/{z}/{x}/{y}/{timestamp}")
async def get_tile(z: int, x: int, y: int, timestamp: int):
    cache_key = f"tile_{z}_{x}_{y}_{timestamp}"

    cached = await cache.get(cache_key)
    if cached:
        return Response(content=cached, media_type="image/png",
                        headers={"Cache-Control": "public, max-age=600"})

    host = frames_cache.get("host")
    path = frames_cache.get("paths", {}).get(timestamp)

    if not host or not path:
        # Try refreshing frames
        await get_frames()
        host = frames_cache.get("host")
        path = frames_cache.get("paths", {}).get(timestamp)
        if not host or not path:
            raise HTTPException(status_code=404, detail="Frame not found")

    url = rainviewer.get_tile_url(host, path, z, x, y)
    try:
        tile = await rainviewer.fetch_tile(url)
    except Exception:
        raise HTTPException(status_code=502, detail="Failed to fetch radar tile")

    await cache.set(cache_key, tile, settings.radar_tile_ttl)
    return Response(content=tile, media_type="image/png",
                    headers={"Cache-Control": "public, max-age=600"})
