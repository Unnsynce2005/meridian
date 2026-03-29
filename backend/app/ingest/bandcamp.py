"""
Bandcamp tag/search scraper. No official API.
Scrapes the tag discovery pages for albums matching a genre/tag query.
"""
from __future__ import annotations

import logging

import httpx
from bs4 import BeautifulSoup
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.ingest.base import BaseIngestor
from app.models import Artifact

logger = logging.getLogger(__name__)

TAG_URL = "https://bandcamp.com/tag"
SEARCH_URL = "https://bandcamp.com/search"


class BandcampIngestor(BaseIngestor):
    async def ingest(self, query: str) -> int:
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                          "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0",
        }

        async with httpx.AsyncClient(timeout=30, follow_redirects=True, headers=headers) as client:
            # try search first
            resp = await client.get(SEARCH_URL, params={"q": query, "item_type": "a"})
            if resp.status_code != 200:
                logger.warning("bandcamp search returned %d", resp.status_code)
                return 0

            soup = BeautifulSoup(resp.text, "html.parser")
            results = soup.select("li.searchresult.album")

            count = 0
            for item in results[:30]:
                heading = item.select_one("div.heading a")
                if not heading:
                    continue

                album_url = heading.get("href", "").split("?")[0]
                title = heading.get_text(strip=True)

                subhead = item.select_one("div.subhead")
                creator = subhead.get_text(strip=True).replace("by ", "") if subhead else None

                art_el = item.select_one("div.art img")
                image_url = art_el.get("src") if art_el else None

                # extract a stable ID from the URL
                source_id = album_url.rstrip("/").replace("https://", "").replace("http://", "")
                if not source_id:
                    continue

                # try to get more detail from the album page
                tags = []
                year = None
                description = None
                try:
                    album_resp = await client.get(album_url)
                    if album_resp.status_code == 200:
                        album_soup = BeautifulSoup(album_resp.text, "html.parser")

                        tag_els = album_soup.select("a.tag")
                        tags = [t.get_text(strip=True) for t in tag_els][:10]

                        # release date
                        date_el = album_soup.select_one("div.tralbumData.tralbum-credits")
                        if date_el:
                            text = date_el.get_text()
                            import re
                            year_match = re.search(r"(\d{4})", text)
                            if year_match:
                                year = int(year_match.group(1))

                        # description / about
                        about = album_soup.select_one("div.tralbumData.tralbum-about")
                        if about:
                            description = about.get_text(strip=True)[:500]
                except Exception:
                    pass  # detail fetch is best-effort

                stmt = pg_insert(Artifact).values(
                    source="bandcamp",
                    source_id=source_id,
                    kind="album",
                    title=title,
                    creator=creator,
                    year=year,
                    description=description,
                    image_url=image_url,
                    meta={"tags": tags, "url": album_url},
                ).on_conflict_do_nothing(constraint="uq_artifact_source")

                result = await self.db.execute(stmt)
                if result.rowcount > 0:
                    count += 1

            await self.db.commit()
            logger.info("scraped %d albums from Bandcamp for query %r", count, query)
            return count
