"""
Letterboxd scraper. No official API exists, so we parse the search page.
This is brittle by nature — if Letterboxd changes their HTML, this breaks.
That's fine; scrapers are maintenance items, not architectural pillars.
"""
from __future__ import annotations

import logging
import re

import httpx
from bs4 import BeautifulSoup
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.ingest.base import BaseIngestor
from app.models import Artifact

logger = logging.getLogger(__name__)

BASE = "https://letterboxd.com"
SEARCH_URL = f"{BASE}/search/films"


class LetterboxdIngestor(BaseIngestor):
    async def ingest(self, query: str) -> int:
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                          "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0",
        }

        async with httpx.AsyncClient(timeout=30, follow_redirects=True, headers=headers) as client:
            resp = await client.get(SEARCH_URL, params={"q": query})
            if resp.status_code != 200:
                logger.warning("letterboxd search returned %d", resp.status_code)
                return 0

            soup = BeautifulSoup(resp.text, "html.parser")
            results = soup.select("ul.results li.search-result")

            count = 0
            for item in results[:30]:
                link_el = item.select_one("a.search-result-film-link, span.film-title-wrapper a")
                if not link_el:
                    continue

                href = link_el.get("href", "")
                film_slug = href.strip("/").split("/")[-1] if href else None
                if not film_slug:
                    continue

                # fetch the film page for full details
                film_resp = await client.get(f"{BASE}/film/{film_slug}/")
                if film_resp.status_code != 200:
                    continue

                film_soup = BeautifulSoup(film_resp.text, "html.parser")

                title_el = film_soup.select_one("h1.headline-1")
                title = title_el.get_text(strip=True) if title_el else film_slug.replace("-", " ").title()

                year = None
                year_el = film_soup.select_one("small.number a, div.releaseyear a")
                if year_el:
                    try:
                        year = int(year_el.get_text(strip=True))
                    except ValueError:
                        pass

                director = None
                dir_el = film_soup.select_one("span.directorlist a, a.contributor")
                if dir_el:
                    director = dir_el.get_text(strip=True)

                # description from meta tag
                desc_meta = film_soup.select_one('meta[name="description"]')
                description = desc_meta["content"] if desc_meta and desc_meta.get("content") else None

                # poster image
                poster = film_soup.select_one('div.film-poster img, img.image')
                image_url = poster.get("src") if poster else None

                # genres from the page
                genre_els = film_soup.select("div.text-sluglist a.text-slug")
                genres = [g.get_text(strip=True) for g in genre_els][:8]

                stmt = pg_insert(Artifact).values(
                    source="letterboxd",
                    source_id=film_slug,
                    kind="film",
                    title=title,
                    creator=director,
                    year=year,
                    description=description,
                    image_url=image_url,
                    meta={"genres": genres, "url": f"{BASE}/film/{film_slug}/"},
                ).on_conflict_do_nothing(constraint="uq_artifact_source")

                result = await self.db.execute(stmt)
                if result.rowcount > 0:
                    count += 1

            await self.db.commit()
            logger.info("scraped %d films from Letterboxd for query %r", count, query)
            return count
