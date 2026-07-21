# pyrefly: ignore [missing-import]

from contextlib import asynccontextmanager
from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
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


app=FastAPI(
    Title="Eterno",
    version="2.0.0",
    description="Eterno backend API — Unified Developer Profile Platform",
    lifespan=lifespan,
)
app.include_router(contest_router)
app.include_router(auth_router)
app.include_router(dashboard_router)

from core.config import settings

# Parse allowed origins list from configuration
allowed_origins_list = [
    origin.strip() for origin in settings.ALLOWED_ORIGINS.split(",") if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins_list if allowed_origins_list else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
@app.get("/health")
def get_health():
    return {"status": "ok"}
@app.head("/health")
def head_health():
    return Response(status_code=200)

