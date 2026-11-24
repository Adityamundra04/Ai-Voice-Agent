"""Add conversation_events table for unified conversation history

Revision ID: 0006
Revises: 0005
Create Date: 2026-11-24
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0006'
down_revision: str | None = '0005'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS conversation_events (
            id SERIAL PRIMARY KEY,
            call_id VARCHAR(36) NOT NULL,
            user_id VARCHAR(36) NOT NULL,
            event_type VARCHAR(30) NOT NULL,
            speaker VARCHAR(20) NOT NULL,
            message TEXT NOT NULL,
            timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
            delivery_status VARCHAR(20) DEFAULT 'pending',
            source VARCHAR(30),
            event_metadata JSON,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
        )
    """)
    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_conversation_events_call_id 
        ON conversation_events (call_id)
    """)
    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_conversation_events_user_id 
        ON conversation_events (user_id)
    """)
    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_conversation_events_timestamp 
        ON conversation_events (timestamp)
    """)
    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_conversation_events_created_at 
        ON conversation_events (created_at)
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS conversation_events;")