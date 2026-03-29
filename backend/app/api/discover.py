"""
AI-powered cross-media discovery using Claude.
Three endpoints:
  - /discover         — search for cross-media connections
  - /discover/homepage — daily picks + cultural news for the landing page
  - /discover/quote    — random real quote for search placeholder
"""
from __future__ import annotations

import json
import logging
import random

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.config import settings

router = APIRouter(prefix="/discover", tags=["discover"])
logger = logging.getLogger(__name__)

CLAUDE_URL = "https://api.anthropic.com/v1/messages"


async def _ask_claude(prompt: str, max_tokens: int = 3000) -> str:
    if not settings.anthropic_api_key:
        raise HTTPException(500, "ANTHROPIC_API_KEY not configured")

    async with httpx.AsyncClient(timeout=120) as client:
        resp = await client.post(
            CLAUDE_URL,
            headers={
                "Content-Type": "application/json",
                "x-api-key": settings.anthropic_api_key,
                "anthropic-version": "2023-06-01",
            },
            json={
                "model": "claude-sonnet-4-20250514",
                "max_tokens": max_tokens,
                "messages": [{"role": "user", "content": prompt}],
            },
        )
        resp.raise_for_status()
        data = resp.json()
        text = ""
        for block in data.get("content", []):
            if block.get("type") == "text":
                text += block["text"]
        text = text.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1]
            if text.endswith("```"):
                text = text[:-3]
            text = text.strip()
        return text


# ── Quote endpoint ──────────────────────────────────────────────

class QuoteResponse(BaseModel):
    text: str
    author: str
    source: str | None = None


@router.get("/quote", response_model=QuoteResponse)
async def get_quote():
    prompt = """Give me ONE real, verified quote about art, culture, music, film, literature, or creative discovery. 
It should be either humorous, witty, or genuinely inspiring — the kind of thing a well-read person would appreciate.
It MUST be a real quote from a real person. Do not invent or paraphrase.
Pick something unexpected — avoid the most overused quotes (no "Art is not what you see" etc).

Respond ONLY with this JSON, nothing else:
{"text": "the quote text", "author": "who said it", "source": "book/interview/speech or null"}"""

    try:
        raw = await _ask_claude(prompt, max_tokens=200)
        parsed = json.loads(raw)
        return QuoteResponse(**parsed)
    except Exception as e:
        logger.exception("quote generation failed")
        return QuoteResponse(
            text="The only way to do great work is to love what you do.",
            author="Steve Jobs",
            source=None,
        )


# ── Homepage endpoint ───────────────────────────────────────────

class HomepageItem(BaseModel):
    title: str
    creator: str | None = None
    year: str | None = None
    kind: str
    blurb: str  # 1-2 sentence hook


class NewsItem(BaseModel):
    headline: str
    summary: str
    category: str  # film, music, literature, art


class HomepageResponse(BaseModel):
    picks: list[HomepageItem]
    news: list[NewsItem]


@router.get("/homepage", response_model=HomepageResponse)
async def get_homepage():
    prompt = """Generate content for a cultural discovery homepage. Today's date context: early 2026.

Create TWO sections:

1. "picks" — 8 curated recommendations across different media. These should feel like a thoughtful editor's picks, not algorithmic. Mix well-known and obscure. Include at least one from each: film, album, book, and one wildcard (photography series, art installation, podcast episode, etc). Each needs a 1-sentence hook that makes someone want to explore it.

2. "news" — 4 recent cultural news items or developments in arts & culture (film festivals, album releases, book prizes, exhibitions, cultural debates). These should feel current and real for early 2026. Categories: film, music, literature, art.

Respond ONLY with this JSON:
{
  "picks": [
    {"title": "name", "creator": "who", "year": "when", "kind": "film/album/book/artist/photography/artwork", "blurb": "1 sentence hook"}
  ],
  "news": [
    {"headline": "short headline", "summary": "2-3 sentence summary", "category": "film/music/literature/art"}
  ]
}"""

    try:
        raw = await _ask_claude(prompt, max_tokens=2000)
        parsed = json.loads(raw)
        return HomepageResponse(
            picks=[HomepageItem(**p) for p in parsed.get("picks", [])],
            news=[NewsItem(**n) for n in parsed.get("news", [])],
        )
    except Exception as e:
        logger.exception("homepage generation failed")
        raise HTTPException(502, "Failed to generate homepage content")


# ── Discover endpoint ───────────────────────────────────────────

class DiscoverRequest(BaseModel):
    query: str


class CulturalItem(BaseModel):
    title: str
    creator: str | None = None
    year: int | str | None = None
    kind: str
    description: str
    why: str


class DiscoverResponse(BaseModel):
    query: str
    subject: dict
    items: list[CulturalItem]


@router.post("", response_model=DiscoverResponse)
async def discover(req: DiscoverRequest):
    prompt = f"""You are a cultural discovery engine. The user is searching for: "{req.query}"

First, identify what this is (a film, director, musician, book, concept, etc.) and provide a brief description.

Then find 12-18 culturally connected items across DIFFERENT media types. The connections should be deep and non-obvious — not just "same genre" but aesthetic, thematic, philosophical, or historical connections.

You MUST include items from at least 4 of these categories:
- film (movies, documentaries)
- album or track (music)
- book (novels, poetry, essays)
- artist (visual artists, photographers)
- photography (specific photo series or works)
- artwork (paintings, installations)

For each item, explain WHY it's connected in one sentence.

Respond ONLY with this JSON structure, no other text:
{{
  "subject": {{
    "title": "name of what was searched",
    "kind": "film/director/musician/etc",
    "description": "2-3 sentence description",
    "era": "time period",
    "tags": ["tag1", "tag2", "tag3"]
  }},
  "items": [
    {{
      "title": "item name",
      "creator": "creator name or null",
      "year": "year or decade",
      "kind": "film/album/track/book/artist/photography/artwork",
      "description": "1-2 sentence description of the item itself",
      "why": "1 sentence explaining the connection to the search query"
    }}
  ]
}}"""

    try:
        raw = await _ask_claude(prompt)
        parsed = json.loads(raw)
        return DiscoverResponse(
            query=req.query,
            subject=parsed.get("subject", {}),
            items=[CulturalItem(**item) for item in parsed.get("items", [])],
        )
    except httpx.HTTPStatusError as e:
        logger.error("Claude API error: %s", e.response.text)
        raise HTTPException(502, f"Claude API error: {e.response.status_code}")
    except json.JSONDecodeError:
        logger.error("Failed to parse Claude response")
        raise HTTPException(502, "Failed to parse AI response")
    except Exception as e:
        logger.exception("Discovery failed")
        raise HTTPException(500, str(e))
