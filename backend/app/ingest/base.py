from __future__ import annotations

import abc

from sqlalchemy.ext.asyncio import AsyncSession


class BaseIngestor(abc.ABC):
    def __init__(self, db: AsyncSession):
        self.db = db

    @abc.abstractmethod
    async def ingest(self, query: str) -> int:
        """Ingest artifacts matching query. Returns count of new artifacts."""
        ...
