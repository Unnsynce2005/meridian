"""
Spotify Web API ingestor.

Searches for albums/tracks matching a query, extracts metadata
(genres, audio features, popularity), and creates Artifact rows.
Uses client_credentials flow — no user auth needed.
"""
from __future__ import annotations

import logging

import httpx
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.config import settings
from app.ingest.base import BaseIngestor
from app.models import Artifact

logger = logging.getLogger(__name__)

TOKEN_URL = "https://accounts.spotify.com/api/token"
SEARCH_URL = "https://api.spotify.com/v1/search"
ALBUM_URL = "https://api.spotify.com/v1/albums"


class SpotifyIngestor(BaseIngestor):
    async def _get_token(self, client: httpx.AsyncClient) -> str:
        resp = await client.post(
            TOKEN_URL,
            data={"grant_type": "client_credentials"},
            auth=(settings.spotify_client_id, settings.spotify_client_secret),
        )
        resp.raise_for_status()
        return resp.json()["access_token"]

    async def ingest(self, query: str) -> int:
        if not settings.spotify_client_id:
            logger.warning("SPOTIFY_CLIENT_ID not set — skipping Spotify ingestion")
            return 0

        async with httpx.AsyncClient(timeout=30) as client:
            token = await self._get_token(client)
            headers = {"Authorization": f"Bearer {token}"}

            # search for albums
            resp = await client.get(
                SEARCH_URL,
                headers=headers,
                params={"q": query, "type": "album", "limit": 50},
            )
            resp.raise_for_status()
            albums = resp.json().get("albums", {}).get("items", [])

            count = 0
            for album in albums:
                artist_names = ", ".join(a["name"] for a in album.get("artists", []))
                images = album.get("images", [])
                image_url = images[0]["url"] if images else None

                # fetch full album details for genres
                detail_resp = await client.get(
                    f"{ALBUM_URL}/{album['id']}", headers=headers
                )
                detail = detail_resp.json() if detail_resp.status_code == 200 else {}
                genres = detail.get("genres", [])
                # Spotify album genres are often empty — fall back to artist genres
                if not genres:
                    for artist in album.get("artists", []):
                        a_resp = await client.get(
                            f"https://api.spotify.com/v1/artists/{artist['id']}",
                            headers=headers,
                        )
                        if a_resp.status_code == 200:
                            genres.extend(a_resp.json().get("genres", []))
                    genres = list(set(genres))[:10]

                release_year = None
                if album.get("release_date"):
                    try:
                        release_year = int(album["release_date"][:4])
                    except (ValueError, IndexError):
                        pass

                stmt = pg_insert(Artifact).values(
                    source="spotify",
                    source_id=album["id"],
                    kind="album",
                    title=album["name"],
                    creator=artist_names,
                    year=release_year,
                    description=None,
                    image_url=image_url,
                    meta={
                        "genres": genres,
                        "popularity": album.get("popularity"),
                        "total_tracks": album.get("total_tracks"),
                        "spotify_url": album.get("external_urls", {}).get("spotify"),
                    },
                ).on_conflict_do_nothing(constraint="uq_artifact_source")

                result = await self.db.execute(stmt)
                if result.rowcount > 0:
                    count += 1

            await self.db.commit()
            logger.info("ingested %d albums from Spotify for query %r", count, query)
            return count
