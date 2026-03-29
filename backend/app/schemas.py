from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


# -- Artifacts --

class ArtifactBase(BaseModel):
    source: str
    source_id: str
    kind: str
    title: str
    creator: str | None = None
    year: int | None = None
    description: str | None = None
    image_url: str | None = None
    meta: dict = {}


class ArtifactCreate(ArtifactBase):
    pass


class ArtifactOut(ArtifactBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    has_embedding: bool
    created_at: datetime


class ArtifactWithConnections(ArtifactOut):
    connections: list[ConnectionOut] = []


# -- Connections --

class ConnectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    target: ArtifactOut
    score: float
    dimensions: dict


# -- Graph --

class GraphNode(BaseModel):
    id: str
    title: str
    kind: str
    source: str
    creator: str | None
    year: int | None
    image_url: str | None


class GraphEdge(BaseModel):
    source: str
    target: str
    score: float
    dimensions: dict


class GraphData(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]


# -- Search --

class SearchRequest(BaseModel):
    query: str
    kinds: list[str] | None = None  # filter by artifact type
    limit: int = 20


class SimilarityRequest(BaseModel):
    artifact_id: uuid.UUID
    limit: int = 10


# -- Jobs --

class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: str
    status: str
    payload: dict
    result: dict | None
    error: str | None
    created_at: datetime
    finished_at: datetime | None


class JobCreate(BaseModel):
    kind: str
    payload: dict = {}


# -- Taste Profile --

class TasteInput(BaseModel):
    """User submits a few favorite things to bootstrap their profile."""
    items: list[str]  # free-text: "Stalker by Tarkovsky", "Kid A by Radiohead", etc.
