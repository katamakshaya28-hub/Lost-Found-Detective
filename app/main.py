"""FastAPI application entry point."""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from time import monotonic

from app.api.routes import router
from app.core.config import Settings
from app.services.ai import GeminiService
from app.services.notifier import Notifier
from app.services.repository import FirestoreRepository, MemoryRepository


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize cloud adapters once per process."""
    settings = app.state.settings
    repo = FirestoreRepository(settings.google_cloud_project) if settings.google_cloud_project else MemoryRepository()
    app.state.repository = repo
    app.state.ai = GeminiService(settings)
    app.state.notifier = Notifier(repo, settings)
    yield


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build app and attach security middleware and dependencies."""
    app = FastAPI(title="The Lost & Found Detective", version="1.0.0", lifespan=lifespan)
    app.state.settings = settings or Settings()
    app.state.rate_windows = {}
    origins = [x.strip() for x in app.state.settings.allowed_origins.split(",") if x.strip()]
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=True, allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type"])

    @app.middleware("http")
    async def security_headers(request, call_next):
        if (request.url.path == "/api/items" and request.method == "POST") or request.url.path.startswith("/api/claims/"):
            key = (request.client.host if request.client else "unknown", request.url.path.split("/")[2])
            now = monotonic()
            timestamps = [t for t in app.state.rate_windows.get(key, []) if now - t < 60]
            maximum = 10 if key[1] == "items" else 5
            if len(timestamps) >= maximum:
                return JSONResponse({"detail": "Too many requests. Please try again shortly."}, status_code=429)
            timestamps.append(now)
            app.state.rate_windows[key] = timestamps
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data: https:; script-src 'self' https://maps.googleapis.com https://maps.gstatic.com https://www.gstatic.com; style-src 'self' 'unsafe-inline'; connect-src 'self' https://identitytoolkit.googleapis.com https://securetoken.googleapis.com https://maps.googleapis.com https://maps.gstatic.com https://www.googleapis.com"
        return response

    app.mount("/static", StaticFiles(directory="app/static"), name="static")
    app.include_router(router)
    return app


app = create_app()
