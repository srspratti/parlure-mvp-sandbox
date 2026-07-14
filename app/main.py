from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .config import BASE_DIR, settings
from .db import Base, engine
from .routers import api, teacher_api, web


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)   # swap for Alembic migrations in prod
    yield


app = FastAPI(title="Parlure API", version="0.1.0", lifespan=lifespan)
app.include_router(api.router)
app.include_router(teacher_api.router)
app.include_router(web.router)
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
