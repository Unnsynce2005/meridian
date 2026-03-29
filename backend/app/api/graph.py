from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.schemas import GraphData, JobCreate, JobOut
from app.services.graph import get_ego_graph, get_full_graph
from app.workers.queue import enqueue

router = APIRouter(prefix="/graph", tags=["graph"])


@router.get("", response_model=GraphData)
async def full_graph(
    max_nodes: int = Query(150, le=300),
    min_score: float = Query(0.0, ge=0.0, le=1.0),
    db: AsyncSession = Depends(get_db),
):
    return await get_full_graph(db, max_nodes=max_nodes, min_score=min_score)


@router.get("/{artifact_id}", response_model=GraphData)
async def ego_graph(
    artifact_id: uuid.UUID,
    hops: int = Query(2, ge=1, le=3),
    max_nodes: int = Query(60, le=150),
    db: AsyncSession = Depends(get_db),
):
    return await get_ego_graph(db, artifact_id, hops=hops, max_nodes=max_nodes)


@router.post("/rebuild", response_model=JobOut)
async def trigger_rebuild(db: AsyncSession = Depends(get_db)):
    """Queue a full connection rebuild."""
    job = await enqueue(db, "rebuild_connections", {})
    return job


@router.post("/ingest", response_model=JobOut)
async def trigger_ingest(req: JobCreate, db: AsyncSession = Depends(get_db)):
    """
    Queue an ingestion job.
    Payload: {"source": "spotify", "query": "ambient electronic"}
    """
    job = await enqueue(db, "ingest", req.payload)
    return job
