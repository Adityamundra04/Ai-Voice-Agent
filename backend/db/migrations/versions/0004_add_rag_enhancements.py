"""Add RAG enhancements: pgvector embeddings, page metadata, content hash, duplicate detection

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-20
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# pgvector Vector type for embeddings (384 dimensions for all-MiniLM-L6-v2)
try:
    from pgvector.sqlalchemy import Vector
except ImportError:
    # Fallback if pgvector not available (should not happen in our environment)
    from sqlalchemy.dialects.postgresql import ARRAY
    Vector = ARRAY

revision: str = '0004'
down_revision: str | None = '0003'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Enable pgvector extension
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # Add columns to kb_chunks using raw SQL to avoid Vector type compilation issues in batch mode
    op.execute("ALTER TABLE kb_chunks ADD COLUMN IF NOT EXISTS embedding vector(384)")
    op.execute("ALTER TABLE kb_chunks ADD COLUMN IF NOT EXISTS page_number integer")
    op.execute("ALTER TABLE kb_chunks ADD COLUMN IF NOT EXISTS page_end integer")
    op.execute("ALTER TABLE kb_chunks ADD COLUMN IF NOT EXISTS content_hash varchar(64)")

    # Add content_hash to kb_documents for duplicate detection
    op.execute("ALTER TABLE kb_documents ADD COLUMN IF NOT EXISTS content_hash varchar(64)")

    # Create indexes for better query performance
    op.execute("CREATE INDEX IF NOT EXISTS ix_kb_chunks_embedding ON kb_chunks USING ivfflat (embedding vector_cosine_ops)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_kb_chunks_page ON kb_chunks (page_number)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_kb_chunks_content_hash ON kb_chunks (content_hash)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_kb_documents_content_hash ON kb_documents (content_hash)")

    # Create unique constraint on kb_documents.content_hash for duplicate detection
    # (per user_id to allow same content for different users)
    op.execute("""
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_constraint
                WHERE conname = 'uq_kb_documents_user_content_hash'
                AND conrelid = 'kb_documents'::regclass
            ) THEN
                ALTER TABLE kb_documents ADD CONSTRAINT uq_kb_documents_user_content_hash UNIQUE (user_id, content_hash);
            END IF;
        END $$;
    """)

    # Note: Embedding column uses pgvector vector(384) for all-MiniLM-L6-v2.
    # HNSW index can be created after data is loaded:
    # CREATE INDEX ix_kb_chunks_embedding_hnsw ON kb_chunks USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);


def downgrade() -> None:
    # Drop constraints and indexes
    op.execute("DROP INDEX IF EXISTS ix_kb_documents_content_hash")
    op.execute("DROP INDEX IF EXISTS ix_kb_chunks_content_hash")
    op.execute("DROP INDEX IF EXISTS ix_kb_chunks_page")
    op.execute("DROP INDEX IF EXISTS ix_kb_chunks_embedding")
    op.execute("DROP INDEX IF EXISTS ix_kb_chunks_embedding_hnsw")
    op.execute("ALTER TABLE kb_documents DROP CONSTRAINT IF EXISTS uq_kb_documents_user_content_hash")

    # Drop columns from kb_chunks
    op.execute("ALTER TABLE kb_chunks DROP COLUMN IF EXISTS content_hash")
    op.execute("ALTER TABLE kb_chunks DROP COLUMN IF EXISTS page_end")
    op.execute("ALTER TABLE kb_chunks DROP COLUMN IF EXISTS page_number")
    op.execute("ALTER TABLE kb_chunks DROP COLUMN IF EXISTS embedding")

    # Drop column from kb_documents
    op.execute("ALTER TABLE kb_documents DROP COLUMN IF EXISTS content_hash")

    # Note: pgvector extension is NOT dropped as it may be used by other schemas