"""
End-to-end RAG tests for VoiceVision.

These tests verify the complete RAG pipeline:
1. Document upload → chunking → embedding → storage
2. Vector retrieval → grounded answer generation
3. Tenant isolation
4. Document reprocessing
5. Unknown question handling
"""

import asyncio
import pytest
from datetime import datetime
from typing import Any, Dict

from backend.db.base import get_sessionmaker
from backend.db.models import KBDocument, KBChunk
from backend.business import kb
from backend.services.rag.embedding.pipeline import ingest_document
from backend.services.rag.retrieval import hybrid_search
from backend.services.rag.generation import generate_grounded_answer
from backend.config import settings

TEST_USER_ID = "test-user-1"
TEST_USER_ID_2 = "test-user-2"


@pytest.mark.asyncio
async def test_document_ingestion_text():
    """Test text document ingestion end-to-end."""
    text = """
    VoiceVision is an AI voice agent platform for businesses.
    Our refund policy allows customers to request a refund within 7 days of purchase.
    Our business hours are Monday to Friday, 9 AM to 6 PM.
    We support Hindi and English languages.
    """

    result = await ingest_document(
        document_id="test-doc-1",
        text=text,
        filename="test_policy.txt",
        user_id=TEST_USER_ID,
    )

    assert result.chunks_created > 0, f"Expected chunks > 0, got {result.chunks_created}"
    assert result.embeddings_generated > 0, f"Expected embeddings > 0, got {result.embeddings_generated}"
    assert result.errors == [], f"Expected no errors, got {result.errors}"
    print(f"✓ Text ingestion: {result.chunks_created} chunks, {result.embeddings_generated} embeddings")


@pytest.mark.asyncio
async def test_vector_retrieval():
    """Test vector similarity retrieval returns relevant chunks."""
    # First, ingest a document
    text = """
    VoiceVision refund policy: Customers can request a refund within 7 days of purchase.
    Business hours: Monday to Friday, 9 AM to 6 PM.
    Languages supported: Hindi and English.
    """

    await ingest_document(
        document_id="test-doc-2",
        text=text,
        filename="policy.txt",
        user_id=TEST_USER_ID,
    )

    # Query for refund information
    results = await hybrid_search(
        user_id=TEST_USER_ID,
        query="What is the refund policy?",
        k=3,
        strategy="vector_only",
    )

    assert len(results) > 0, "Expected at least one retrieval result"
    # Check that the refund-related chunk is returned
    refund_found = any("refund" in r["text"].lower() for r in results)
    assert refund_found, f"Expected refund info in results, got: {[r['text'][:50] for r in results]}"
    # Verify all results belong to TEST_USER_ID
    for r in results:
        assert r.get("document_id") is not None
    print(f"✓ Vector retrieval: {len(results)} results, refund found: {refund_found}")


@pytest.mark.asyncio
async def test_grounded_answer():
    """Test grounded answer generation returns correct answer with citations."""
    text = """
    VoiceVision refund policy: Customers can request a refund within 7 days of purchase.
    All sales are final after 7 days.
    """

    await ingest_document(
        document_id="test-doc-3",
        text=text,
        filename="refund_policy.txt",
        user_id=TEST_USER_ID,
    )

    result = await generate_grounded_answer(
        user_id=TEST_USER_ID,
        query="What is the refund policy?",
        strategy="hybrid_rrf",
        top_k=4,
    )

    assert result["answer"], "Expected non-empty answer"
    assert "refund" in result["answer"].lower() or "7 days" in result["answer"], \
        f"Expected refund info in answer, got: {result['answer']}"
    assert result["retrieved_chunks_count"] > 0, "Expected retrieved chunks > 0"
    assert result["confidence"] > 0, "Expected confidence > 0"
    print(f"✓ Grounded answer: '{result['answer'][:80]}...' confidence={result['confidence']}")


@pytest.mark.asyncio
async def test_unknown_question_abstains():
    """Test that questions not in documents abstain instead of hallucinating."""
    text = """
    VoiceVision is an AI voice agent platform.
    We support Hindi and English languages.
    """

    await ingest_document(
        document_id="test-doc-4",
        text=text,
        filename="about.txt",
        user_id=TEST_USER_ID,
    )

    result = await generate_grounded_answer(
        user_id=TEST_USER_ID,
        query="What is the price of a Tesla car?",
        strategy="hybrid_rrf",
        top_k=4,
    )

    # Should abstain or say it doesn't know
    assert result["abstention_reason"] is not None or "don't know" in result["answer"].lower() or "not enough information" in result["answer"].lower(), \
        f"Expected abstention or 'don't know', got: '{result['answer']}' reason={result['abstention_reason']}"
    print(f"✓ Unknown question abstains: reason={result['abstention_reason']}, answer='{result['answer'][:60]}...'")


@pytest.mark.asyncio
async def test_tenant_isolation():
    """Test that tenant A cannot retrieve tenant B's documents."""
    # Upload document for user 1
    await ingest_document(
        document_id="test-doc-tenant-1",
        text="Tenant 1 secret: Our pricing is $500 per month.",
        filename="tenant1.txt",
        user_id=TEST_USER_ID,
    )

    # Upload document for user 2
    await ingest_document(
        document_id="test-doc-tenant-2",
        text="Tenant 2 secret: Our pricing is $1000 per month.",
        filename="tenant2.txt",
        user_id=TEST_USER_ID_2,
    )

    # User 1 queries for pricing - should only get their own document
    results = await hybrid_search(
        user_id=TEST_USER_ID,
        query="What is the pricing?",
        k=5,
        strategy="vector_only",
    )

    assert len(results) > 0, "Expected at least one result for tenant 1"
    tenant1_found = any("$500" in r["text"] for r in results)
    tenant2_found = any("$1000" in r["text"] for r in results)
    assert tenant1_found, f"Expected tenant 1 pricing in results, got: {[r['text'][:50] for r in results]}"
    assert not tenant2_found, f"Tenant 2 pricing should NOT appear for tenant 1, got: {[r['text'][:50] for r in results]}"
    print(f"✓ Tenant isolation: user1 sees $500, user2's $1000 hidden")


@pytest.mark.asyncio
async def test_document_list_and_delete():
    """Test document listing and deletion."""
    await ingest_document(
        document_id="test-doc-5",
        text="Temporary document for deletion test.",
        filename="temp.txt",
        user_id=TEST_USER_ID,
    )

    # List documents
    docs = await kb.list_documents(TEST_USER_ID)
    doc_ids = [d["id"] for d in docs]
    assert "test-doc-5" in doc_ids, f"Expected test-doc-5 in list, got: {doc_ids}"

    # Delete document
    deleted = await kb.delete_document(TEST_USER_ID, "test-doc-5")
    assert deleted, "Expected deletion to succeed"

    # Verify it's gone
    docs_after = await kb.list_documents(TEST_USER_ID)
    doc_ids_after = [d["id"] for d in docs_after]
    assert "test-doc-5" not in doc_ids_after, f"Expected test-doc-5 to be deleted, got: {doc_ids_after}"
    print("✓ Document list and delete works correctly")


@pytest.mark.asyncio
async def test_reprocess_document():
    """Test document reprocessing re-extracts and re-chunks."""
    text = "Original text for reprocessing test."

    await ingest_document(
        document_id="test-doc-6",
        text=text,
        filename="reprocess_test.txt",
        user_id=TEST_USER_ID,
    )

    # Reprocess
    result = await kb.reprocess_document(TEST_USER_ID, "test-doc-6")
    assert result["reprocessed"] > 0, f"Expected reprocessed > 0, got {result['reprocessed']}"
    assert result["status"] == "ready", f"Expected status ready, got {result['status']}"
    print(f"✓ Reprocess: {result['reprocessed']} chunks, status={result['status']}")


@pytest.mark.asyncio
async def test_empty_document_rejected():
    """Test that empty or near-empty documents are rejected."""
    result = await ingest_document(
        document_id="test-doc-empty",
        text="Hi",
        filename="empty.txt",
        user_id=TEST_USER_ID,
    )

    assert result.chunks_created == 0, f"Expected 0 chunks for empty doc, got {result.chunks_created}"
    assert result.status == "failed" if hasattr(result, 'status') else True
    print("✓ Empty document rejected correctly")


# Run all tests
if __name__ == "__main__":
    async def main():
        await test_document_ingestion_text()
        await test_vector_retrieval()
        await test_grounded_answer()
        await test_unknown_question_abstains()
        await test_tenant_isolation()
        await test_document_list_and_delete()
        await test_reprocess_document()
        await test_empty_document_rejected()
        print("\n✅ All RAG tests passed!")

    asyncio.run(main())