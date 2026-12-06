import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.firebase import init_firebase
from app.routers import health
from app.routers.api import router as api_router
from app.routers.auth import router as auth_router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("vizent")

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    description="Intelligent Business Operations Platform",
    version="0.2.0",
)

origins = [o.strip() for o in settings.frontend_origin.split(",") if o.strip()]
# Demo build: allow Cloud Run hosts + any origin when DEMO_MODE (proxy is preferred path)
allow_all = settings.demo_mode or not origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if allow_all else origins,
    allow_origin_regex=None
    if allow_all
    else r"https://vizent-web-[\w-]+\.(a\.run\.app|asia-south1\.run\.app)",
    allow_credentials=not allow_all,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(auth_router)
app.include_router(api_router)


@app.on_event("startup")
def on_startup() -> None:
    init_firebase()
    logger.info("%s API starting (demo_mode=%s)", settings.app_name, settings.demo_mode)


@app.get("/")
def root():
    return {
        "name": settings.app_name,
        "tagline": settings.app_tagline,
        "docs": "/docs",
        "health": "/health",
        "api": "/api",
    }
