from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import Artifact, Connection
from app.schemas import (
    ArtifactCreate,
    ArtifactOut,
    ArtifactWithConnections,
    ConnectionOut,
    SearchRequest,
    SimilarityRequest,
    TasteInput,
)
from app.services.embeddings import encode_text
from app.services.similarity import find_similar
from app.workers.queue import enqueue

router = APIRouter(prefix="/artifacts", tags=["artifacts"])


@router.get("", response_model=list[ArtifactOut])
async def list_artifacts(
    kind: str | None = None,
    source: str | None = None,
    limit: int = Query(50, le=200),
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
):
    q = select(Artifact).order_by(Artifact.created_at.desc()).offset(offset).limit(limit)
    if kind:
        q = q.where(Artifact.kind == kind)
    if source:
        q = q.where(Artifact.source == source)
    result = await db.execute(q)
    return result.scalars().all()


@router.get("/stats")
async def artifact_stats(db: AsyncSession = Depends(get_db)):
    total = (await db.execute(select(func.count(Artifact.id)))).scalar()
    embedded = (await db.execute(
        select(func.count(Artifact.id)).where(Artifact.embedding.isnot(None))
    )).scalar()
    by_kind = dict((await db.execute(
        select(Artifact.kind, func.count(Artifact.id)).group_by(Artifact.kind)
    )).fetchall())
    by_source = dict((await db.execute(
        select(Artifact.source, func.count(Artifact.id)).group_by(Artifact.source)
    )).fetchall())
    connections = (await db.execute(select(func.count(Connection.id)))).scalar()

    return {
        "total_artifacts": total,
        "embedded": embedded,
        "unembedded": total - embedded,
        "connections": connections,
        "by_kind": by_kind,
        "by_source": by_source,
    }


@router.get("/{artifact_id}", response_model=ArtifactOut)
async def get_artifact(artifact_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    artifact = await db.get(Artifact, artifact_id)
    if not artifact:
        raise HTTPException(404, "artifact not found")
    return artifact


@router.get("/{artifact_id}/connections")
async def get_connections(
    artifact_id: uuid.UUID,
    limit: int = Query(10, le=50),
    db: AsyncSession = Depends(get_db),
):
    from app.services.similarity import find_similar_to_artifact

    pairs = await find_similar_to_artifact(db, artifact_id, limit=limit)
    return [
        {"artifact": ArtifactOut.model_validate(a), "score": round(s, 4)}
        for a, s in pairs
    ]


@router.post("/search")
async def search_artifacts(req: SearchRequest, db: AsyncSession = Depends(get_db)):
    """
    Semantic search: encode the query text and find nearest artifacts.
    """
    vec = encode_text([req.query])[0]
    pairs = await find_similar(
        db, vec.tolist(), limit=req.limit, kinds=req.kinds
    )
    return [
        {"artifact": ArtifactOut.model_validate(a), "score": round(s, 4)}
        for a, s in pairs
    ]


@router.post("/taste")
async def taste_profile(req: TasteInput, db: AsyncSession = Depends(get_db)):
    """
    User submits a list of things they like as free text.
    We encode the combined text and return nearest artifacts.
    """
    combined = " | ".join(req.items)
    vec = encode_text([combined])[0]
    pairs = await find_similar(db, vec.tolist(), limit=30)
    return [
        {"artifact": ArtifactOut.model_validate(a), "score": round(s, 4)}
        for a, s in pairs
    ]


@router.post("", response_model=ArtifactOut, status_code=201)
async def create_artifact(data: ArtifactCreate, db: AsyncSession = Depends(get_db)):
    artifact = Artifact(**data.model_dump())
    db.add(artifact)
    await db.commit()
    await db.refresh(artifact)

    # queue embedding job
    await enqueue(db, "embed_artifact", {"artifact_id": str(artifact.id)})
    return artifact
