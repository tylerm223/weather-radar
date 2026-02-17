from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from app.routers import radar, weather, alerts

app = FastAPI(title="Weather Radar")


@app.get("/")
async def index():
    return FileResponse("static/index.html")


# API routers registered before static mount (mount catches all remaining routes)
app.include_router(radar.router)
app.include_router(weather.router)
app.include_router(alerts.router)

# Static files mounted after API routers are added
app.mount("/static", StaticFiles(directory="static"), name="static")


if __name__ == "__main__":
    import uvicorn
    from app.config import settings

    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=True)
