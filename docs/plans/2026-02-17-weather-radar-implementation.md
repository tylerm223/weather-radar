# Local Weather Radar — Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a locally-hosted weather radar app that streams historical and projected precipitation radar over an interactive dark-themed map.

**Architecture:** FastAPI backend proxies and caches data from RainViewer (radar tiles), Open-Meteo (forecasts), and NWS (alerts). Leaflet frontend renders an interactive map with animated radar overlay, weather info panel, and alert banner. Docker Compose for single-command startup.

**Tech Stack:** Python 3.12, FastAPI, httpx, Leaflet.js, CartoDB Dark Matter tiles, Docker Compose

---

## API Reference (for implementer)

### RainViewer

- **Frames:** `GET https://api.rainviewer.com/public/weather-maps.json`
  - Response: `{ host, radar: { past: [{time, path}], nowcast: [{time, path}] } }`
  - `past` = ~13 frames over last 2 hours (10min intervals)
  - `nowcast` = forecast frames when available (may be empty)
- **Tile:** `{host}{path}/{size}/{z}/{x}/{y}/{color}/{options}.png`
  - `size`: 256 or 512
  - `color`: 2 (Universal Blue)
  - `options`: `{smooth}_{snow}` e.g. `1_1` (smoothed + snow colors)
  - Max zoom: 7
  - Example: `https://tilecache.rainviewer.com/v2/radar/1609401600/256/{z}/{x}/{y}/2/1_1.png`

### Open-Meteo

- **Endpoint:** `GET https://api.open-meteo.com/v1/forecast`
- **Params:** `latitude`, `longitude`, `current=temperature_2m,relative_humidity_2m,wind_speed_10m,precipitation`, `hourly=temperature_2m,precipitation_probability,precipitation`, `timezone=auto`, `forecast_hours=12`
- **Response:** `{ current: { temperature_2m, ... }, hourly: { time: [...], temperature_2m: [...], ... } }`

### NWS

- **Alerts:** `GET https://api.weather.gov/alerts/active?point={lat},{lon}`
- **Headers:** `User-Agent: (weather-radar, local-app)`, `Accept: application/geo+json`
- **Response:** GeoJSON FeatureCollection with alert features

---

## Task 1: Project Scaffolding

**Files:**
- Create: `app/__init__.py`
- Create: `app/config.py`
- Create: `app/main.py`
- Create: `requirements.txt`
- Create: `.gitignore`

**Step 1: Create requirements.txt**

```
fastapi==0.115.0
uvicorn[standard]==0.30.0
httpx==0.27.0
aiofiles==24.1.0
pytest==8.3.0
pytest-asyncio==0.24.0
httpx  # also used as test client via httpx.ASGITransport
```

**Step 2: Create .gitignore**

```
__pycache__/
*.pyc
.pytest_cache/
cache/
.env
*.egg-info/
```

**Step 3: Create app/config.py**

```python
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    default_lat: float = 39.8
    default_lon: float = -98.6
    default_zoom: int = 5
    cache_dir: str = "cache"
    host: str = "0.0.0.0"
    port: int = 8080

    # TTLs in seconds
    radar_frames_ttl: int = 120
    radar_tile_ttl: int = 600
    weather_ttl: int = 900
    alerts_ttl: int = 300


settings = Settings()
```

**Step 4: Create app/__init__.py**

Empty file.

**Step 5: Create app/main.py**

```python
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

app = FastAPI(title="Weather Radar")


@app.get("/")
async def index():
    return FileResponse("static/index.html")


# Static files mounted after API routers are added
app.mount("/static", StaticFiles(directory="static"), name="static")


if __name__ == "__main__":
    import uvicorn
    from app.config import settings

    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=True)
```

**Step 6: Create placeholder static/index.html**

```html
<!DOCTYPE html>
<html><body><h1>Weather Radar</h1></body></html>
```

**Step 7: Verify the app starts**

Run: `cd C:\Users\tmthi\projects\weather-radar && pip install -r requirements.txt && python -m app.main`
Expected: Server starts on port 8080, `GET /` returns the placeholder HTML.
Kill the server after verifying.

**Step 8: Commit**

```bash
git add -A
git commit -m "feat: project scaffolding with FastAPI skeleton"
```

---

## Task 2: File-Based Cache Layer

**Files:**
- Create: `app/cache.py`
- Create: `tests/__init__.py`
- Create: `tests/test_cache.py`

**Step 1: Write failing tests**

```python
# tests/test_cache.py
import asyncio
import os
import pytest
from app.cache import FileCache


@pytest.fixture
def cache(tmp_path):
    return FileCache(cache_dir=str(tmp_path))


@pytest.mark.asyncio
async def test_get_miss(cache):
    result = await cache.get("nonexistent")
    assert result is None


@pytest.mark.asyncio
async def test_set_and_get(cache):
    await cache.set("mykey", b"hello world", ttl=60)
    result = await cache.get("mykey")
    assert result == b"hello world"


@pytest.mark.asyncio
async def test_expired_entry(cache):
    await cache.set("old", b"data", ttl=0)
    await asyncio.sleep(0.1)
    result = await cache.get("old")
    assert result is None


@pytest.mark.asyncio
async def test_set_and_get_json(cache):
    data = {"frames": [1, 2, 3]}
    await cache.set_json("frames", data, ttl=60)
    result = await cache.get_json("frames")
    assert result == data


@pytest.mark.asyncio
async def test_cleanup_old_files(cache):
    await cache.set("keep", b"fresh", ttl=3600)
    await cache.set("stale", b"old", ttl=0)
    await asyncio.sleep(0.1)
    removed = await cache.cleanup()
    assert removed >= 1
    assert await cache.get("keep") == b"fresh"
```

**Step 2: Run tests to verify they fail**

Run: `cd C:\Users\tmthi\projects\weather-radar && python -m pytest tests/test_cache.py -v`
Expected: ImportError — `app.cache` does not exist.

**Step 3: Implement cache.py**

```python
# app/cache.py
import hashlib
import json
import os
import time
from pathlib import Path


class FileCache:
    def __init__(self, cache_dir: str = "cache"):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _key_path(self, key: str) -> Path:
        hashed = hashlib.sha256(key.encode()).hexdigest()[:16]
        safe_key = "".join(c if c.isalnum() or c in "-_" else "_" for c in key)[:80]
        return self.cache_dir / f"{safe_key}_{hashed}"

    async def get(self, key: str) -> bytes | None:
        meta_path = self._key_path(key).with_suffix(".meta")
        data_path = self._key_path(key).with_suffix(".data")
        if not meta_path.exists() or not data_path.exists():
            return None
        with open(meta_path) as f:
            meta = json.load(f)
        if time.time() > meta["expires"]:
            meta_path.unlink(missing_ok=True)
            data_path.unlink(missing_ok=True)
            return None
        with open(data_path, "rb") as f:
            return f.read()

    async def set(self, key: str, data: bytes, ttl: int) -> None:
        meta_path = self._key_path(key).with_suffix(".meta")
        data_path = self._key_path(key).with_suffix(".data")
        meta = {"key": key, "expires": time.time() + ttl, "created": time.time()}
        with open(meta_path, "w") as f:
            json.dump(meta, f)
        with open(data_path, "wb") as f:
            f.write(data)

    async def get_json(self, key: str) -> dict | None:
        data = await self.get(key)
        if data is None:
            return None
        return json.loads(data)

    async def set_json(self, key: str, data: dict, ttl: int) -> None:
        await self.set(key, json.dumps(data).encode(), ttl)

    async def cleanup(self) -> int:
        removed = 0
        for meta_path in self.cache_dir.glob("*.meta"):
            try:
                with open(meta_path) as f:
                    meta = json.load(f)
                if time.time() > meta["expires"]:
                    meta_path.unlink(missing_ok=True)
                    meta_path.with_suffix(".data").unlink(missing_ok=True)
                    removed += 1
            except (json.JSONDecodeError, KeyError):
                meta_path.unlink(missing_ok=True)
                removed += 1
        return removed
```

**Step 4: Run tests to verify they pass**

Run: `cd C:\Users\tmthi\projects\weather-radar && python -m pytest tests/test_cache.py -v`
Expected: All 5 tests PASS.

**Step 5: Commit**

```bash
git add app/cache.py tests/
git commit -m "feat: file-based cache layer with TTL and cleanup"
```

---

## Task 3: RainViewer Service

**Files:**
- Create: `app/services/__init__.py`
- Create: `app/services/rainviewer.py`
- Create: `tests/test_rainviewer.py`

**Step 1: Write failing tests**

```python
# tests/test_rainviewer.py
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
```

**Step 2: Run tests to verify they fail**

Run: `cd C:\Users\tmthi\projects\weather-radar && python -m pytest tests/test_rainviewer.py -v`
Expected: ImportError.

**Step 3: Implement rainviewer.py**

```python
# app/services/rainviewer.py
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
```

**Step 4: Run tests to verify they pass**

Run: `cd C:\Users\tmthi\projects\weather-radar && python -m pytest tests/test_rainviewer.py -v`
Expected: All 3 tests PASS.

**Step 5: Commit**

```bash
git add app/services/ tests/test_rainviewer.py
git commit -m "feat: RainViewer service for radar frames and tiles"
```

---

## Task 4: Radar API Router

**Files:**
- Create: `app/routers/__init__.py`
- Create: `app/routers/radar.py`
- Create: `tests/test_radar_router.py`

**Step 1: Write failing tests**

```python
# tests/test_radar_router.py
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
```

**Step 2: Run tests to verify they fail**

Run: `cd C:\Users\tmthi\projects\weather-radar && python -m pytest tests/test_radar_router.py -v`
Expected: ImportError.

**Step 3: Implement radar.py router**

```python
# app/routers/radar.py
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
        "generated": int(__import__("time").time()),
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
```

**Step 4: Register router in main.py**

Update `app/main.py` — add these lines before the static files mount:

```python
from app.routers import radar

app.include_router(radar.router)
```

**Step 5: Run tests to verify they pass**

Run: `cd C:\Users\tmthi\projects\weather-radar && python -m pytest tests/test_radar_router.py -v`
Expected: Both tests PASS.

**Step 6: Commit**

```bash
git add app/routers/ app/main.py tests/test_radar_router.py
git commit -m "feat: radar API router with frame listing and tile proxy"
```

---

## Task 5: Open-Meteo Weather Service + Router

**Files:**
- Create: `app/services/openmeteo.py`
- Create: `app/routers/weather.py`
- Create: `tests/test_weather.py`

**Step 1: Write failing tests**

```python
# tests/test_weather.py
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
```

**Step 2: Run tests — expect failure**

Run: `cd C:\Users\tmthi\projects\weather-radar && python -m pytest tests/test_weather.py -v`

**Step 3: Implement openmeteo.py**

```python
# app/services/openmeteo.py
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
```

**Step 4: Implement weather router**

```python
# app/routers/weather.py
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
```

**Step 5: Register in main.py**

Add to `app/main.py`:

```python
from app.routers import weather

app.include_router(weather.router)
```

**Step 6: Run tests**

Run: `cd C:\Users\tmthi\projects\weather-radar && python -m pytest tests/test_weather.py -v`
Expected: PASS.

**Step 7: Commit**

```bash
git add app/services/openmeteo.py app/routers/weather.py app/main.py tests/test_weather.py
git commit -m "feat: Open-Meteo weather service and API router"
```

---

## Task 6: NWS Alerts Service + Router

**Files:**
- Create: `app/services/nws.py`
- Create: `app/routers/alerts.py`
- Create: `tests/test_alerts.py`

**Step 1: Write failing tests**

```python
# tests/test_alerts.py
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
```

**Step 2: Run tests — expect failure**

Run: `cd C:\Users\tmthi\projects\weather-radar && python -m pytest tests/test_alerts.py -v`

**Step 3: Implement nws.py**

```python
# app/services/nws.py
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
```

**Step 4: Implement alerts router**

```python
# app/routers/alerts.py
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
```

**Step 5: Register in main.py**

Add to `app/main.py`:

```python
from app.routers import alerts

app.include_router(alerts.router)
```

**Step 6: Run all tests**

Run: `cd C:\Users\tmthi\projects\weather-radar && python -m pytest tests/ -v`
Expected: All tests PASS.

**Step 7: Commit**

```bash
git add app/services/nws.py app/routers/alerts.py app/main.py tests/test_alerts.py
git commit -m "feat: NWS alerts service and API router"
```

---

## Task 7: Frontend — HTML Shell + CSS + Dark Theme

**Files:**
- Create: `static/index.html`
- Create: `static/css/style.css`

**Step 1: Build the HTML structure**

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Weather Radar</title>
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
    <link rel="stylesheet" href="/static/css/style.css" />
</head>
<body>
    <!-- Alert Banner -->
    <div id="alert-banner" class="alert-banner hidden"></div>

    <!-- Map Container -->
    <div id="map"></div>

    <!-- Radar Legend -->
    <div id="radar-legend" class="radar-legend">
        <div class="legend-title">Precipitation</div>
        <div class="legend-scale"></div>
    </div>

    <!-- Weather Info Panel -->
    <div id="weather-panel" class="weather-panel hidden">
        <button id="weather-close" class="panel-close">&times;</button>
        <h3>Weather Info</h3>
        <div id="weather-current"></div>
        <div id="weather-forecast"></div>
    </div>

    <!-- Animation Controls -->
    <div id="controls" class="controls">
        <div class="controls-row">
            <button id="btn-prev" title="Previous frame">&#9664;&#9664;</button>
            <button id="btn-play" title="Play/Pause">&#9654;</button>
            <button id="btn-next" title="Next frame">&#9654;&#9654;</button>
            <select id="speed-select" title="Playback speed">
                <option value="1000">0.5x</option>
                <option value="500" selected>1x</option>
                <option value="250">2x</option>
            </select>
            <span id="frame-time" class="frame-time">--:--</span>
        </div>
        <div class="timeline-row">
            <input type="range" id="timeline" class="timeline" min="0" max="0" value="0" />
        </div>
        <div id="connection-status" class="connection-status">
            <span class="status-dot"></span>
            <span class="status-text">Connecting...</span>
        </div>
    </div>

    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
    <script src="/static/js/map.js"></script>
    <script src="/static/js/radar.js"></script>
    <script src="/static/js/weather.js"></script>
    <script src="/static/js/alerts.js"></script>
    <script src="/static/js/app.js"></script>
</body>
</html>
```

**Step 2: Build the CSS**

`static/css/style.css` — Dark theme, full-viewport map, control bar at bottom, legend on right, weather panel on left. Key design decisions:

- Map fills viewport
- Controls bar: fixed bottom, dark semi-transparent background, blur backdrop
- Timeline slider: custom styled, blue for past, orange for forecast (via JS)
- Radar legend: fixed right side, vertical color bar
- Weather panel: fixed left side, slides in on map click
- Alert banner: fixed top, color-coded severity

Full CSS should be ~200 lines covering: body/map reset, controls bar, timeline slider, legend, weather panel, alert banner, connection status indicator, responsive basics.

**Step 3: Verify in browser**

Run: `cd C:\Users\tmthi\projects\weather-radar && python -m app.main`
Open `http://localhost:8080` — should see a dark page with the control bar at the bottom (map won't render yet, but layout should be visible).

**Step 4: Commit**

```bash
git add static/
git commit -m "feat: HTML shell and dark theme CSS"
```

---

## Task 8: Frontend — Leaflet Map Setup

**Files:**
- Create: `static/js/map.js`

**Step 1: Implement map.js**

```javascript
// static/js/map.js
const WeatherMap = {
    map: null,
    defaultLat: 39.8,
    defaultLon: -98.6,
    defaultZoom: 5,

    init() {
        this.map = L.map("map", {
            center: [this.defaultLat, this.defaultLon],
            zoom: this.defaultZoom,
            zoomControl: true,
        });

        // CartoDB Dark Matter base layer
        L.tileLayer(
            "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png",
            {
                attribution: '&copy; <a href="https://carto.com/">CARTO</a>',
                subdomains: "abcd",
                maxZoom: 19,
            }
        ).addTo(this.map);

        // Try geolocation
        if (navigator.geolocation) {
            navigator.geolocation.getCurrentPosition(
                (pos) => {
                    this.map.setView(
                        [pos.coords.latitude, pos.coords.longitude],
                        8
                    );
                },
                () => {} // Silently fall back to default
            );
        }

        return this.map;
    },
};
```

**Step 2: Create placeholder JS files so HTML doesn't error**

Create empty files: `static/js/radar.js`, `static/js/weather.js`, `static/js/alerts.js`, `static/js/app.js` (just empty or with a single `// placeholder` comment).

**Step 3: Verify in browser**

Open `http://localhost:8080` — should see a dark-themed interactive map centered on CONUS. Pan, zoom, geolocation prompt should all work.

**Step 4: Commit**

```bash
git add static/js/
git commit -m "feat: Leaflet map with CartoDB Dark Matter and geolocation"
```

---

## Task 9: Frontend — Radar Overlay + Animation

**Files:**
- Create: `static/js/radar.js`

This is the largest frontend task. The radar module:
1. Fetches available frames from `/api/radar/frames`
2. Creates a Leaflet TileLayer for each frame timestamp
3. Shows one frame at a time, cycles through them for animation
4. Drives the timeline scrubber and timestamp display

**Step 1: Implement radar.js**

```javascript
// static/js/radar.js
const Radar = {
    frames: [],        // Array of {time, path, type: "past"|"nowcast", layer}
    currentIndex: 0,
    playing: false,
    interval: null,
    speed: 500,        // ms between frames

    async init(map) {
        this.map = map;
        this.timeline = document.getElementById("timeline");
        this.frameTime = document.getElementById("frame-time");
        this.btnPlay = document.getElementById("btn-play");
        this.btnPrev = document.getElementById("btn-prev");
        this.btnNext = document.getElementById("btn-next");
        this.speedSelect = document.getElementById("speed-select");
        this.statusDot = document.querySelector(".status-dot");
        this.statusText = document.querySelector(".status-text");

        this.btnPlay.addEventListener("click", () => this.togglePlay());
        this.btnPrev.addEventListener("click", () => this.prevFrame());
        this.btnNext.addEventListener("click", () => this.nextFrame());
        this.speedSelect.addEventListener("change", (e) => {
            this.speed = parseInt(e.target.value);
            if (this.playing) { this.stop(); this.play(); }
        });
        this.timeline.addEventListener("input", (e) => {
            this.showFrame(parseInt(e.target.value));
        });

        await this.loadFrames();
        this.startAutoRefresh();
    },

    async loadFrames() {
        try {
            const resp = await fetch("/api/radar/frames");
            if (!resp.ok) throw new Error("Failed to load frames");
            const data = await resp.json();

            // Remove old layers
            this.frames.forEach((f) => {
                if (f.layer) this.map.removeLayer(f.layer);
            });

            this.frames = [];
            const allFrames = [
                ...data.past.map((f) => ({ ...f, type: "past" })),
                ...data.nowcast.map((f) => ({ ...f, type: "nowcast" })),
            ];

            allFrames.forEach((f) => {
                const layer = L.tileLayer(
                    `/api/radar/tile/{z}/{x}/{y}/${f.time}`,
                    { opacity: 0, maxZoom: 7, tileSize: 256 }
                );
                layer.addTo(this.map);
                this.frames.push({ ...f, layer });
            });

            this.timeline.max = this.frames.length - 1;
            if (this.frames.length > 0) {
                this.showFrame(this.frames.length - 1); // Show latest
            }

            this.setStatus("connected");
        } catch (e) {
            console.error("Radar load error:", e);
            this.setStatus("error");
        }
    },

    showFrame(index) {
        if (index < 0 || index >= this.frames.length) return;
        // Hide current
        if (this.frames[this.currentIndex]?.layer) {
            this.frames[this.currentIndex].layer.setOpacity(0);
        }
        // Show new
        this.currentIndex = index;
        this.frames[index].layer.setOpacity(0.6);
        this.timeline.value = index;

        // Update timestamp display
        const date = new Date(this.frames[index].time * 1000);
        const timeStr = date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
        const label = this.frames[index].type === "nowcast" ? " (forecast)" : "";
        this.frameTime.textContent = timeStr + label;

        // Color the timeline thumb area
        this.updateTimelineColors();
    },

    updateTimelineColors() {
        const pastCount = this.frames.filter((f) => f.type === "past").length;
        const total = this.frames.length;
        const pastPct = (pastCount / total) * 100;
        this.timeline.style.background = `linear-gradient(to right, #4a9eff 0%, #4a9eff ${pastPct}%, #ff8c00 ${pastPct}%, #ff8c00 100%)`;
    },

    play() {
        this.playing = true;
        this.btnPlay.textContent = "\u23F8"; // pause icon
        this.interval = setInterval(() => {
            let next = this.currentIndex + 1;
            if (next >= this.frames.length) next = 0;
            this.showFrame(next);
        }, this.speed);
    },

    stop() {
        this.playing = false;
        this.btnPlay.textContent = "\u25B6"; // play icon
        if (this.interval) {
            clearInterval(this.interval);
            this.interval = null;
        }
    },

    togglePlay() {
        this.playing ? this.stop() : this.play();
    },

    nextFrame() {
        this.stop();
        const next = Math.min(this.currentIndex + 1, this.frames.length - 1);
        this.showFrame(next);
    },

    prevFrame() {
        this.stop();
        const prev = Math.max(this.currentIndex - 1, 0);
        this.showFrame(prev);
    },

    setStatus(status) {
        this.statusDot.className = "status-dot " + status;
        this.statusText.textContent =
            status === "connected" ? "Live" :
            status === "error" ? "Radar unavailable" : "Connecting...";
    },

    startAutoRefresh() {
        setInterval(() => this.loadFrames(), 120000); // Every 2 minutes
    },
};
```

**Step 2: Verify in browser**

Restart server, open `http://localhost:8080`.
Expected: Dark map with colored radar overlay. Animation controls work: play loops through frames, timeline scrubber jumps to frames, timestamp updates. Blue/orange timeline shows past vs forecast.

**Step 3: Commit**

```bash
git add static/js/radar.js
git commit -m "feat: radar overlay with animation, timeline, and auto-refresh"
```

---

## Task 10: Frontend — Radar Legend

**Files:**
- Modify: `static/css/style.css` (add legend styles if not already complete)
- Modify: `static/index.html` (legend markup should already exist from Task 7)

**Step 1: Add legend rendering to app.js or inline in index.html**

The legend is static — it maps dBZ values to the RainViewer Universal Blue color scheme. Add this to `static/js/app.js`:

```javascript
// static/js/app.js
function initLegend() {
    const scale = document.querySelector(".legend-scale");
    // RainViewer Universal Blue dBZ color mapping (approximate)
    const levels = [
        { color: "#9bf7f7", label: "Light" },
        { color: "#00e500", label: "" },
        { color: "#00a600", label: "Moderate" },
        { color: "#ffff00", label: "" },
        { color: "#ff8c00", label: "Heavy" },
        { color: "#ff0000", label: "" },
        { color: "#c80000", label: "Extreme" },
        { color: "#ff00ff", label: "" },
        { color: "#9932cc", label: "Hail" },
    ];
    levels.forEach((l) => {
        const row = document.createElement("div");
        row.className = "legend-row";
        row.innerHTML = `<span class="legend-color" style="background:${l.color}"></span><span class="legend-label">${l.label}</span>`;
        scale.appendChild(row);
    });
}

// App initialization
async function init() {
    const map = WeatherMap.init();
    initLegend();
    await Radar.init(map);
    Weather.init(map);
    Alerts.init(map);
}

document.addEventListener("DOMContentLoaded", init);
```

**Step 2: Verify legend renders**

Open in browser — right side should show a vertical color bar with precipitation intensity labels.

**Step 3: Commit**

```bash
git add static/js/app.js static/css/style.css
git commit -m "feat: radar precipitation legend"
```

---

## Task 11: Frontend — Weather Info Panel

**Files:**
- Create: `static/js/weather.js`

**Step 1: Implement weather.js**

```javascript
// static/js/weather.js
const Weather = {
    panel: null,
    marker: null,

    init(map) {
        this.map = map;
        this.panel = document.getElementById("weather-panel");
        this.currentDiv = document.getElementById("weather-current");
        this.forecastDiv = document.getElementById("weather-forecast");
        document.getElementById("weather-close").addEventListener("click", () => this.close());

        map.on("click", (e) => this.onMapClick(e.latlng));
    },

    async onMapClick(latlng) {
        const { lat, lng } = latlng;

        // Place/move marker
        if (this.marker) this.map.removeLayer(this.marker);
        this.marker = L.circleMarker([lat, lng], {
            radius: 6, color: "#fff", fillColor: "#4a9eff",
            fillOpacity: 1, weight: 2,
        }).addTo(this.map);

        this.panel.classList.remove("hidden");
        this.currentDiv.innerHTML = "<p>Loading...</p>";
        this.forecastDiv.innerHTML = "";

        try {
            const resp = await fetch(`/api/weather/${lat.toFixed(4)}/${lng.toFixed(4)}`);
            if (!resp.ok) throw new Error("Weather unavailable");
            const data = await resp.json();
            this.renderCurrent(data.current);
            this.renderForecast(data.hourly);
        } catch (e) {
            this.currentDiv.innerHTML = "<p>Weather data unavailable</p>";
        }
    },

    renderCurrent(current) {
        this.currentDiv.innerHTML = `
            <div class="weather-grid">
                <div class="weather-stat">
                    <span class="stat-value">${Math.round(current.temperature_2m)}&deg;F</span>
                    <span class="stat-label">Temperature</span>
                </div>
                <div class="weather-stat">
                    <span class="stat-value">${current.relative_humidity_2m}%</span>
                    <span class="stat-label">Humidity</span>
                </div>
                <div class="weather-stat">
                    <span class="stat-value">${Math.round(current.wind_speed_10m)} mph</span>
                    <span class="stat-label">Wind</span>
                </div>
            </div>
        `;
    },

    renderForecast(hourly) {
        const bars = hourly.precipitation_probability.slice(0, 12).map((prob, i) => {
            const time = new Date(hourly.time[i]);
            const hour = time.toLocaleTimeString([], { hour: "numeric" });
            const height = Math.max(prob, 2); // min bar height for visibility
            return `<div class="forecast-bar">
                <div class="bar" style="height:${height}%" title="${prob}%"></div>
                <span class="bar-label">${hour}</span>
            </div>`;
        }).join("");

        this.forecastDiv.innerHTML = `
            <h4>Precipitation Probability</h4>
            <div class="forecast-chart">${bars}</div>
        `;
    },

    close() {
        this.panel.classList.add("hidden");
        if (this.marker) {
            this.map.removeLayer(this.marker);
            this.marker = null;
        }
    },
};
```

**Step 2: Verify**

Click anywhere on the map. Weather panel should slide in from left showing temp, humidity, wind, and a 12-hour precipitation bar chart.

**Step 3: Commit**

```bash
git add static/js/weather.js
git commit -m "feat: weather info panel with click-to-inspect"
```

---

## Task 12: Frontend — Alert Banner

**Files:**
- Create: `static/js/alerts.js`

**Step 1: Implement alerts.js**

```javascript
// static/js/alerts.js
const Alerts = {
    banner: null,

    init(map) {
        this.map = map;
        this.banner = document.getElementById("alert-banner");

        // Fetch alerts for map center
        this.checkAlerts();
        map.on("moveend", () => this.checkAlerts());
    },

    async checkAlerts() {
        const center = this.map.getCenter();
        try {
            const resp = await fetch(
                `/api/alerts/${center.lat.toFixed(4)}/${center.lng.toFixed(4)}`
            );
            if (!resp.ok) throw new Error("Alerts unavailable");
            const alerts = await resp.json();
            this.render(alerts);
        } catch (e) {
            // Silently fail — alerts are supplementary
            this.banner.classList.add("hidden");
        }
    },

    render(alerts) {
        if (!alerts || alerts.length === 0) {
            this.banner.classList.add("hidden");
            return;
        }

        const severityClass = {
            Extreme: "severity-extreme",
            Severe: "severity-severe",
            Moderate: "severity-moderate",
            Minor: "severity-minor",
        };

        const html = alerts.map((a) => {
            const cls = severityClass[a.severity] || "severity-minor";
            return `<div class="alert-item ${cls}" onclick="this.querySelector('.alert-details').classList.toggle('hidden')">
                <strong>${a.event}</strong> — ${a.headline || ""}
                <div class="alert-details hidden">
                    <p>${a.description || ""}</p>
                    ${a.instruction ? `<p><strong>Action:</strong> ${a.instruction}</p>` : ""}
                </div>
            </div>`;
        }).join("");

        this.banner.innerHTML = html;
        this.banner.classList.remove("hidden");
    },
};
```

**Step 2: Verify**

If there are active NWS alerts for the map center, a color-coded banner appears at top. Click to expand details. (May not see alerts unless there's active weather.)

**Step 3: Commit**

```bash
git add static/js/alerts.js
git commit -m "feat: NWS alert banner with severity coloring"
```

---

## Task 13: Docker Setup

**Files:**
- Create: `Dockerfile`
- Create: `docker-compose.yml`

**Step 1: Create Dockerfile**

```dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ app/
COPY static/ static/

RUN mkdir -p cache

EXPOSE 8080

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
```

**Step 2: Create docker-compose.yml**

```yaml
services:
  app:
    build: .
    ports:
      - "8080:8080"
    volumes:
      - ./cache:/app/cache
    environment:
      - DEFAULT_LAT=39.8
      - DEFAULT_LON=-98.6
      - DEFAULT_ZOOM=5
    restart: unless-stopped
```

**Step 3: Build and run**

Run: `cd C:\Users\tmthi\projects\weather-radar && docker compose up --build`
Expected: Container builds, app starts on port 8080, full radar + weather + alerts all work.

**Step 4: Commit**

```bash
git add Dockerfile docker-compose.yml
git commit -m "feat: Docker setup for single-command deployment"
```

---

## Task 14: Final Integration Test + Polish

**Step 1: Run full test suite**

Run: `cd C:\Users\tmthi\projects\weather-radar && python -m pytest tests/ -v`
Expected: All tests pass.

**Step 2: Manual end-to-end verification**

Run via Docker and verify:
- [ ] Map loads with dark theme
- [ ] Radar tiles appear on the map
- [ ] Play button animates through frames
- [ ] Timeline scrubber jumps to frames, shows past (blue) vs forecast (orange)
- [ ] Frame timestamp updates during playback
- [ ] Speed control changes animation speed
- [ ] Click map shows weather panel with temp, humidity, wind
- [ ] Precipitation bar chart shows in weather panel
- [ ] Alert banner appears if active alerts exist
- [ ] Radar legend visible on right side
- [ ] Connection status shows "Live"
- [ ] Geolocation prompt centers map on user (if allowed)
- [ ] Graceful error state if network is disconnected

**Step 3: Fix any issues found**

**Step 4: Final commit**

```bash
git add -A
git commit -m "chore: integration polish and final fixes"
```

---

## Summary

| Task | Description | Key Files |
|------|-------------|-----------|
| 1 | Project scaffolding | config.py, main.py, requirements.txt |
| 2 | File-based cache | cache.py + tests |
| 3 | RainViewer service | services/rainviewer.py + tests |
| 4 | Radar API router | routers/radar.py + tests |
| 5 | Open-Meteo service + router | services/openmeteo.py, routers/weather.py + tests |
| 6 | NWS alerts service + router | services/nws.py, routers/alerts.py + tests |
| 7 | Frontend HTML + CSS | index.html, style.css |
| 8 | Leaflet map setup | js/map.js |
| 9 | Radar overlay + animation | js/radar.js |
| 10 | Radar legend | js/app.js (legend init) |
| 11 | Weather info panel | js/weather.js |
| 12 | Alert banner | js/alerts.js |
| 13 | Docker setup | Dockerfile, docker-compose.yml |
| 14 | Integration test + polish | Manual verification |
