from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from core.config import settings
from core.scheduler import start_scheduler, shutdown_scheduler

from api.contest_routes import router as contest_router
from api.auth_routes import router as auth_router
from api.dashboard_routes import router as dashboard_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Start the background contest sync scheduler
    start_scheduler()
    yield
    # Shutdown the background contest sync scheduler
    shutdown_scheduler()


app = FastAPI(
    title="Eterno",
    version="2.0.0",
    description="Eterno backend API — Unified Developer Profile Platform",
    lifespan=lifespan,
)

# ── IMPORTANT: Add CORS Middleware BEFORE including routers ──────────────────
allowed_origins_list = [
    origin.strip() for origin in settings.ALLOWED_ORIGINS.split(",") if origin.strip()
]

use_wildcard_regex = "*" in allowed_origins_list or not allowed_origins_list

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins_list if not use_wildcard_regex else [],
    allow_origin_regex=r"https?://.*" if use_wildcard_regex else None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers after CORS middleware is registered
app.include_router(contest_router)
app.include_router(auth_router)
app.include_router(dashboard_router)


@app.get("/health")
def get_health():
    return {"status": "ok"}


@app.head("/health")
def head_health():
    return {"status": "ok"}
