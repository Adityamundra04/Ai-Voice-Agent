"""
PDF ingestion module for RAG.
Extracts text from PDF, creates chunks, generates embeddings, and builds FAISS index.
"""

import os
import json
import logging
from pathlib import Path
from typing import List, Dict, Any
import fitz  # PyMuPDF
import numpy as np
from sentence_transformers import SentenceTransformer
import faiss

from backend.config import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("rag.ingest")

# ============================================================
# Configuration
# ============================================================

# Default paths
DATA_DIR = Path(__file__).resolve().parents[2] / "data"
PDF_PATH = DATA_DIR / "fintech_toolkit.pdf"
VECTORSTORE_DIR = Path(__file__).resolve().parent / "vectorstore"
INDEX_PATH = VECTORSTORE_DIR / "index.faiss"
METADATA_PATH = VECTORSTORE_DIR / "metadata.json"

# Chunking parameters
CHUNK_SIZE = int(os.getenv("RAG_CHUNK_SIZE", "800"))  # words
CHUNK_OVERLAP = int(os.getenv("RAG_CHUNK_OVERLAP", "100"))  # words
TOP_K = int(os.getenv("RAG_TOP_K", "4"))

# Embedding model
EMBEDDING_MODEL_NAME = os.getenv(
    "RAG_EMBEDDING_MODEL",
    "sentence-transformers/all-MiniLM-L6-v2"
)

# ============================================================
# Text Extraction
# ============================================================

def extract_text_from_pdf(pdf_path: Path) -> List[Dict[str, Any]]:
    """
    Extract text from PDF using PyMuPDF.
    Returns a list of pages with text and metadata.
    """
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    logger.info(f"Opening PDF: {pdf_path}")
    doc = fitz.open(pdf_path)
    total_pages = len(doc)
    pages = []

    for page_num in range(total_pages):
        page = doc[page_num]
        text = page.get_text("text")

        # Clean whitespace
        text = " ".join(text.split())

        if text.strip():
            pages.append({
                "source": pdf_path.name,
                "page": page_num + 1,  # 1-indexed for readability
                "text": text
            })
        else:
            logger.debug(f"Page {page_num + 1} is empty, skipping")

    doc.close()
    logger.info(f"Extracted text from {len(pages)} non-empty pages out of {total_pages} total pages")
    return pages


# ============================================================
# Chunking
# ============================================================

def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> List[str]:
    """
    Split text into overlapping chunks by word count.
    """
    words = text.split()
    if len(words) <= chunk_size:
        return [text]

    chunks = []
    start = 0
    while start < len(words):
        end = min(start + chunk_size, len(words))
        chunk = " ".join(words[start:end])
        chunks.append(chunk)
        start += chunk_size - overlap

    return chunks


def create_chunks(pages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Create chunks from extracted pages with metadata.
    """
    all_chunks = []
    chunk_id = 0

    for page in pages:
        page_chunks = chunk_text(page["text"])
        for chunk_text_content in page_chunks:
            chunk_id += 1
            all_chunks.append({
                "chunk_id": f"chunk_{chunk_id}",
                "text": chunk_text_content,
                "source": page["source"],
                "page": page["page"]
            })

    logger.info(f"Created {len(all_chunks)} chunks from {len(pages)} pages")
    return all_chunks


# ============================================================
# Embeddings & FAISS
# ============================================================

def generate_embeddings(chunks: List[Dict[str, Any]], model: SentenceTransformer) -> np.ndarray:
    """
    Generate embeddings for all chunks.
    Returns normalized embeddings for cosine similarity.
    """
    texts = [chunk["text"] for chunk in chunks]
    logger.info(f"Generating embeddings for {len(texts)} chunks...")
    embeddings = model.encode(texts, show_progress_bar=True, normalize_embeddings=True)
    return embeddings.astype(np.float32)


def build_faiss_index(embeddings: np.ndarray) -> faiss.IndexFlatIP:
    """
    Build FAISS index using Inner Product (cosine similarity on normalized vectors).
    """
    dimension = embeddings.shape[1]
    index = faiss.IndexFlatIP(dimension)
    index.add(embeddings)
    logger.info(f"Built FAISS index with {index.ntotal} vectors of dimension {dimension}")
    return index


def save_vectorstore(index: faiss.IndexFlatIP, chunks: List[Dict[str, Any]]) -> None:
    """
    Save FAISS index and metadata to disk.
    """
    VECTORSTORE_DIR.mkdir(parents=True, exist_ok=True)

    # Save FAISS index
    faiss.write_index(index, str(INDEX_PATH))
    logger.info(f"Saved FAISS index to {INDEX_PATH}")

    # Save metadata
    metadata = {
        "chunks": chunks,
        "embedding_model": EMBEDDING_MODEL_NAME,
        "chunk_size": CHUNK_SIZE,
        "chunk_overlap": CHUNK_OVERLAP,
    }
    with open(METADATA_PATH, "w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)
    logger.info(f"Saved metadata to {METADATA_PATH}")


def load_vectorstore() -> tuple[faiss.IndexFlatIP, List[Dict[str, Any]]]:
    """
    Load FAISS index and metadata from disk.
    """
    if not INDEX_PATH.exists() or not METADATA_PATH.exists():
        raise FileNotFoundError(
            "Vector store not found. Run: python -m backend.rag.ingest"
        )

    index = faiss.read_index(str(INDEX_PATH))
    with open(METADATA_PATH, "r", encoding="utf-8") as f:
        metadata = json.load(f)

    logger.info(f"Loaded FAISS index with {index.ntotal} vectors")
    logger.info(f"Loaded metadata for {len(metadata['chunks'])} chunks")
    return index, metadata["chunks"]


# ============================================================
# Main Ingestion Pipeline
# ============================================================

def run_ingestion():
    """
    Run the complete ingestion pipeline:
    1. Extract text from PDF
    2. Create chunks
    3. Generate embeddings
    4. Build FAISS index
    5. Save to disk
    """
    logger.info("=" * 50)
    logger.info("RAG ingestion started...")
    logger.info(f"PDF: {PDF_PATH}")

    # Step 1: Extract text
    pages = extract_text_from_pdf(PDF_PATH)
    logger.info(f"Pages: {len(pages)}")

    # Step 2: Create chunks
    chunks = create_chunks(pages)
    logger.info(f"Chunks created: {len(chunks)}")

    # Step 3: Load embedding model
    logger.info(f"Loading embedding model: {EMBEDDING_MODEL_NAME}")
    model = SentenceTransformer(EMBEDDING_MODEL_NAME)

    # Step 4: Generate embeddings
    embeddings = generate_embeddings(chunks, model)
    logger.info(f"Embeddings shape: {embeddings.shape}")

    # Step 5: Build FAISS index
    index = build_faiss_index(embeddings)
    logger.info(f"FAISS vectors: {index.ntotal}")

    # Step 6: Save
    save_vectorstore(index, chunks)

    logger.info("Vector store created successfully.")
    logger.info("=" * 50)

    # Print summary
    print("\nRAG ingestion completed successfully!")
    print(f"PDF: {PDF_PATH.name}")
    print(f"Pages: {len(pages)}")
    print(f"Chunks created: {len(chunks)}")
    print(f"Embedding model: {EMBEDDING_MODEL_NAME}")
    print(f"FAISS vectors: {index.ntotal}")
    print(f"Vector store: {VECTORSTORE_DIR}")


if __name__ == "__main__":
    run_ingestion()