"""add quote mentions

Revision ID: 0002_quote_mentions
Revises: 0001_initial_schema
Create Date: 2026-07-05 12:00:00.000000
"""

from __future__ import annotations

from alembic import op

revision = "0002_quote_mentions"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE quote_mentions (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            video_id UUID NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
            chunk_id UUID NOT NULL REFERENCES transcript_chunks(id) ON DELETE CASCADE,
            quote_text TEXT NOT NULL,
            start_seconds DOUBLE PRECISION NOT NULL,
            end_seconds DOUBLE PRECISION NOT NULL,
            confidence DOUBLE PRECISION NOT NULL DEFAULT 0.75,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        CREATE INDEX ix_quote_mentions_video_time ON quote_mentions(video_id, start_seconds);
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS quote_mentions CASCADE;")
