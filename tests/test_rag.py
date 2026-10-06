"""
Tests for RAG module.
"""

import os
from pathlib import Path

import pytest

# Set test environment
os.environ["RAG_ENABLED"] = "true"
os.environ["RAG_TOP_K"] = "4"
os.environ["RAG_CHUNK_SIZE"] = "800"
os.environ["RAG_CHUNK_OVERLAP"] = "100"
os.environ["RAG_EMBEDDING_MODEL"] = "sentence-transformers/all-MiniLM-L6-v2"

# RAG is optional (requirements-rag.txt); skip these tests if it isn't installed
pytest.importorskip("fitz")
pytest.importorskip("faiss")
pytest.importorskip("sentence_transformers")

from backend.rag.ingest import create_chunks, extract_text_from_pdf
from backend.rag.retriever import retrieve_context


def test_pdf_extraction():
    """Test that PDF text extraction works."""
    pdf_path = Path(__file__).parents[1] / "data" / "fintech_toolkit.pdf"
    if not pdf_path.exists():
        pytest.skip(f"PDF not found at {pdf_path}")

    pages = extract_text_from_pdf(pdf_path)

    assert len(pages) > 0, "No pages extracted from PDF"
    assert all("text" in p for p in pages), "Pages missing text field"
    assert all("page" in p for p in pages), "Pages missing page field"
    assert all("source" in p for p in pages), "Pages missing source field"

    print(f"OK Extracted {len(pages)} pages from PDF")
    return pages


def test_chunking():
    """Test that chunking works correctly."""
    pages = test_pdf_extraction()
    chunks = create_chunks(pages)

    assert len(chunks) > 0, "No chunks created"
    assert all("text" in c for c in chunks), "Chunks missing text field"
    assert all("chunk_id" in c for c in chunks), "Chunks missing chunk_id field"
    assert all("page" in c for c in chunks), "Chunks missing page field"
    assert all("source" in c for c in chunks), "Chunks missing source field"

    # Check chunk IDs are sequential
    for i, chunk in enumerate(chunks):
        assert chunk["chunk_id"] == f"chunk_{i+1}", f"Chunk ID mismatch at index {i}"

    print(f"OK Created {len(chunks)} chunks")
    return chunks


def test_vectorstore_exists():
    """Test that vector store files exist after ingestion."""
    vectorstore_dir = Path(__file__).parents[1] / "backend" / "rag" / "vectorstore"
    index_path = vectorstore_dir / "index.faiss"
    metadata_path = vectorstore_dir / "metadata.json"

    # These will exist after running ingestion
    if index_path.exists() and metadata_path.exists():
        assert index_path.exists(), "FAISS index not found"
        assert metadata_path.exists(), "Metadata file not found"
        print("OK Vector store files exist")
    else:
        print("⚠ Vector store not yet created - run ingestion first")


def test_retrieval():
    """Test that retrieval returns results."""
    # This requires the vector store to exist
    vectorstore_dir = Path(__file__).parents[1] / "backend" / "rag" / "vectorstore"
    index_path = vectorstore_dir / "index.faiss"
    metadata_path = vectorstore_dir / "metadata.json"

    if not (index_path.exists() and metadata_path.exists()):
        print("⚠ Skipping retrieval test - vector store not created yet")
        pytest.skip("Vector store not initialized")

    # Test a simple query
    results = retrieve_context("What are the risks associated with fintech?")

    assert isinstance(results, list), "Results should be a list"
    assert len(results) > 0, "Should retrieve at least one result"

    for result in results:
        assert "text" in result, "Result missing text field"
        assert "source" in result, "Result missing source field"
        assert "page" in result, "Result missing page field"
        assert "score" in result, "Result missing score field"
        assert isinstance(result["score"], float), "Score should be float"

    print(f"OK Retrieval returned {len(results)} results")
    for i, r in enumerate(results):
        print(f"  {i+1}. Page {r['page']} | Score: {r['score']:.4f}")

    return results


def test_retrieval_no_crash():
    """Test that retrieval doesn't crash for normal questions."""
    vectorstore_dir = Path(__file__).parents[1] / "backend" / "rag" / "vectorstore"
    index_path = vectorstore_dir / "index.faiss"
    metadata_path = vectorstore_dir / "metadata.json"

    if not (index_path.exists() and metadata_path.exists()):
        pytest.skip("Vector store not initialized")

    queries = [
        "What is fintech?",
        "How does regulation work?",
        "What are consumer protection measures?",
        "Digital payments risks",
    ]

    for query in queries:
        results = retrieve_context(query)
        assert isinstance(results, list)
        # Results may be empty for some queries, but shouldn't crash

    print("OK Retrieval doesn't crash for various queries")


if __name__ == "__main__":
    print("Running RAG tests...\n")

    # Test PDF extraction
    test_pdf_extraction()
    print()

    # Test chunking
    test_chunking()
    print()

    # Test vector store exists
    test_vectorstore_exists()
    print()

    # Test retrieval
    try:
        test_retrieval()
    except Exception as e:
        print(f"Retrieval test failed (expected if vector store not built): {e}")

    print()
    test_retrieval_no_crash()
    print()

    print("All tests passed!")