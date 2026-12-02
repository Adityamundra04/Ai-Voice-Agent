import asyncio
import sys
sys.path.insert(0, 'C:/Users/mundr/OneDrive/Documents/ai-voice-agent')

from backend.db.base import get_sessionmaker

async def check():
    sm = get_sessionmaker()
    if sm:
        async with sm() as db:
            from sqlalchemy import text
            result = await db.execute(text("SELECT id, filename, status, chunks FROM kb_documents WHERE filename = 'test.txt'"))
            rows = result.fetchall()
            for row in rows:
                print('doc_id:', row[0], 'filename:', row[1], 'status:', row[2], 'chunks:', row[3])
            
            for row in [row for row in result.fetchall()]:
                result2 = await db.execute(text("SELECT COUNT(*) FROM kb_chunks WHERE document_id = :doc_id"), {"doc_id": row[0]})
                count = result2.scalar()
                print('Chunks for doc_id', row[0], ':', count)

asyncio.run(check())