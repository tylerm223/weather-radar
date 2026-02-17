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
