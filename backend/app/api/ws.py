"""
WebSocket endpoint for streaming job status updates.
Frontend connects here to get real-time feedback on ingestion/embedding jobs.
"""
from __future__ import annotations

import asyncio
import json
import logging
import uuid

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.db import async_session
from app.workers.queue import get_job

router = APIRouter()
logger = logging.getLogger(__name__)

# simple in-memory subscriber registry
_subscribers: dict[str, set[WebSocket]] = {}


async def notify_job_update(job_id: uuid.UUID, status: str, data: dict | None = None):
    """Called by worker to push updates to connected clients."""
    key = str(job_id)
    sockets = _subscribers.get(key, set())
    msg = json.dumps({"job_id": key, "status": status, **(data or {})})
    dead = set()
    for ws in sockets:
        try:
            await ws.send_text(msg)
        except Exception:
            dead.add(ws)
    _subscribers[key] = sockets - dead


@router.websocket("/ws/jobs/{job_id}")
async def job_status_ws(websocket: WebSocket, job_id: uuid.UUID):
    await websocket.accept()
    key = str(job_id)
    _subscribers.setdefault(key, set()).add(websocket)

    try:
        # immediately send current status
        async with async_session() as db:
            job = await get_job(db, job_id)
            if job:
                await websocket.send_json({
                    "job_id": key,
                    "status": job.status,
                    "result": job.result,
                    "error": job.error,
                })

        # keep alive — client can send pings, we just hold the connection
        while True:
            try:
                await asyncio.wait_for(websocket.receive_text(), timeout=30)
            except asyncio.TimeoutError:
                # send a heartbeat
                await websocket.send_json({"type": "ping"})
    except WebSocketDisconnect:
        pass
    finally:
        _subscribers.get(key, set()).discard(websocket)


@router.websocket("/ws/firehose")
async def firehose_ws(websocket: WebSocket):
    """
    Stream all job updates. Used by the frontend dashboard.
    Polls the DB every 2 seconds for recently changed jobs.
    """
    await websocket.accept()
    last_check = None

    try:
        while True:
            from sqlalchemy import select, or_
            from app.models import Job
            from datetime import datetime, timezone, timedelta

            now = datetime.now(timezone.utc)
            cutoff = last_check or (now - timedelta(seconds=10))

            async with async_session() as db:
                result = await db.execute(
                    select(Job).where(
                        or_(
                            Job.started_at > cutoff,
                            Job.finished_at > cutoff,
                        )
                    ).order_by(Job.created_at.desc()).limit(20)
                )
                jobs = result.scalars().all()

                if jobs:
                    await websocket.send_json({
                        "type": "jobs_update",
                        "jobs": [
                            {
                                "id": str(j.id),
                                "kind": j.kind,
                                "status": j.status,
                                "created_at": j.created_at.isoformat() if j.created_at else None,
                                "finished_at": j.finished_at.isoformat() if j.finished_at else None,
                            }
                            for j in jobs
                        ],
                    })

            last_check = now
            await asyncio.sleep(2)
    except WebSocketDisconnect:
        pass
