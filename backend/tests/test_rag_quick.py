import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.business import kb
from backend.db.base import get_sessionmaker
from backend.db.models import KBDocument
from sqlalchemy import select, text
from backend.services.rag.embedding.pipeline import ingest_document
from backend.services.rag.retrieval import hybrid_search
from backend.services.rag.generation import generate_grounded_answer

TEST_USER_ID = "test-user-1"
TEST_USER_ID_2 = "test-user-2"


async def ensure_user(db, user_id):
    """Ensure a user exists in the users table."""
    await db.execute(
        text("INSERT INTO users (id, name, email) VALUES (:id, :name, :email) ON CONFLICT (id) DO NOTHING"),
        {"id": user_id, "name": f"Test User {user_id}", "email": f"{user_id}@example.com"},
    )
    await db.commit()


async def main():
    # Ensure test users exist
    sm = get_sessionmaker()
    async with sm() as db:
        await ensure_user(db, TEST_USER_ID)
        await ensure_user(db, TEST_USER_ID_2)

    # Test 1: Text ingestion
    text = """VoiceVision refund policy: Customers can request a refund within 7 days of purchase.
    Business hours: Monday to Friday, 9 AM to 6 PM.
    Languages supported: Hindi and English."""

    result = await ingest_document(
        document_id=f"test-doc-1-{asyncio.get_event_loop().time()}",
        text=text,
        filename="test_policy.txt",
        user_id=TEST_USER_ID,
    )
    print(f"Test 1 - Ingestion: chunks={result.chunks_created}, embeddings={result.embeddings_generated}, errors={result.errors}")
    assert result.chunks_created > 0, f"Expected chunks > 0, got {result.chunks_created}"
    assert result.embeddings_generated > 0, f"Expected embeddings > 0, got {result.embeddings_generated}"

    # Test 2: Vector retrieval
    results = await hybrid_search(
        user_id=TEST_USER_ID,
        query="What is the refund policy?",
        k=3,
        strategy="vector_only",
    )
    print(f"Test 2 - Retrieval: {len(results)} results")
    for r in results:
        print(f"  - score={r['score']:.3f}, text={r['text'][:60]}...")
    assert len(results) > 0, "Expected at least one retrieval result"
    refund_found = any("refund" in r["text"].lower() for r in results)
    assert refund_found, f"Expected refund info in results"

    # Test 3: Grounded answer
    answer = await generate_grounded_answer(
        user_id=TEST_USER_ID,
        query="What is the refund policy?",
        strategy="hybrid_rrf",
        top_k=4,
    )
    print(f"Test 3 - Answer: {answer['answer'][:100]}...")
    print(f"  confidence={answer['confidence']}, citations={len(answer['citations'])}")
    assert answer["answer"], "Expected non-empty answer"
    assert "refund" in answer["answer"].lower() or "7 days" in answer["answer"].lower(), f"Expected refund info in answer"

    # Test 4: Unknown question
    answer2 = await generate_grounded_answer(
        user_id=TEST_USER_ID,
        query="What is the price of a Tesla car?",
        strategy="hybrid_rrf",
        top_k=4,
    )
    print(f"Test 4 - Unknown question: abstention={answer2['abstention_reason']}, answer={answer2['answer'][:80]}...")
    assert answer2["abstention_reason"] is not None or "don't have enough information" in answer2["answer"].lower(), "Expected abstention or 'don't have enough information' for unknown question"

    # Test 5: Tenant isolation
    await ingest_document(
        document_id="test-doc-tenant-2",
        text="Tenant 2 secret: Our pricing is $1000 per month.",
        filename="tenant2.txt",
        user_id=TEST_USER_ID_2,
    )
    results2 = await hybrid_search(
        user_id=TEST_USER_ID,
        query="pricing",
        k=5,
        strategy="vector_only",
    )
    tenant2_found = any("$1000" in r["text"] for r in results2)
    print(f"Test 5 - Tenant isolation: tenant2 visible to user1 = {tenant2_found}")
    assert not tenant2_found, "Tenant 2 data should NOT be visible to tenant 1"

    print("\nAll basic RAG tests passed!")

asyncio.run(main())
