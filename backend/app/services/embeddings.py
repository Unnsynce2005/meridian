"""
Embedding pipeline for cross-media artifact encoding.

Two encoders:
  - SBERT (all-MiniLM-L6-v2) for text: titles, descriptions, metadata blobs
  - CLIP (ViT-B/32) for images: album art, film stills, book covers

These produce vectors in different spaces. A small linear projection aligns
CLIP image embeddings into the SBERT text space so everything is comparable.
The projection is trained on (description_embedding, image_embedding) pairs
from our own data — see `train_alignment()`.

For artifacts with both text and image, the final embedding is a weighted
average: 0.7 * text_emb + 0.3 * aligned_image_emb. Pure text artifacts
just use the text embedding. This weighting is a knob, not a law.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import torch
from sentence_transformers import SentenceTransformer

from app.config import settings

if TYPE_CHECKING:
    from numpy.typing import NDArray

logger = logging.getLogger(__name__)

# lazy singletons — loaded on first use, cached for process lifetime
_sbert: SentenceTransformer | None = None
_clip_model = None
_clip_preprocess = None
_alignment_proj: torch.nn.Linear | None = None

ALIGNMENT_PATH = Path("/app/data/alignment_proj.pt")


def _get_sbert() -> SentenceTransformer:
    global _sbert
    if _sbert is None:
        logger.info("loading SBERT model: %s", settings.sbert_model)
        _sbert = SentenceTransformer(settings.sbert_model)
    return _sbert


def _get_clip():
    global _clip_model, _clip_preprocess
    if _clip_model is None:
        import open_clip
        logger.info("loading CLIP model: %s", settings.clip_model)
        _clip_model, _, _clip_preprocess = open_clip.create_model_and_transforms(
            "ViT-B-32", pretrained="laion2b_s34b_b79k"
        )
        _clip_model.eval()
    return _clip_model, _clip_preprocess


def _get_alignment() -> torch.nn.Linear | None:
    """Load the trained linear projection that maps CLIP → SBERT space."""
    global _alignment_proj
    if _alignment_proj is not None:
        return _alignment_proj
    if not ALIGNMENT_PATH.exists():
        return None
    _alignment_proj = torch.nn.Linear(512, settings.embedding_dim, bias=True)
    _alignment_proj.load_state_dict(torch.load(ALIGNMENT_PATH, map_location="cpu"))
    _alignment_proj.eval()
    return _alignment_proj


def encode_text(texts: list[str]) -> NDArray[np.float32]:
    """Encode text strings into SBERT embedding space. Returns (N, 384)."""
    model = _get_sbert()
    vecs = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return np.asarray(vecs, dtype=np.float32)


def encode_image(image) -> NDArray[np.float32]:
    """
    Encode a PIL Image into the aligned embedding space.
    If no alignment projection is trained yet, falls back to raw CLIP
    truncated/padded to SBERT dim (lossy but functional for bootstrapping).
    """
    clip_model, preprocess = _get_clip()
    img_tensor = preprocess(image).unsqueeze(0)

    with torch.no_grad():
        raw = clip_model.encode_image(img_tensor)
        raw = raw / raw.norm(dim=-1, keepdim=True)  # L2 normalize
        raw = raw.squeeze(0)

    proj = _get_alignment()
    if proj is not None:
        with torch.no_grad():
            aligned = proj(raw)
            aligned = aligned / aligned.norm()
        return aligned.numpy().astype(np.float32)

    # fallback: pad or truncate to target dim
    raw_np = raw.numpy().astype(np.float32)
    target = settings.embedding_dim
    if raw_np.shape[0] >= target:
        return raw_np[:target]
    return np.pad(raw_np, (0, target - raw_np.shape[0]))


def build_artifact_text(
    title: str,
    creator: str | None,
    kind: str,
    year: int | None,
    description: str | None,
    meta: dict,
) -> str:
    """
    Compose the text blob we feed into SBERT. The phrasing matters —
    SBERT is trained on natural sentences, not keyword soup.
    """
    parts = []

    if kind == "film":
        directed_by = f", directed by {creator}" if creator else ""
        parts.append(f'"{title}"{directed_by} ({year or "unknown year"})')
    elif kind in ("album", "track"):
        by = f" by {creator}" if creator else ""
        parts.append(f'"{title}"{by} ({year or ""})')
    elif kind == "book":
        by = f" by {creator}" if creator else ""
        parts.append(f'"{title}"{by}')
    else:
        parts.append(title)

    if description:
        # cap at ~200 words — SBERT performance degrades on long text
        words = description.split()
        parts.append(" ".join(words[:200]))

    # sprinkle in genre/tag info from meta if present
    genres = meta.get("genres") or meta.get("tags") or []
    if genres:
        parts.append(f"Genres: {', '.join(genres[:8])}")

    return " — ".join(parts)


def embed_artifact(
    title: str,
    creator: str | None,
    kind: str,
    year: int | None,
    description: str | None,
    meta: dict,
    image=None,  # PIL Image or None
) -> NDArray[np.float32]:
    """
    Produce the final embedding for an artifact.
    Fuses text and image when both are available.
    """
    text = build_artifact_text(title, creator, kind, year, description, meta)
    text_vec = encode_text([text])[0]

    if image is not None:
        img_vec = encode_image(image)
        # weighted fusion
        fused = 0.7 * text_vec + 0.3 * img_vec
        fused = fused / np.linalg.norm(fused)  # re-normalize
        return fused

    return text_vec


def train_alignment(
    text_embeddings: NDArray[np.float32],
    clip_embeddings: NDArray[np.float32],
    epochs: int = 200,
    lr: float = 1e-3,
) -> None:
    """
    Train the linear projection from CLIP space (512d) → SBERT space (384d).
    Minimizes MSE between projected CLIP embeddings and SBERT text embeddings
    for the same artifacts. Needs at least ~100 paired examples to be useful.
    """
    assert text_embeddings.shape[0] == clip_embeddings.shape[0]
    n = text_embeddings.shape[0]
    if n < 50:
        logger.warning("only %d pairs — alignment will be noisy", n)

    text_t = torch.from_numpy(text_embeddings)
    clip_t = torch.from_numpy(clip_embeddings)

    proj = torch.nn.Linear(512, settings.embedding_dim, bias=True)
    optimizer = torch.optim.Adam(proj.parameters(), lr=lr)
    loss_fn = torch.nn.MSELoss()

    proj.train()
    for epoch in range(epochs):
        pred = proj(clip_t)
        loss = loss_fn(pred, text_t)
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()

        if epoch % 50 == 0:
            logger.info("alignment epoch %d/%d — loss: %.6f", epoch, epochs, loss.item())

    ALIGNMENT_PATH.parent.mkdir(parents=True, exist_ok=True)
    torch.save(proj.state_dict(), ALIGNMENT_PATH)
    logger.info("saved alignment projection to %s", ALIGNMENT_PATH)

    # reload into cache
    global _alignment_proj
    _alignment_proj = proj.eval()
