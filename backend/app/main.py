from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("meridian starting up")
    yield
    logger.info("meridian shutting down")


app = FastAPI(
    title="Meridian",
    description="Cross-media cultural discovery engine",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# mount routers
from app.api.artifacts import router as artifacts_router
from app.api.graph import router as graph_router
from app.api.ws import router as ws_router
from app.api.discover import router as discover_router

app.include_router(artifacts_router, prefix="/api")
app.include_router(graph_router, prefix="/api")
app.include_router(discover_router, prefix="/api")
app.include_router(ws_router)


@app.get("/api/health")
async def health():
    from sqlalchemy import text
    from app.db import engine
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    return {"status": "ok"}
