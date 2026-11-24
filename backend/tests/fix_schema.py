import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.db.base import get_sessionmaker
from sqlalchemy import text

async def fix_schema():
    sm = get_sessionmaker()
    async with sm() as db:
        # Enable pgvector extension first - must be committed before ALTER TABLE
        await db.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await db.commit()
        print('Enabled pgvector extension')

        # Check current column type
        result = await db.execute(text("""
            SELECT data_type FROM information_schema.columns 
            WHERE table_name='kb_chunks' AND column_name='embedding'
        """))
        row = result.fetchone()
        print(f'Current embedding column type: {row[0] if row else "NOT FOUND"}')

        # Alter column to vector(384)
        await db.execute(text("ALTER TABLE kb_chunks ALTER COLUMN embedding TYPE vector(384) USING embedding::vector(384)"))
        await db.commit()
        print('Altered embedding column to vector(384)')

        # Add file_path and status columns if not exist
        await db.execute(text("ALTER TABLE kb_documents ADD COLUMN IF NOT EXISTS file_path varchar(500)"))
        await db.execute(text("ALTER TABLE kb_documents ADD COLUMN IF NOT EXISTS status varchar(20) DEFAULT 'processing' NOT NULL"))
        await db.commit()
        print('Added file_path and status columns')

        # Verify
        result = await db.execute(text("""
            SELECT data_type FROM information_schema.columns 
            WHERE table_name='kb_chunks' AND column_name='embedding'
        """))
        row = result.fetchone()
        print(f'Updated embedding column type: {row[0] if row else "NOT FOUND"}')

asyncio.run(fix_schema())
