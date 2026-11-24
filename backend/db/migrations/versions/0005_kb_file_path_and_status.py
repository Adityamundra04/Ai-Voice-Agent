"""Add file_path and status columns to kb_documents

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-23
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0005'
down_revision: str | None = '0004'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Add file_path column to kb_documents
    op.execute("ALTER TABLE kb_documents ADD COLUMN IF NOT EXISTS file_path varchar(500)")

    # Add status column to kb_documents
    op.execute("ALTER TABLE kb_documents ADD COLUMN IF NOT EXISTS status varchar(20) DEFAULT 'processing' NOT NULL")


def downgrade() -> None:
    # Drop columns from kb_documents
    op.execute("ALTER TABLE kb_documents DROP COLUMN IF EXISTS file_path")
    op.execute("ALTER TABLE kb_documents DROP COLUMN IF EXISTS status")