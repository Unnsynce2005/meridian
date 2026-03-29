"""
Job queue backed by PostgreSQL.

Uses SELECT ... FOR UPDATE SKIP LOCKED for safe concurrent dequeue.
This is the same pattern used by Graphile Worker, good-job (Ruby),
and other pg-based queues. The tradeoff vs Celery+Redis:
  - Pro: zero additional infrastructure, transactional with app data
  - Con: no priority queues, no delayed retry out of the box
  - At our scale (<100 jobs/hour), the cons don't matter.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Job


async def enqueue(db: AsyncSession, kind: str, payload: dict | None = None) -> Job:
    job = Job(kind=kind, payload=payload or {})
    db.add(job)
    await db.commit()
    await db.refresh(job)
    return job


async def dequeue(db: AsyncSession) -> Job | None:
    """
    Atomically claim the oldest pending job.
    SKIP LOCKED ensures multiple workers don't grab the same job.
    """
    result = await db.execute(
        text("""
            UPDATE jobs
            SET status = 'running', started_at = now()
            WHERE id = (
                SELECT id FROM jobs
                WHERE status = 'pending'
                ORDER BY created_at
                FOR UPDATE SKIP LOCKED
                LIMIT 1
            )
            RETURNING id
        """)
    )
    row = result.fetchone()
    if row is None:
        return None

    await db.commit()
    return await db.get(Job, row[0])


async def complete(db: AsyncSession, job_id: uuid.UUID, result: dict | None = None) -> None:
    await db.execute(
        update(Job)
        .where(Job.id == job_id)
        .values(status="done", result=result or {}, finished_at=datetime.now(timezone.utc))
    )
    await db.commit()


async def fail(db: AsyncSession, job_id: uuid.UUID, error: str) -> None:
    await db.execute(
        update(Job)
        .where(Job.id == job_id)
        .values(status="failed", error=error, finished_at=datetime.now(timezone.utc))
    )
    await db.commit()


async def get_job(db: AsyncSession, job_id: uuid.UUID) -> Job | None:
    return await db.get(Job, job_id)
