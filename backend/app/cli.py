"""
CLI management commands.
Usage:
    python -m app.cli seed --source spotify --query "ambient electronic"
    python -m app.cli seed --source openlibrary --query "Borges"
    python -m app.cli embed --batch-size 32
    python -m app.cli reindex
"""
from __future__ import annotations

import asyncio
import logging

import click

from app.db import async_session

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(message)s")
logger = logging.getLogger(__name__)


@click.group()
def cli():
    pass


@cli.command()
@click.option("--source", type=click.Choice(["spotify", "openlibrary", "letterboxd", "bandcamp"]), required=True)
@click.option("--query", required=True, help="Search query for ingestion")
def seed(source: str, query: str):
    """Ingest artifacts from a data source."""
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

    async def _run():
        async with async_session() as db:
            ingestor = ingestors[source](db)
            count = await ingestor.ingest(query)
            click.echo(f"ingested {count} artifacts from {source}")

    asyncio.run(_run())


@cli.command()
@click.option("--batch-size", default=32, help="Number of artifacts to embed per batch")
def embed(batch_size: int):
    """Generate embeddings for all unembedded artifacts."""
    from sqlalchemy import select
    from app.models import Artifact
    from app.services.embeddings import embed_artifact

    async def _run():
        total = 0
        while True:
            async with async_session() as db:
                result = await db.execute(
                    select(Artifact).where(Artifact.embedding.is_(None)).limit(batch_size)
                )
                artifacts = result.scalars().all()

                if not artifacts:
                    break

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
                total += len(artifacts)
                click.echo(f"  embedded {len(artifacts)} artifacts (total: {total})")

        click.echo(f"done — {total} artifacts embedded")

    asyncio.run(_run())


@cli.command()
def reindex():
    """Rebuild all connections based on current embeddings."""
    from app.services.similarity import rebuild_connections

    async def _run():
        async with async_session() as db:
            count = await rebuild_connections(db)
            click.echo(f"rebuilt {count} connections")

    asyncio.run(_run())


@cli.command()
def train_alignment():
    """Train the CLIP→SBERT alignment projection using paired data."""
    import numpy as np
    from sqlalchemy import select
    from app.models import Artifact
    from app.services.embeddings import encode_text, encode_image, train_alignment as _train

    async def _run():
        # collect artifacts that have both descriptions and images
        async with async_session() as db:
            result = await db.execute(
                select(Artifact).where(
                    Artifact.description.isnot(None),
                    Artifact.image_url.isnot(None),
                )
            )
            artifacts = result.scalars().all()

        if len(artifacts) < 50:
            click.echo(f"only {len(artifacts)} artifacts with both text and image — need at least 50")
            return

        click.echo(f"training alignment on {len(artifacts)} paired artifacts")

        # encode text descriptions with SBERT
        from app.services.embeddings import build_artifact_text
        texts = [
            build_artifact_text(a.title, a.creator, a.kind, a.year, a.description, a.meta)
            for a in artifacts
        ]
        text_vecs = encode_text(texts)

        # encode images with CLIP (download images first)
        import httpx
        from PIL import Image
        from io import BytesIO

        clip_vecs = []
        valid_text_vecs = []
        async with httpx.AsyncClient(timeout=10) as client:
            for i, artifact in enumerate(artifacts):
                try:
                    resp = await client.get(artifact.image_url)
                    if resp.status_code != 200:
                        continue
                    img = Image.open(BytesIO(resp.content)).convert("RGB")

                    from app.services.embeddings import _get_clip
                    import torch
                    clip_model, preprocess = _get_clip()
                    img_tensor = preprocess(img).unsqueeze(0)
                    with torch.no_grad():
                        raw = clip_model.encode_image(img_tensor)
                        raw = raw / raw.norm(dim=-1, keepdim=True)
                        clip_vecs.append(raw.squeeze(0).numpy())
                        valid_text_vecs.append(text_vecs[i])
                except Exception:
                    continue

                if (i + 1) % 20 == 0:
                    click.echo(f"  processed {i + 1}/{len(artifacts)} images")

        if len(clip_vecs) < 50:
            click.echo(f"only {len(clip_vecs)} valid pairs — need at least 50")
            return

        clip_arr = np.stack(clip_vecs).astype(np.float32)
        text_arr = np.stack(valid_text_vecs).astype(np.float32)

        _train(text_arr, clip_arr)
        click.echo("alignment training complete")

    asyncio.run(_run())


if __name__ == "__main__":
    cli()
