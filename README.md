# Meridian

Cross-media cultural discovery engine. Finds hidden connections between films, music, books, and visual art through vector similarity in a shared embedding space.

## Architecture

```
                    ┌─────────────┐
                    │   React +   │
                    │   D3 Force  │◄──── WebSocket (job status)
                    │   Graph     │
                    └──────┬──────┘
                           │ REST
                    ┌──────▼──────┐
                    │   FastAPI   │
                    │   Gateway   │
                    └──────┬──────┘
                           │
              ┌────────────┼────────────┐
              │            │            │
       ┌──────▼──────┐ ┌──▼───┐ ┌──────▼──────┐
       │  pgvector    │ │ Job  │ │  Embedding  │
       │  Similarity  │ │Queue │ │  Pipeline   │
       │  Search      │ │(pg)  │ │ (SBERT +    │
       └──────────────┘ └──┬───┘ │  CLIP)      │
                           │     └─────────────┘
                    ┌──────▼──────┐
                    │  Ingestors  │
                    │ ┌─────────┐ │
                    │ │Spotify  │ │
                    │ │Lboxd    │ │
                    │ │OpenLib  │ │
                    │ │Bandcamp │ │
                    │ └─────────┘ │
                    └─────────────┘
```

## What this actually does

1. **Ingests** cultural artifacts from Spotify, Letterboxd, OpenLibrary, and Bandcamp via scrapers/APIs
2. **Embeds** each artifact into a shared 384-dim vector space using sentence-transformers (text) and CLIP (images), with a learned alignment layer
3. **Stores** embeddings in PostgreSQL + pgvector for fast cosine similarity queries
4. **Builds** a weighted graph of connections — edges are similarity scores above a threshold, annotated with the dimensions that drove the match
5. **Serves** the graph via API + WebSocket, rendered as an interactive D3 force layout

The interesting engineering problem: a Tarkovsky film and a Brian Eno album have no shared metadata, but both occupy similar regions in the embedding space along dimensions like "texture," "temporal pacing," and "atmospheric density." The system surfaces these connections without anyone hand-labeling them.

## Stack

- **Backend**: Python 3.11, FastAPI, SQLAlchemy 2.0, asyncpg
- **Database**: PostgreSQL 16 + pgvector 0.6
- **ML**: sentence-transformers (all-MiniLM-L6-v2), CLIP (ViT-B/32)
- **Queue**: PostgreSQL-backed job queue (no Redis/Celery dependency)
- **Frontend**: React 18, D3.js v7, Vite
- **Infra**: Docker Compose, GitHub Actions CI

## Quick start

```bash
cp .env.example .env
# add your Spotify client_id/secret to .env

docker compose up --build

# seed with some data
docker compose exec backend python -m app.cli seed --source spotify --query "ambient electronic"
docker compose exec backend python -m app.cli seed --source openlibrary --query "Borges"

# generate embeddings for everything unseeded
docker compose exec backend python -m app.cli embed --batch-size 32
```

Frontend at `localhost:5173`, API docs at `localhost:8000/docs`.

## Data model

```sql
-- core entity
artifacts (
    id          uuid PRIMARY KEY,
    source      text NOT NULL,       -- 'spotify', 'letterboxd', 'openlibrary', 'bandcamp'
    source_id   text NOT NULL,       -- external ID
    kind        text NOT NULL,       -- 'film', 'album', 'track', 'book', 'artist'
    title       text NOT NULL,
    creator     text,
    year        int,
    meta        jsonb DEFAULT '{}',  -- source-specific fields
    embedding   vector(384),         -- shared embedding space
    created_at  timestamptz DEFAULT now(),
    UNIQUE(source, source_id)
)

-- precomputed edges
connections (
    id          uuid PRIMARY KEY,
    source_id   uuid REFERENCES artifacts(id),
    target_id   uuid REFERENCES artifacts(id),
    score       float NOT NULL,      -- cosine similarity
    dimensions  jsonb DEFAULT '{}',  -- which embedding dims drove the match
    UNIQUE(source_id, target_id)
)

-- background job tracking
jobs (
    id          uuid PRIMARY KEY,
    kind        text NOT NULL,
    payload     jsonb DEFAULT '{}',
    status      text DEFAULT 'pending',  -- pending -> running -> done | failed
    result      jsonb,
    error       text,
    created_at  timestamptz DEFAULT now(),
    started_at  timestamptz,
    finished_at timestamptz
)
```

## Project structure

```
backend/
  app/
    main.py          # FastAPI app, CORS, lifespan
    config.py        # pydantic-settings, env vars
    db.py            # async engine, session factory
    models.py        # SQLAlchemy ORM models
    schemas.py       # request/response schemas
    cli.py           # management commands (seed, embed, reindex)
    api/
      artifacts.py   # CRUD + search endpoints
      graph.py       # graph query endpoints
      ws.py          # WebSocket for job status
    services/
      embeddings.py  # SBERT + CLIP encoding pipeline
      similarity.py  # pgvector queries, connection builder
      graph.py       # graph traversal, subgraph extraction
    workers/
      queue.py       # pg-backed job queue implementation
      runner.py      # worker loop, picks and executes jobs
    ingest/
      base.py        # abstract ingestor interface
      spotify.py     # Spotify Web API client
      letterboxd.py  # Letterboxd scraper (no official API)
      openlibrary.py # OpenLibrary API client
      bandcamp.py    # Bandcamp tag/search scraper
  tests/
    conftest.py
    test_embeddings.py
    test_similarity.py
    test_api.py
  alembic/           # migrations
  Dockerfile
  requirements.txt

frontend/
  src/
    App.jsx
    components/
      ForceGraph.jsx     # D3 force-directed layout
      SearchPanel.jsx    # artifact search + taste input
      ArtifactDetail.jsx # side panel with connections
      Onboarding.jsx     # initial taste profile setup
    hooks/
      useGraph.js        # graph state management
      useSocket.js       # WebSocket connection
    lib/
      api.js             # fetch wrapper
  Dockerfile
  vite.config.js
```

## Design decisions worth discussing

**Why pgvector instead of Pinecone/Weaviate?** At this scale (< 100K vectors), pgvector is fast enough and eliminates an entire infrastructure dependency. The artifacts and their embeddings live in the same database, so JOIN queries between metadata and vector similarity are trivial. A dedicated vector DB only makes sense past ~1M vectors.

**Why a pg-backed job queue instead of Celery + Redis?** Same reasoning. The queue is ~80 lines of SQL + Python. It uses `SELECT ... FOR UPDATE SKIP LOCKED` for safe concurrent job pickup. Adding Redis + Celery would triple the infrastructure complexity for a queue that processes maybe 50 jobs/hour.

**Why sentence-transformers instead of OpenAI embeddings?** Cost and control. Running MiniLM locally costs nothing and the 384-dim output is plenty for this use case. More importantly, if the alignment between text and image embeddings needs tuning, I need access to the model weights. Can't fine-tune an API.

**Cross-modal alignment**: Text embeddings (SBERT) and image embeddings (CLIP) live in different vector spaces. The naive approach is to just use CLIP for everything, but CLIP's text encoder is worse than SBERT for capturing nuanced descriptions. Instead, I train a small linear projection (384→512→384) on paired data to align SBERT outputs into CLIP-compatible space. The training data is (text description, image) pairs from the ingested artifacts.

## Environment variables

See `.env.example`. Required:
- `DATABASE_URL` — postgres connection string
- `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET` — for Spotify API
- Optional: `SBERT_MODEL` (default: `all-MiniLM-L6-v2`), `CLIP_MODEL` (default: `ViT-B/32`)

## License

MIT
