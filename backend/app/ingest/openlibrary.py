"""
OpenLibrary ingestor. Their API is free, no auth needed.
Searches for books and extracts metadata, descriptions, cover URLs.
"""
from __future__ import annotations

import logging

import httpx
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.ingest.base import BaseIngestor
from app.models import Artifact

logger = logging.getLogger(__name__)

SEARCH_URL = "https://openlibrary.org/search.json"
WORKS_URL = "https://openlibrary.org"
COVER_URL = "https://covers.openlibrary.org/b/olid"


class OpenLibraryIngestor(BaseIngestor):
    async def ingest(self, query: str) -> int:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(SEARCH_URL, params={"q": query, "limit": 50, "language": "eng"})
            resp.raise_for_status()
            docs = resp.json().get("docs", [])

            count = 0
            for doc in docs:
                work_key = doc.get("key", "")  # e.g. "/works/OL12345W"
                if not work_key:
                    continue

                title = doc.get("title", "")
                authors = ", ".join(doc.get("author_name", [])[:3])
                year = doc.get("first_publish_year")
                subjects = doc.get("subject", [])[:10]

                # try to get description from works API
                description = None
                try:
                    work_resp = await client.get(f"{WORKS_URL}{work_key}.json")
                    if work_resp.status_code == 200:
                        work_data = work_resp.json()
                        desc = work_data.get("description")
                        if isinstance(desc, dict):
                            description = desc.get("value")
                        elif isinstance(desc, str):
                            description = desc
                except Exception:
                    pass  # description is nice-to-have, not essential

                # cover image
                cover_olid = doc.get("cover_edition_key")
                image_url = f"{COVER_URL}/{cover_olid}-M.jpg" if cover_olid else None

                stmt = pg_insert(Artifact).values(
                    source="openlibrary",
                    source_id=work_key,
                    kind="book",
                    title=title,
                    creator=authors or None,
                    year=year,
                    description=description,
                    image_url=image_url,
                    meta={
                        "subjects": subjects,
                        "edition_count": doc.get("edition_count"),
                        "has_fulltext": doc.get("has_fulltext", False),
                    },
                ).on_conflict_do_nothing(constraint="uq_artifact_source")

                result = await self.db.execute(stmt)
                if result.rowcount > 0:
                    count += 1

            await self.db.commit()
            logger.info("ingested %d books from OpenLibrary for query %r", count, query)
            return count
