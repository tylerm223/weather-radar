# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Weather Radar is a locally-hosted weather app displaying precipitation radar on an interactive Leaflet map. FastAPI backend proxies and caches data from three free APIs (no keys needed): RainViewer (radar tiles), Open-Meteo (forecasts), NWS (alerts). Vanilla JS frontend, no build step.

## Commands

```bash
# Run dev server (auto-reload)
python -m uvicorn app.main:app --host 0.0.0.0 --port 8080 --reload

# Run all tests
pytest

# Run single test file
pytest tests/test_cache.py

# Run tests matching name pattern
pytest -k "test_get"

# Docker deployment
docker-compose up
```

## Architecture

```
Browser (Leaflet + vanilla JS)
    │ HTTP/JSON
FastAPI Backend (async, Python 3.12)
    │ httpx async
RainViewer / Open-Meteo / NWS APIs
```

**Backend (`app/`):** FastAPI app with router-per-resource pattern. Each router in `routers/` instantiates its own service from `services/` and its own `FileCache` instance. Services are async HTTP clients that parse external API responses into dicts.

**Frontend (`static/`):** No build system. Singleton JS objects (`WeatherMap`, `Radar`, `Weather`, `Alerts`) in separate files loaded via script tags. Leaflet TileLayer opacity toggling drives radar animation.

**Caching (`app/cache.py`):** File-based cache in `./cache/` with `.data`/`.meta` file pairs. TTL-based expiration. Each resource has its own TTL configured in `app/config.py`.

## Key API Endpoints

| Endpoint | Purpose | Cache TTL |
|----------|---------|-----------|
| `/api/radar/frames` | Available radar timestamps | 120s |
| `/api/radar/tile/{z}/{x}/{y}/{timestamp}` | Proxied RainViewer PNG tile | 600s |
| `/api/weather/{lat}/{lon}` | Current conditions + 12hr forecast | 900s |
| `/api/alerts/{lat}/{lon}` | Active NWS weather alerts | 300s |

## Configuration

Settings in `app/config.py` use pydantic-settings and can be overridden via environment variables: `DEFAULT_LAT`, `DEFAULT_LON`, `DEFAULT_ZOOM`, `CACHE_DIR`, `HOST`, `PORT`, and TTL values (`RADAR_FRAMES_TTL`, `RADAR_TILE_TTL`, `WEATHER_TTL`, `ALERTS_TTL`).

## Adding New Features

**New API endpoint:** Create a service in `app/services/`, a router in `app/routers/`, then include the router in `app/main.py`. Follow existing patterns — each router owns its cache and service instance.

**New frontend module:** Add a JS file in `static/js/`, add a `<script>` tag in `static/index.html`, and initialize it in `app.js`'s `initApp()`.

## External Data Sources

All free, no API keys:
- **RainViewer** (`api.rainviewer.com`): Radar frame metadata + tile PNGs
- **Open-Meteo** (`api.open-meteo.com`): Weather forecasts (Fahrenheit, MPH, inches)
- **NWS** (`api.weather.gov`): Active weather alerts as GeoJSON
