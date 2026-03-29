"""
Vector similarity queries and connection graph maintenance.

Uses pgvector's cosine distance operator (<=>) for nearest-neighbor search
and builds the connections table by finding all pairs above the similarity
threshold. The `dimensions` field on each connection records which embedding
dimensions contributed most to the match — useful for explaining *why* two
artifacts are connected, not just that they are.
"""
from __future__ import annotations

import logging
import uuid

import numpy as np
from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import Artifact, Connection

logger = logging.getLogger(__name__)


async def find_similar(
    db: AsyncSession,
    embedding: list[float],
    *,
    limit: int = 20,
    kinds: list[str] | None = None,
    exclude_ids: list[uuid.UUID] | None = None,
) -> list[tuple[Artifact, float]]:
    """
    Find artifacts nearest to the given embedding vector.
    Returns list of (artifact, cosine_similarity) tuples, sorted by similarity desc.
    """
    vec_literal = f"'[{','.join(str(x) for x in embedding)}]'"

    # pgvector's <=> operator returns cosine *distance*, so similarity = 1 - distance
    query = f"""
        SELECT id, 1 - (embedding <=> {vec_literal}::vector) AS similarity
        FROM artifacts
        WHERE embedding IS NOT NULL
    """
    params = {}

    if kinds:
        query += " AND kind = ANY(:kinds)"
        params["kinds"] = kinds

    if exclude_ids:
        query += " AND id != ALL(:exclude_ids)"
        params["exclude_ids"] = [str(x) for x in exclude_ids]

    query += " ORDER BY embedding <=> {vec_literal}::vector LIMIT :lim".replace(
        "{vec_literal}", vec_literal
    )
    params["lim"] = limit

    # run raw SQL because pgvector operators aren't natively in SQLAlchemy
    result = await db.execute(text(query.replace(f"{vec_literal}::vector", f"{vec_literal}::vector")), params)
    rows = result.fetchall()

    if not rows:
        return []

    # fetch full artifact objects
    ids = [r[0] for r in rows]
    sims = {str(r[0]): r[1] for r in rows}

    artifacts = (await db.execute(
        select(Artifact).where(Artifact.id.in_(ids))
    )).scalars().all()

    out = [(a, sims[str(a.id)]) for a in artifacts]
    out.sort(key=lambda x: x[1], reverse=True)
    return out


async def find_similar_to_artifact(
    db: AsyncSession,
    artifact_id: uuid.UUID,
    limit: int = 10,
) -> list[tuple[Artifact, float]]:
    """Find artifacts most similar to a given artifact."""
    artifact = await db.get(Artifact, artifact_id)
    if artifact is None or artifact.embedding is None:
        return []

    return await find_similar(
        db, list(artifact.embedding), limit=limit, exclude_ids=[artifact_id]
    )


def _top_contributing_dims(
    vec_a: np.ndarray, vec_b: np.ndarray, top_k: int = 5
) -> dict[str, float]:
    """
    Identify which embedding dimensions contribute most to the similarity
    between two vectors. Returns dict mapping dim index to contribution.
    Contribution = a[i] * b[i] (component of the dot product).
    """
    contributions = vec_a * vec_b
    top_idx = np.argsort(contributions)[-top_k:][::-1]
    return {str(int(i)): round(float(contributions[i]), 4) for i in top_idx}


async def rebuild_connections(
    db: AsyncSession,
    artifact_ids: list[uuid.UUID] | None = None,
) -> int:
    """
    (Re)build connection edges for the given artifacts (or all if None).
    For each artifact, find its nearest neighbors and create/update Connection rows.
    Returns number of connections created.
    """
    query = select(Artifact).where(Artifact.embedding.isnot(None))
    if artifact_ids:
        query = query.where(Artifact.id.in_(artifact_ids))

    result = await db.execute(query)
    artifacts = result.scalars().all()

    if not artifacts:
        return 0

    created = 0
    for artifact in artifacts:
        # wipe old connections from this artifact
        await db.execute(
            delete(Connection).where(Connection.source_artifact_id == artifact.id)
        )

        neighbors = await find_similar(
            db,
            list(artifact.embedding),
            limit=settings.max_connections_per_artifact,
            exclude_ids=[artifact.id],
        )

        for neighbor, score in neighbors:
            if score < settings.similarity_threshold:
                continue

            dims = _top_contributing_dims(
                np.array(artifact.embedding), np.array(neighbor.embedding)
            )

            conn = Connection(
                source_artifact_id=artifact.id,
                target_artifact_id=neighbor.id,
                score=round(score, 4),
                dimensions=dims,
            )
            db.add(conn)
            created += 1

    await db.commit()
    logger.info("rebuilt %d connections for %d artifacts", created, len(artifacts))
    return created
