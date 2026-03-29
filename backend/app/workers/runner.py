"""
Background worker process. Polls the job queue and dispatches tasks.
Run as: python -m app.workers.runner
"""
from __future__ import annotations

import asyncio
import logging
import traceback

from app.config import settings
from app.db import async_session
from app.workers import queue

logger = logging.getLogger(__name__)

# task registry — maps job kind to async handler function
HANDLERS: dict[str, callable] = {}


def register(kind: str):
    """Decorator to register a task handler."""
    def wrapper(fn):
        HANDLERS[kind] = fn
        return fn
    return wrapper


# ── task definitions ────────────────────────────────────────────────

@register("embed_artifact")
async def handle_embed_artifact(payload: dict) -> dict:
    from app.services.embeddings import embed_artifact
    from app.models import Artifact
    from sqlalchemy import select

    artifact_id = payload["artifact_id"]

    async with async_session() as db:
        artifact = await db.get(Artifact, artifact_id)
        if artifact is None:
            return {"skipped": True, "reason": "artifact not found"}

        if artifact.has_embedding and not payload.get("force"):
            return {"skipped": True, "reason": "already embedded"}

        vec = embed_artifact(
            title=artifact.title,
            creator=artifact.creator,
            kind=artifact.kind,
            year=artifact.year,
            description=artifact.description,
            meta=artifact.meta,
        )
        artifact.embedding = vec.tolist()
        await db.commit()

    return {"embedded": True, "artifact_id": str(artifact_id)}


@register("embed_batch")
async def handle_embed_batch(payload: dict) -> dict:
    """Embed all artifacts that don't have embeddings yet."""
    from app.services.embeddings import embed_artifact
    from app.models import Artifact
    from sqlalchemy import select

    batch_size = payload.get("batch_size", settings.worker_batch_size)

    async with async_session() as db:
        result = await db.execute(
            select(Artifact)
            .where(Artifact.embedding.is_(None))
            .limit(batch_size)
        )
        artifacts = result.scalars().all()

        if not artifacts:
            return {"processed": 0}

        for artifact in artifacts:
            vec = embed_artifact(
                title=artifact.title,
                creator=artifact.creator,
                kind=artifact.kind,
                year=artifact.year,
                description=artifact.description,
                meta=artifact.meta,
            )
            artifact.embedding = vec.tolist()

        await db.commit()

    return {"processed": len(artifacts)}


@register("rebuild_connections")
async def handle_rebuild_connections(payload: dict) -> dict:
    from app.services.similarity import rebuild_connections

    artifact_ids = payload.get("artifact_ids")

    async with async_session() as db:
        count = await rebuild_connections(db, artifact_ids)

    return {"connections_created": count}


@register("ingest")
async def handle_ingest(payload: dict) -> dict:
    source = payload["source"]
    query = payload.get("query", "")

    from app.ingest.spotify import SpotifyIngestor
    from app.ingest.openlibrary import OpenLibraryIngestor
    from app.ingest.letterboxd import LetterboxdIngestor
    from app.ingest.bandcamp import BandcampIngestor

    ingestors = {
        "spotify": SpotifyIngestor,
        "openlibrary": OpenLibraryIngestor,
        "letterboxd": LetterboxdIngestor,
        "bandcamp": BandcampIngestor,
    }

    cls = ingestors.get(source)
    if cls is None:
        return {"error": f"unknown source: {source}"}

    async with async_session() as db:
        ingestor = cls(db)
        count = await ingestor.ingest(query)

    return {"source": source, "ingested": count}


# ── main loop ───────────────────────────────────────────────────────

async def run():
    logger.info("worker started — polling every %ds", settings.worker_poll_interval)
    logger.info("registered handlers: %s", list(HANDLERS.keys()))

    while True:
        async with async_session() as db:
            job = await queue.dequeue(db)

        if job is None:
            await asyncio.sleep(settings.worker_poll_interval)
            continue

        handler = HANDLERS.get(job.kind)
        if handler is None:
            logger.error("no handler for job kind %r", job.kind)
            async with async_session() as db:
                await queue.fail(db, job.id, f"unknown job kind: {job.kind}")
            continue

        logger.info("processing job %s [%s]", job.id, job.kind)
        try:
            result = await handler(job.payload)
            async with async_session() as db:
                await queue.complete(db, job.id, result)
            logger.info("job %s done: %s", job.id, result)
        except Exception:
            tb = traceback.format_exc()
            logger.exception("job %s failed", job.id)
            async with async_session() as db:
                await queue.fail(db, job.id, tb)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(message)s")
    asyncio.run(run())
