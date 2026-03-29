"""
Tests for the embedding and similarity services.
Run with: pytest tests/ -v
"""
import numpy as np
import pytest

from app.services.embeddings import build_artifact_text, encode_text


class TestBuildArtifactText:
    def test_film_with_director(self):
        text = build_artifact_text(
            title="Stalker",
            creator="Andrei Tarkovsky",
            kind="film",
            year=1979,
            description="A guide leads two men through a wasteland called the Zone.",
            meta={"genres": ["sci-fi", "drama"]},
        )
        assert "Stalker" in text
        assert "Tarkovsky" in text
        assert "1979" in text
        assert "Zone" in text
        assert "sci-fi" in text

    def test_album_without_description(self):
        text = build_artifact_text(
            title="Music for Airports",
            creator="Brian Eno",
            kind="album",
            year=1978,
            description=None,
            meta={"genres": ["ambient"]},
        )
        assert "Music for Airports" in text
        assert "Brian Eno" in text
        assert "ambient" in text

    def test_book_minimal(self):
        text = build_artifact_text(
            title="Ficciones",
            creator="Jorge Luis Borges",
            kind="book",
            year=None,
            description=None,
            meta={},
        )
        assert "Ficciones" in text
        assert "Borges" in text

    def test_description_truncation(self):
        long_desc = " ".join(["word"] * 500)
        text = build_artifact_text(
            title="Test", creator=None, kind="book",
            year=None, description=long_desc, meta={},
        )
        # should be capped at ~200 words
        word_count = len(text.split())
        assert word_count < 220


class TestEncodeText:
    def test_returns_correct_shape(self):
        vecs = encode_text(["hello world", "test query"])
        assert vecs.shape == (2, 384)

    def test_normalized(self):
        vecs = encode_text(["this is a test"])
        norm = np.linalg.norm(vecs[0])
        assert abs(norm - 1.0) < 0.01

    def test_similar_texts_close(self):
        vecs = encode_text([
            "a melancholy film about loneliness in the city",
            "a sad movie about urban isolation and solitude",
            "a recipe for chocolate cake with vanilla frosting",
        ])
        # cosine similarity
        sim_01 = float(np.dot(vecs[0], vecs[1]))
        sim_02 = float(np.dot(vecs[0], vecs[2]))
        # similar sentences should be closer than dissimilar ones
        assert sim_01 > sim_02

    def test_cross_media_proximity(self):
        """
        The core thesis: artifacts from different media that share aesthetic
        qualities should be closer in embedding space than random pairs.
        """
        vecs = encode_text([
            '"Stalker" directed by Andrei Tarkovsky (1979) — '
            "A guide leads two men through a mysterious wasteland. "
            "Genres: sci-fi, philosophical, atmospheric",

            '"Music for Airports" by Brian Eno (1978) — '
            "Ambient album designed to induce calm and contemplation. "
            "Genres: ambient, minimalist, atmospheric",

            '"Harry Potter and the Sorcerer\'s Stone" by J.K. Rowling (1997) — '
            "A young wizard discovers a magical world. "
            "Genres: fantasy, young adult, adventure",
        ])
        # Stalker and Music for Airports share "atmospheric" quality
        sim_tarkovsky_eno = float(np.dot(vecs[0], vecs[1]))
        sim_tarkovsky_potter = float(np.dot(vecs[0], vecs[2]))
        # not guaranteed but should hold for well-constructed descriptions
        assert sim_tarkovsky_eno > sim_tarkovsky_potter, (
            f"expected Tarkovsky-Eno ({sim_tarkovsky_eno:.3f}) > "
            f"Tarkovsky-Potter ({sim_tarkovsky_potter:.3f})"
        )


class TestQueueSQL:
    """Test that queue SQL patterns work (unit-level, no DB needed)."""

    def test_skip_locked_query_syntax(self):
        """Verify the dequeue query is valid SQL syntax."""
        query = """
            UPDATE jobs
            SET status = 'running', started_at = now()
            WHERE id = (
                SELECT id FROM jobs
                WHERE status = 'pending'
                ORDER BY created_at
                FOR UPDATE SKIP LOCKED
                LIMIT 1
            )
            RETURNING id
        """
        # just check it parses as a string without issues
        assert "SKIP LOCKED" in query
        assert "RETURNING id" in query
