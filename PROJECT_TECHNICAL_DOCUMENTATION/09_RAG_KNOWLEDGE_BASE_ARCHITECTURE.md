# RAG / Knowledge Base Architecture

## Overview

The RAG system enables the AI agent to answer questions from business-specific documents. It uses a **hybrid retrieval** approach combining BM25 (keyword) and vector (semantic) search with Reciprocal Rank Fusion (RRF), followed by grounded answer generation with citations.

---

## Ingestion Pipeline

```mermaid
flowchart TD
    Upload[POST /api/kb/upload\nFile: PDF/TXT/MD/CSV/DOCX/XLSX\n≤10MB] --> Validate[Validate: type, size]
    Validate --> Extract[Extract Text\npypdf / python-docx / openpyxl]
    Extract --> Chunk[Page-aware Chunking\nchunk_size=800, overlap=100]
    Chunk --> Hash[Content Hash\nSHA-256 per chunk + document]
    Hash --> Embed[Generate Embeddings\nsentence-transformers/all-MiniLM-L6-v2\n384-dim, batch=32]
    Embed --> Store[Store in PostgreSQL\nkb_documents + kb_chunks\nembedding vector(384)]
    Store --> Index[Invalidate BM25 Cache]
    Index --> Ready[Document status: ready]
```

### Stage Details

#### 1. Upload & Validation (`backend/routes/business.py:209`)
```python
@router.post("/api/kb/upload")
async def upload_kb(file: UploadFile, account: Account):
    data = await file.read(settings.KB_MAX_UPLOAD_MB * 1024 * 1024 + 1)
    if len(data) > settings.KB_MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"File larger than {settings.KB_MAX_UPLOAD_MB} MB")
    # Save to kb_uploads/ for reprocessing
    doc = await kb.add_document_enhanced(account.user_id, file.filename, data)
```

**Supported Formats**: PDF, TXT, MD, CSV, DOCX, XLSX
**Max Size**: 10 MB (configurable `KB_MAX_UPLOAD_MB`)

#### 2. Text Extraction (`backend/business/kb.py:54`)
```python
def extract_text(filename: str, data: bytes) -> str:
    if filename.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(data))
        text = "\n\n".join(page.extract_text() or "" for page in reader.pages)
    elif filename.endswith(".docx"):
        doc = Document(io.BytesIO(data))
        text = "\n\n".join(p.text for p in doc.paragraphs if p.text.strip())
    elif filename.endswith(".xlsx"):
        wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
        text = process_sheets(wb)
    else:
        text = data.decode("utf-8", errors="replace")
    return re.sub(r"[ \t]+", " ", text).strip()
```

**Page Metadata** (for PDFs):
```python
page_texts = []
for i, page in enumerate(reader.pages):
    page_texts.append({
        "page_number": i + 1,
        "text": page.extract_text() or "",
        "tables": [],
        "images": [],
    })
```

#### 3. Page-Aware Chunking (`backend/services/rag/chunking/page_aware.py:118`)
```python
def chunk_text_with_metadata(
    text: str,
    filename: str,
    page_metadata: list[dict] = None,
    chunk_size: int = 800,
    chunk_overlap: int = 100
) -> list[dict]:
    # 1. Parse page metadata (page_number, text, tables, images)
    # 2. For each page, split into paragraphs
    # 3. Chunk paragraphs with overlap, preserving page boundaries
    # 4. Set page_number and page_end on each chunk
    # 5. Return list of {text, chunk_index, page_number, page_end, ...}
```

**Chunking Strategy**:
- Split on paragraphs (`\n\n`)
- Split long paragraphs on sentences (`.!?।`)
- Target: ~800 chars, overlap: 100 chars
- Preserves page numbers for citations

#### 4. Embedding Generation (`backend/services/rag/embedding/providers/sentence_transformers.py`)
```python
class SentenceTransformersProvider:
    MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
    DIMENSIONS = 384
    MAX_TOKENS = 256
    
    async def embed(self, texts: list[str]) -> EmbeddingResult:
        # Runs in thread pool (blocking model.encode)
        embeddings = self.model.encode(
            texts, batch_size=32, normalize_embeddings=True
        )
        return EmbeddingResult(embeddings=embeddings.tolist(), ...)
```

**Batch Processing**: 32 texts at a time
**Normalization**: `normalize_embeddings=True` for cosine similarity

#### 5. Database Storage (`backend/services/rag/embedding/pipeline.py:282`)
```python
async def _store_chunks_with_embeddings(self, document_id, user_id, chunks, embeddings, content_hashes):
    async with sessionmaker() as db:
        for i, (chunk, embedding, content_hash) in enumerate(zip(chunks, embeddings, content_hashes)):
            chunk_obj = KBChunk(
                document_id=document_id,
                user_id=user_id,
                idx=i,
                text=chunk["text"],
                embedding=embedding,  # pgvector handles list[float]
                page_number=chunk.get("page_number"),
                page_end=chunk.get("page_end"),
                content_hash=content_hash,
            )
            db.add(chunk_obj)
        await db.commit()
```

#### 6. Duplicate Detection (`embedding/pipeline.py:112`)
```python
document_content_hash = hashlib.sha256(text.encode()).hexdigest()
existing = await db.execute(
    select(KBDocument).where(
        KBDocument.user_id == user_id,
        KBDocument.content_hash == document_content_hash
    )
)
if existing_doc:
    return IngestionResult(..., errors=[f"Duplicate: {existing_doc.filename}"])
```

---

## Retrieval Pipeline

```mermaid
flowchart TD
    Query[User Query\n(voice or text)] --> BM25[BM25 Search\nkeyword, cached 10min\nlimit=20]
    Query --> Vector[Vector Search\ncosine similarity\nload all embeddings\nlimit=20]
    BM25 --> RRF[Reciprocal Rank Fusion\nk=10]
    Vector --> RRF
    RRF --> TopK[Top-K Results\n(default k=8)]
    TopK --> Filter[Filter by min_score=0.001]
    Filter --> Context[Build Context\n[Source N] doc (page): text]
    Context --> LLM[Grounded Generation\nwith citation instructions]
    LLM --> Answer[Answer + Citations\n+ Confidence + Abstention]
```

### Hybrid Search (`backend/services/rag/retrieval.py`)

#### BM25 Search
```python
async def _bm25_search(self, query: str, config: RetrievalConfig) -> list[dict]:
    bm25_results = await bm25_search(self.user_id, query, config.bm25_limit)
    # bm25_search loads all chunks for user, builds BM25 index (cached 10min)
    # Returns top-k texts with normalized scores
```

#### Vector Search
```python
async def _vector_search(self, query: str, config: RetrievalConfig) -> list[dict]:
    query_embedding = await provider.embed_single(query)
    # Load ALL chunks with embeddings for user from DB
    rows = await db.execute(select(...).where(KBChunk.user_id == user_id, KBChunk.embedding.isnot(None)))
    # Compute cosine similarity in Python (no pgvector index yet)
    for row in rows:
        sim = np.dot(q_vec, c_vec) / (q_norm * c_norm)
    # Sort by similarity, return top-k
```

#### RRF Fusion
```python
def _rrf_fusion(self, bm25_results, vector_results, rrf_k, top_k):
    scores = {}
    metadata = {}
    # BM25 contribution
    for r in bm25_results:
        scores[text] += 1.0 / (rrf_k + rank)
    # Vector contribution
    for r in vector_results:
        scores[text] += 1.0 / (rrf_k + rank)
    # Sort by combined score, return top_k
```

**RRF Formula**: `score = Σ(1 / (k + rank_i))` where `k=10`

---

## Grounded Answer Generation

### Pipeline (`backend/services/rag/generation.py`)

```python
class GroundedAnswerGenerator:
    async def generate_answer(self, user_id, query, strategy, top_k):
        # 1. Retrieve
        retrieval_results = await hybrid_search(user_id, query, k=top_k, strategy=strategy)
        
        # 2. Check abstention conditions
        if not retrieval_results:
            return GroundedAnswer(abstention=NO_RESULTS)
        max_score = max(r["score"] for r in retrieval_results)
        if max_score < confidence_threshold:  # 0.02
            return GroundedAnswer(abstention=LOW_CONFIDENCE)
        
        # 3. Build context with numbered sources
        context, citations = build_context(retrieval_results)
        # [Source 1] pricing.pdf (p. 1): Consultation: ₹500 (30 min)
        # [Source 2] hours.md (p. 2): Mon-Fri 10:00-19:00
        
        # 4. LLM Generation with strict citation prompt
        answer = await llm.generate([
            {"role": "system", "content": SYSTEM_PROMPT_WITH_CITATIONS},
            {"role": "user", "content": query}
        ])
        
        # 5. Map citations to answer claims
        citations = map_citations_to_answer(answer, citations)
        
        # 6. Calculate confidence
        confidence = avg(citation.score for citation in citations)
        
        return GroundedAnswer(answer, citations, confidence, ...)
```

### System Prompt for Generation
```python
# generation.py:279
system_prompt = f"""You are a helpful assistant that answers questions based ONLY on the provided context.

Rules:
1. Answer ONLY using information from the provided context
2. If context doesn't contain enough information, say "I don't have enough information..."
3. Do NOT use external knowledge or make assumptions
4. For each factual claim, cite relevant source(s) using [Source X]
5. If multiple sources support a claim, cite all: [Source 1, Source 3]
6. If sources conflict, mention the conflict and cite both
7. Keep answers concise and natural
8. Support both Hindi and English questions

Available sources:
Source 1: pricing.pdf (p. 1)
Source 2: hours.md (p. 2)
...

Context:
[Source 1] pricing.pdf (p. 1): Consultation: ₹500 (30 min)
[Source 2] hours.md (p. 2): Mon-Fri 10:00-19:00
"""
```

### Abstention Reasons
| Reason | Trigger | Response |
|---|---|---|
| `NO_RESULTS` | Zero retrieval results | "I don't have any information in the uploaded documents..." |
| `LOW_CONFIDENCE` | Max score < 0.02 | "The available information doesn't seem relevant enough..." |
| `IRRELEVANT_RESULTS` | Context empty after filtering | "I couldn't extract relevant information..." |
| `CONFLICTING_INFO` | Not yet implemented | - |

---

## RAG Integration with Voice Agent

### Personal Mode (Relay)
```python
# pipeline/session.py:322-344
# Only used when NOT in relay mode and NOT business mode
rag_context = ""
try:
    results = await kb.hybrid_search(user_id=self._uid, query=text, k=4)
    if not results and self._uid != "demo-user":
        results = await kb.hybrid_search(user_id="demo-user", query=text, k=4)
    relevant = [r for r in results if r.get("score", 0) > 0.005]
    if relevant:
        chunks_text = "\n".join(f"- ({r['document_filename']}): {r['text']}" for r in relevant[:3])
        rag_context = f"\n\nContext from Knowledge Base:\n{chunks_text}\nUse this verified information..."
        await self.send({"type": "rag_status", "used": True, "count": len(relevant), ...})
    else:
        await self.send({"type": "rag_status", "used": False, "count": 0})
except Exception:
    await self.send({"type": "rag_status", "used": False, "count": 0})

await self._speak_llm(self._messages(extra_system=rag_context), ...)
```

### Business Mode (RAG Tool)
```python
# business/agent.py:79-139
if self.biz.get("faq_enabled") and self.profile.tool("faq"):
    if not self._looks_like_action(text):  # Not booking/transfer/etc
        rag_result = await rag_answer(
            user_id=self.profile.user_id,
            query=text,
            default_language=self.s.language,
            strategy="hybrid_rrf",
            top_k=6,
        )
        if not rag_result["should_abstain"] and rag_result["answer"]:
            # Speak RAG answer directly
            await self.s._speak_fixed(rag_result["answer"], remember=True)
            return  # Skip tool-calling!
        else:
            # RAG abstained - notify owner, ask caller to repeat
            await self._notify(f"RAG couldn't answer: '{text}' (reason: {reason})")
            await self.s._speak_fixed(prompts.repeat_line(...), remember=False)
            return
```

### Voice Agent RAG Flow

```mermaid
sequenceDiagram
    participant Caller
    participant VS as VoiceSession
    participant RAG as RAG Pipeline
    participant LLM
    participant TTS

    Caller->>VS: "What is the price of a standard room?"
    VS->>RAG: hybrid_search(query, k=4)
    RAG->>BM25: Keyword search
    RAG->>Vector: Semantic search
    RAG->>RRF: Fuse results
    RRF-->>VS: Top chunks with scores
    VS->>VS: Filter score > 0.005
    alt Relevant chunks found
        VS->>LLM: Generate with context
        LLM-->>VS: Grounded answer + citations
        VS->>TTS: Synthesize answer
        TTS-->>VS: MP3 audio
        VS->>Caller: Speaks answer
        VS->>Caller: Shows rag_status (used: true, count: 3)
    else No relevant chunks
        VS->>Caller: "Sorry, could you repeat?" (or relay to owner)
        VS->>Owner: WhatsApp notification with unanswered question
    end
```

---

## Fallback Workflow

| Scenario | Behavior |
|---|---|
| **No relevant docs** | Personal: Relay to owner / Business: Ask to repeat, notify owner |
| **Low confidence** | Abstain → notify owner via WhatsApp with question + reason |
| **RAG error** | Log error → fallback to normal LLM (personal) or tool-calling (business) |
| **No KB uploaded** | `kb_status.indexed = false` → no RAG attempted |

### Owner Notification for Unanswered Questions
```python
# business/agent.py:135-138
await self._notify(
    f"🙋 Call #{self.s.call_id}{self.s.caller_label} - RAG couldn't answer: "
    f"'{text}' (reason: {abstention_reason}, confidence={rag_confidence:.2f})"
)
```

---

## RAG Reliability Features

| Feature | Implementation |
|---|---|
| **Retrieval Thresholds** | `min_score=0.001`, `confidence_threshold=0.02` |
| **Similarity Metric** | Cosine similarity (normalized embeddings) |
| **Chunk Metadata** | `page_number`, `page_end`, `document_filename`, `content_hash` |
| **Source Attribution** | Citations with claim, document, page, score, evidence text |
| **Hallucination Prevention** | Strict system prompt: "Answer ONLY from context" |
| **Tenant Filtering** | All queries filter `KBChunk.user_id = user_id` |
| **Duplicate Detection** | Document-level SHA-256 hash prevents re-ingestion |
| **Re-ingestion** | `POST /api/kb/{id}/reprocess` → delete chunks → re-chunk → re-embed |
| **Error Recovery** | Try/except at each stage, graceful degradation |

---

## Identified Issues

| Issue | Impact | Mitigation |
|---|---|---|
| **No HNSW index** | Vector search loads ALL embeddings into memory, computes cosine in Python | Slow for large KBs; add HNSW index (migration 0004 commented) |
| **BM25 cache invalidation** | Only on explicit `invalidate()` or 10min TTL | Stale results after upload until cache refresh |
| **No query expansion** | Hindi/English queries may miss synonyms | Could add query rewriting |
| **Single embedding model** | all-MiniLM-L6-v2 only | Could support multilingual models |
| **Context window** | Max 8 chunks, ~3000 tokens | May truncate relevant info |
| **No reranking** | RRF only | Could add cross-encoder reranking |
| **Citation mapping heuristic** | Regex-based `[Source N]` detection | May miss citations if LLM format varies |