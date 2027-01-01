from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routers import (
    assets,
    auth,
    contracts,
    customers,
    dashboard,
    finance,
    jobs,
    media,
    payroll,
    plants,
    production,
    quality,
    reports,
    settings as settings_router,
    sync,
    tables_water,
    updates,
    workforce,
)
from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.core.rate_limit import InMemoryRateLimitMiddleware
from app.core.websocket import ws_manager
import app.models  # noqa: F401
from app.services.seed import bootstrap_system_data


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        bootstrap_system_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Enterprise Commercial Solar Panel Cleaning Business Management API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(
        set(
            settings.cors_origin_list
            + [
                "capacitor://localhost",
                "http://localhost",
                "https://localhost",
                "http://10.0.2.2:8000",
            ]
        )
    ),
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(InMemoryRateLimitMiddleware)

# Mount uploads directory for locally stored photos, receipts, documents, and media library
app.mount("/uploads", StaticFiles(directory=str(settings.upload_path)), name="uploads")

# Register all 12+ business module routers
app.include_router(auth.router)
app.include_router(settings_router.router)
app.include_router(dashboard.router)
app.include_router(customers.router)
app.include_router(plants.router)
app.include_router(contracts.router)
app.include_router(jobs.router)
app.include_router(workforce.router)
app.include_router(tables_water.router)
app.include_router(payroll.router)
app.include_router(updates.router)
app.include_router(production.router)
app.include_router(quality.router)
app.include_router(assets.router)
app.include_router(finance.router)
app.include_router(reports.router)
app.include_router(media.router)
app.include_router(sync.router)


@app.get("/health", tags=["System"])
def health_check():
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.APP_ENV,
    }


@app.websocket("/ws/live")
async def live_updates(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)


# Serve downloadable APK releases if present
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_RELEASES_DIR = _PROJECT_ROOT / "releases"
_RELEASES_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/downloads", StaticFiles(directory=str(_RELEASES_DIR)), name="downloads")

# Serve built Mobile-First Web/PWA frontend directly from FastAPI for 1-click startup
_WEB_DIST = _PROJECT_ROOT / "web" / "dist"
if _WEB_DIST.exists():
    if (_WEB_DIST / "assets").exists():
        app.mount("/assets", StaticFiles(directory=str(_WEB_DIST / "assets")), name="web-assets")
    if (_WEB_DIST / "media").exists():
        app.mount("/media", StaticFiles(directory=str(_WEB_DIST / "media")), name="web-media")

    @app.get("/", include_in_schema=False)
    def serve_spa_root():
        return FileResponse(str(_WEB_DIST / "index.html"))

    @app.get("/manifest.json", include_in_schema=False)
    def serve_manifest():
        return FileResponse(str(_WEB_DIST / "manifest.json"))
