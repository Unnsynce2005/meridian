"""initial schema

Revision ID: 001
Revises:
Create Date: 2026-03-28
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "artifacts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column("source_id", sa.String(255), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("title", sa.Text, nullable=False),
        sa.Column("creator", sa.Text),
        sa.Column("year", sa.Integer),
        sa.Column("description", sa.Text),
        sa.Column("image_url", sa.Text),
        sa.Column("meta", postgresql.JSONB, server_default="{}"),
        sa.Column("embedding", sa.Column("embedding", sa.LargeBinary)),  # placeholder
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("source", "source_id", name="uq_artifact_source"),
    )

    # pgvector column needs raw SQL
    op.execute("ALTER TABLE artifacts DROP COLUMN IF EXISTS embedding")
    op.execute("ALTER TABLE artifacts ADD COLUMN embedding vector(384)")

    op.create_index(
        "ix_artifact_embedding",
        "artifacts",
        ["embedding"],
        postgresql_using="ivfflat",
        postgresql_with={"lists": 100},
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )

    op.create_table(
        "connections",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("source_artifact_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("artifacts.id"), nullable=False),
        sa.Column("target_artifact_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("artifacts.id"), nullable=False),
        sa.Column("score", sa.Float, nullable=False),
        sa.Column("dimensions", postgresql.JSONB, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("source_artifact_id", "target_artifact_id", name="uq_connection_pair"),
    )

    op.create_table(
        "jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("kind", sa.String(64), nullable=False),
        sa.Column("payload", postgresql.JSONB, server_default="{}"),
        sa.Column("status", sa.String(16), server_default="pending", index=True),
        sa.Column("result", postgresql.JSONB),
        sa.Column("error", sa.Text),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
    )


def downgrade():
    op.drop_table("jobs")
    op.drop_table("connections")
    op.drop_table("artifacts")
    op.execute("DROP EXTENSION IF EXISTS vector")
