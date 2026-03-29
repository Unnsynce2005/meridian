"""
Graph traversal and subgraph extraction.

The connections table is a weighted directed graph. This module handles:
- Ego-graph extraction (N-hop neighborhood around a node)
- Full graph export for the frontend force layout
- Community detection via label propagation (if we ever need it)
"""
from __future__ import annotations

import uuid
from collections import defaultdict

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Artifact, Connection
from app.schemas import GraphData, GraphEdge, GraphNode


async def get_ego_graph(
    db: AsyncSession,
    center_id: uuid.UUID,
    hops: int = 2,
    max_nodes: int = 60,
) -> GraphData:
    """
    Extract the N-hop neighborhood around an artifact.
    BFS outward from center, collecting nodes and edges up to max_nodes.
    """
    visited: set[uuid.UUID] = set()
    frontier = {center_id}
    all_edges: list[tuple[uuid.UUID, uuid.UUID, float, dict]] = []

    for _ in range(hops):
        if not frontier or len(visited) >= max_nodes:
            break

        edges = await db.execute(
            select(Connection).where(
                or_(
                    Connection.source_artifact_id.in_(frontier),
                    Connection.target_artifact_id.in_(frontier),
                )
            )
        )

        next_frontier: set[uuid.UUID] = set()
        for conn in edges.scalars().all():
            s, t = conn.source_artifact_id, conn.target_artifact_id
            all_edges.append((s, t, conn.score, conn.dimensions))
            for node_id in (s, t):
                if node_id not in visited:
                    next_frontier.add(node_id)

        visited.update(frontier)
        frontier = next_frontier - visited

        if len(visited) + len(frontier) > max_nodes:
            # trim frontier to stay within budget
            frontier = set(list(frontier)[:max_nodes - len(visited)])

    visited.update(frontier)

    # fetch artifact data for all nodes
    node_ids = list(visited)
    if not node_ids:
        return GraphData(nodes=[], edges=[])

    artifacts = (await db.execute(
        select(Artifact).where(Artifact.id.in_(node_ids))
    )).scalars().all()

    artifact_map = {a.id: a for a in artifacts}

    nodes = [
        GraphNode(
            id=str(a.id),
            title=a.title,
            kind=a.kind,
            source=a.source,
            creator=a.creator,
            year=a.year,
            image_url=a.image_url,
        )
        for a in artifacts
    ]

    # deduplicate edges (a→b and b→a collapse into one)
    seen_pairs: set[frozenset] = set()
    edges = []
    for s, t, score, dims in all_edges:
        pair = frozenset((s, t))
        if pair in seen_pairs:
            continue
        if s not in artifact_map or t not in artifact_map:
            continue
        seen_pairs.add(pair)
        edges.append(GraphEdge(
            source=str(s), target=str(t), score=score, dimensions=dims
        ))

    return GraphData(nodes=nodes, edges=edges)


async def get_full_graph(
    db: AsyncSession,
    max_nodes: int = 200,
    min_score: float | None = None,
) -> GraphData:
    """
    Export the full graph (or a sampled subgraph if it's too large).
    Used for the initial "explore everything" view.
    """
    threshold = min_score or 0.0

    # get top artifacts by connection count (most connected = most interesting)
    top_artifacts_q = """
        SELECT a.id FROM artifacts a
        WHERE a.embedding IS NOT NULL
        ORDER BY (
            SELECT COUNT(*) FROM connections c
            WHERE c.source_artifact_id = a.id OR c.target_artifact_id = a.id
        ) DESC
        LIMIT :lim
    """
    from sqlalchemy import text
    result = await db.execute(text(top_artifacts_q), {"lim": max_nodes})
    node_ids = [row[0] for row in result.fetchall()]

    if not node_ids:
        return GraphData(nodes=[], edges=[])

    artifacts = (await db.execute(
        select(Artifact).where(Artifact.id.in_(node_ids))
    )).scalars().all()

    nodes = [
        GraphNode(
            id=str(a.id),
            title=a.title,
            kind=a.kind,
            source=a.source,
            creator=a.creator,
            year=a.year,
            image_url=a.image_url,
        )
        for a in artifacts
    ]

    id_set = set(node_ids)
    conns = (await db.execute(
        select(Connection).where(
            Connection.source_artifact_id.in_(node_ids),
            Connection.target_artifact_id.in_(node_ids),
            Connection.score >= threshold,
        )
    )).scalars().all()

    seen: set[frozenset] = set()
    edges = []
    for c in conns:
        pair = frozenset((c.source_artifact_id, c.target_artifact_id))
        if pair not in seen:
            seen.add(pair)
            edges.append(GraphEdge(
                source=str(c.source_artifact_id),
                target=str(c.target_artifact_id),
                score=c.score,
                dimensions=c.dimensions,
            ))

    return GraphData(nodes=nodes, edges=edges)
