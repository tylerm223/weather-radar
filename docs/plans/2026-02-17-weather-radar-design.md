# Local Weather Radar — Design Document

**Date:** 2026-02-17
**Status:** Approved

## Summary

A locally-hosted weather radar application that streams historical and projected precipitation radar imagery over an interactive map. Containerized with Docker Compose for single-command startup.

## Architecture

Three-layer system: external data sources -> Python backend -> interactive web frontend.

```
┌─────────────────────────────────────────────────────┐
│  Browser (Leaflet + JS)                             │
│  ┌──────────┐ ┌──────────────┐ ┌────────────────┐  │
│  │ Map +    │ │ Animation    │ │ Weather Info   │  │
│  │ Radar    │ │ Controls     │ │ Panel          │  │
│  │ Overlay  │ │ (play/scrub) │ │ (temp/precip)  │  │
│  └──────────┘ └──────────────┘ └────────────────┘  │
└───────────────────────┬─────────────────────────────┘
                        │
┌───────────────────────┴─────────────────────────────┐
│  FastAPI Backend                                     │
│  ┌────────────┐ ┌─────────────┐ ┌────────────────┐ │
│  │ Radar Tile │ │ Weather     │ │ NWS Alerts     │ │
│  │ Proxy +    │ │ Forecast    │ │ Service        │ │
│  │ Cache      │ │ Service     │ │                │ │
│  └─────┬──────┘ └──────┬──────┘ └───────┬────────┘ │
└────────┼───────────────┼────────────────┼───────────┘
         │               │                │
    RainViewer       Open-Meteo       NWS API
    (radar tiles)    (forecasts)      (alerts)
```

## Data Sources

All free, no API keys required.

| Source | Data | Update Frequency | Format |
|--------|------|-----------------|--------|
| RainViewer API | Radar tiles (past ~2hr + forecast ~30min) | Every 10 min | XYZ tiles (PNG) |
| Open-Meteo API | Temperature, precipitation probability, hourly forecast | Every 15 min | JSON |
| NWS API (api.weather.gov) | Weather alerts, warnings, watches | Real-time | GeoJSON |

## Backend — FastAPI + Python

### API Endpoints

- `GET /api/radar/frames` — Available radar timestamps (past + forecast)
- `GET /api/radar/tile/{z}/{x}/{y}/{timestamp}` — Proxied + cached radar tile
- `GET /api/weather/{lat}/{lon}` — Current conditions + hourly forecast
- `GET /api/alerts/{lat}/{lon}` — Active NWS alerts for area
- `GET /` — Serves frontend static files

### Caching

File-based tile cache in `./cache/` directory:
- Radar tiles: 10 min TTL
- Weather forecasts: 15 min TTL
- NWS alerts: 5 min TTL
- Cache cleanup: prune files older than 3 hours on startup and periodically

### Dependencies

- `fastapi` + `uvicorn` — Web framework
- `httpx` — Async HTTP client for external APIs
- `aiofiles` — Async file I/O for cache

## Frontend — Leaflet + Vanilla JS

### Map

- **Base layer:** CartoDB Dark Matter (free dark tile set, makes radar pop)
- **Radar overlay:** RainViewer tiles as Leaflet TileLayer, semi-transparent
- **Initial view:** Browser geolocation if permitted, otherwise center of CONUS (39.8, -98.6, zoom 5)

### Animation Controls

- Play/pause button
- Speed control (0.5x, 1x, 2x)
- Frame-by-frame step forward/back
- Loops through all available frames (historical + forecast)
- Visual divider between historical and forecast frames
- Auto-refresh: polls `/api/radar/frames` every 2 minutes, appends new frames

### Timeline Scrubber

- Horizontal slider spanning all available frames
- Timestamp label showing current frame time
- Color-coded: blue for historical, orange for forecast
- Draggable for manual scrubbing

### Radar Legend

- Vertical color bar showing dBZ scale
- Labels for precipitation intensity (light, moderate, heavy, extreme)
- Precipitation type indicators (rain, snow, mixed) when available

### Weather Info Panel

- Appears on map click at any location
- Current temperature, humidity, wind
- Hourly precipitation probability (next 12 hours)
- Mini bar chart of precipitation forecast

### Alert Banner

- Top-of-page banner when active NWS alerts exist for visible area
- Color-coded by severity (watch=yellow, warning=orange, emergency=red)
- Expandable for alert details

### Error Handling

- "Radar data unavailable" overlay when RainViewer is unreachable
- Graceful fallbacks for weather/alert API failures
- Connection status indicator

## Docker Compose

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

Single container. No database, no Redis. File-based cache only.

## Project Structure

```
weather-radar/
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
├── README.md
├── app/
│   ├── main.py              # FastAPI app, mounts static files
│   ├── routers/
│   │   ├── radar.py          # /api/radar/* endpoints
│   │   ├── weather.py        # /api/weather/* endpoints
│   │   └── alerts.py         # /api/alerts/* endpoints
│   ├── services/
│   │   ├── rainviewer.py     # RainViewer API client
│   │   ├── openmeteo.py      # Open-Meteo API client
│   │   └── nws.py            # NWS API client
│   ├── cache.py              # File-based cache layer
│   └── config.py             # Settings (env vars, defaults)
├── static/
│   ├── index.html
│   ├── css/
│   │   └── style.css
│   └── js/
│       ├── app.js            # Main app initialization
│       ├── map.js            # Leaflet map setup
│       ├── radar.js          # Radar overlay + animation
│       ├── weather.js        # Weather info panel
│       └── alerts.js         # Alert banner
├── cache/                    # Tile cache (gitignored, Docker volume)
└── docs/
    └── plans/
```

## Future Enhancements (v2+)

- Individual NEXRAD station data for high-resolution deep-dives
- Lightning strike overlay
- Wind/temperature map overlays
- Multi-location bookmarks
- Mobile-optimized layout
- Historical radar archive (store frames locally for 24h+ playback)
- Notification system for approaching severe weather
