"""Bonjour LMS — main FastAPI app.

Thin composition: mounts routers, static SCORM content, background streak job.
"""
import asyncio
import logging
import os
from pathlib import Path

from fastapi import FastAPI, WebSocket
from fastapi.staticfiles import StaticFiles
from starlette.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

from db import close_client  # noqa: E402
from streak import streak_maintenance_loop  # noqa: E402
from scorm_service import SCORM_CONTENT_DIR  # noqa: E402
from routers.auth_router import router as auth_router  # noqa: E402
from routers.courses_router import router as courses_router  # noqa: E402
from routers.ai_router import router as ai_router  # noqa: E402
from routers.flashcards_router import router as flashcards_router  # noqa: E402
from routers.practice_router import router as practice_router, ws_signal_endpoint  # noqa: E402
from routers.practice_ai_router import router as practice_ai_router  # noqa: E402
from routers.private_router import router as private_router  # noqa: E402
from routers.stats_router import router as stats_router  # noqa: E402
from routers.payments_router import router as payments_router  # noqa: E402
from routers.certificate_router import router as certificate_router  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("bonjour")

app = FastAPI(title="Bonjour LMS API")

# Routers
app.include_router(auth_router)
app.include_router(courses_router)
app.include_router(ai_router)
app.include_router(flashcards_router)
app.include_router(practice_router)
app.include_router(practice_ai_router)
app.include_router(private_router)
app.include_router(stats_router)
app.include_router(payments_router)
app.include_router(certificate_router)


# Static SCORM content — served under /api/scorm so the ingress routes it to the backend
app.mount("/api/scorm", StaticFiles(directory=str(SCORM_CONTENT_DIR), html=True), name="scorm")


# WebRTC signaling WebSocket (app-level route so no /api prefix collision)
@app.websocket("/api/ws/signal/{room_id}")
async def ws_signal(websocket: WebSocket, room_id: str, peer_id: str, name: str = ""):
    await ws_signal_endpoint(websocket, room_id, peer_id, name)


# Health
@app.get("/api/")
async def root():
    return {"service": "Bonjour LMS", "status": "ok"}


app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


_bg_task: asyncio.Task | None = None


@app.on_event("startup")
async def _startup():
    global _bg_task
    _bg_task = asyncio.create_task(streak_maintenance_loop(interval_seconds=3600))
    logger.info("Bonjour backend ready. Streak maintenance loop scheduled.")


@app.on_event("shutdown")
async def _shutdown():
    global _bg_task
    if _bg_task is not None:
        _bg_task.cancel()
        try:
            await _bg_task
        except (asyncio.CancelledError, Exception):
            pass
    await close_client()
