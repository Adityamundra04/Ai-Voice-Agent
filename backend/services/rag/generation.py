"""
Grounded RAG Answer Generation.
Transforms retrieved chunks into cited, grounded answers.
"""
import json
import logging
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from enum import Enum

from backend.services.llm import get_llm_provider, LLMProvider
from backend.services.rag.retrieval import RetrievalResult, RetrievalStrategy, hybrid_search

logger = logging.getLogger(__name__)


class AbstentionReason(str, Enum):
    """Reasons for abstaining from answering."""
    NO_RESULTS = "no_results"
    LOW_CONFIDENCE = "low_confidence"
    IRRELEVANT_RESULTS = "irrelevant_results"
    CONFLICTING_INFO = "conflicting_info"


@dataclass
class Citation:
    """A citation linking an answer claim to source evidence."""
    claim: str  # The specific claim in the answer
    document_filename: str
    page_number: Optional[int] = None
    page_end: Optional[int] = None
    chunk_id: Optional[int] = None
    document_id: Optional[str] = None
    evidence_text: str = ""
    score: float = 0.0
    source: str = ""


@dataclass
class GroundedAnswer:
    """A grounded answer with citations and metadata."""
    answer: str
    citations: List[Citation]
    retrieval_strategy: RetrievalStrategy
    retrieved_chunks_count: int
    confidence: float  # 0.0 to 1.0
    abstention_reason: Optional[AbstentionReason] = None
    raw_retrieval_results: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class AnswerConfig:
    """Configuration for answer generation."""
    max_context_chunks: int = 8
    max_context_tokens: int = 3000
    min_relevance_score: float = 0.001
    confidence_threshold: float = 0.005  # Lowered from 0.02 to accommodate RRF scores
    temperature: float = 0.1
    max_answer_tokens: int = 500
    # Retrieval diagnostics
    enable_retrieval_logging: bool = True


class ContextBuilder:
    """Builds context from retrieved chunks for LLM consumption."""
    
    def __init__(self, config: AnswerConfig):
        self.config = config
    
    def build_context(
        self,
        retrieval_results: List[Dict[str, Any]],
        query: str,
    ) -> tuple[str, List[Citation]]:
        """
        Build context string and citation map from retrieval results.
        
        Returns:
            Tuple of (context_string, citations_list)
        """
        # Filter and sort by relevance
        filtered = [
            r for r in retrieval_results
            if r.get("score", 0) >= self.config.min_relevance_score
        ]
        
        if not filtered:
            return "", []
        
        # Limit chunks
        filtered = filtered[:self.config.max_context_chunks]
        
        # Build context with numbered sources
        context_parts = []
        citations = []
        
        for idx, result in enumerate(filtered):
            source_num = idx + 1
            text = result.get("text", "").strip()
            if not text:
                continue
            
            doc_name = result.get("document_filename", "Unknown Document")
            page_num = result.get("page_number")
            page_end = result.get("page_end")
            chunk_id = result.get("chunk_id")
            doc_id = result.get("document_id")
            score = result.get("score", 0.0)
            source_type = result.get("source", "unknown")
            
            # Format page reference
            if page_num:
                page_ref = f"p.{page_num}"
                if page_end and page_end != page_num:
                    page_ref += f"-{page_end}"
            else:
                page_ref = "page unknown"
            
            # Add to context
            context_parts.append(
                f"[Source {source_num}] {doc_name} ({page_ref}): {text}"
            )
            
            # Create citation
            citation = Citation(
                claim="",  # Will be filled during answer generation
                document_filename=doc_name,
                page_number=page_num,
                page_end=page_end,
                chunk_id=chunk_id,
                document_id=doc_id,
                evidence_text=text,
                score=score,
                source=source_type,
            )
            citations.append(citation)
        
        context = "\n\n".join(context_parts)
        return context, citations


class GroundedAnswerGenerator:
    """Generates grounded answers from retrieved evidence."""
    
    def __init__(
        self,
        config: Optional[AnswerConfig] = None,
        llm_provider: Optional[LLMProvider] = None,
    ):
        self.config = config or AnswerConfig()
        self.llm_provider = llm_provider
        self.context_builder = ContextBuilder(self.config)
    
    async def generate_answer(
        self,
        user_id: str,
        query: str,
        strategy: RetrievalStrategy = RetrievalStrategy.HYBRID_RRF,
        top_k: int = 8,
    ) -> GroundedAnswer:
        """
        Generate a grounded answer for a query.
        
        Args:
            user_id: User ID for tenant isolation
            query: User's question
            strategy: Retrieval strategy to use
            top_k: Number of chunks to retrieve
            
        Returns:
            GroundedAnswer with answer text, citations, and metadata
        """
        # 1. Retrieve relevant chunks
        retrieval_results = await hybrid_search(
            user_id=user_id,
            query=query,
            k=top_k,
            strategy=strategy.value,
        )
        
        raw_results = retrieval_results.copy()
        
        # RETRIEVAL DIAGNOSTICS: Log retrieval details
        if self.config.enable_retrieval_logging:
            logger.info(
                "RAG Retrieval: user_id=%s, query=%s, strategy=%s, top_k=%d, results=%d, max_score=%.4f",
                user_id, query[:100], strategy.value, top_k, len(retrieval_results),
                max((r.get("score", 0) for r in retrieval_results), default=0.0)
            )
            for i, r in enumerate(retrieval_results[:5]):
                logger.debug(
                    "  Result %d: score=%.4f, source=%s, doc=%s, chunk_id=%s, page=%s, text_preview=%s",
                    i, r.get("score", 0), r.get("source"), r.get("document_filename"),
                    r.get("chunk_id"), r.get("page_number"), r.get("text", "")[:80]
                )
        
        # 2. Check if we have any results
        if not retrieval_results:
            return GroundedAnswer(
                answer="I don't have any information in the uploaded documents to answer this question.",
                citations=[],
                retrieval_strategy=strategy,
                retrieved_chunks_count=0,
                confidence=0.0,
                abstention_reason=AbstentionReason.NO_RESULTS,
                raw_retrieval_results=raw_results,
            )
        
        # 3. Check confidence (max score)
        max_score = max(r.get("score", 0) for r in retrieval_results)
        if max_score < self.config.confidence_threshold:
            if self.config.enable_retrieval_logging:
                logger.warning(
                    "RAG Low Confidence: max_score=%.4f < threshold=%.4f, query=%s",
                    max_score, self.config.confidence_threshold, query[:100]
                )
            return GroundedAnswer(
                answer="The available information in your documents doesn't seem relevant enough to answer this question confidently.",
                citations=[],
                retrieval_strategy=strategy,
                retrieved_chunks_count=len(retrieval_results),
                confidence=max_score,
                abstention_reason=AbstentionReason.LOW_CONFIDENCE,
                raw_retrieval_results=raw_results,
            )
        
        # 4. Build context and initial citations
        context, citations = self.context_builder.build_context(retrieval_results, query)
        
        if not context:
            return GroundedAnswer(
                answer="I couldn't extract relevant information from the retrieved chunks.",
                citations=[],
                retrieval_strategy=strategy,
                retrieved_chunks_count=len(retrieval_results),
                confidence=0.0,
                abstention_reason=AbstentionReason.IRRELEVANT_RESULTS,
                raw_retrieval_results=raw_results,
            )
        
        # 5. Generate answer with LLM
        try:
            answer_text, updated_citations = await self._generate_with_llm(
                query=query,
                context=context,
                citations=citations,
            )
            
            # 6. Detect LLM abstention (when LLM says it doesn't have enough info)
            if self._is_abstention(answer_text):
                return GroundedAnswer(
                    answer=answer_text,
                    citations=[],
                    retrieval_strategy=strategy,
                    retrieved_chunks_count=len(retrieval_results),
                    confidence=0.0,
                    abstention_reason=AbstentionReason.IRRELEVANT_RESULTS,
                    raw_retrieval_results=raw_results,
                )
            
            # 7. Calculate confidence based on citation coverage
            confidence = self._calculate_confidence(answer_text, updated_citations, retrieval_results)
            
            return GroundedAnswer(
                answer=answer_text,
                citations=updated_citations,
                retrieval_strategy=strategy,
                retrieved_chunks_count=len(retrieval_results),
                confidence=confidence,
                raw_retrieval_results=raw_results,
            )
            
        except Exception as e:
            logger.error(f"Answer generation failed: {e}")
            return GroundedAnswer(
                answer=f"An error occurred while generating the answer: {str(e)}",
                citations=[],
                retrieval_strategy=strategy,
                retrieved_chunks_count=len(retrieval_results),
                confidence=0.0,
                abstention_reason=AbstentionReason.LOW_CONFIDENCE,
                raw_retrieval_results=raw_results,
            )
    
    async def _generate_with_llm(
        self,
        query: str,
        context: str,
        citations: List[Citation],
    ) -> tuple[str, List[Citation]]:
        """Generate answer using LLM with structured output for citations."""
        
        # Get LLM provider
        if self.llm_provider is None:
            self.llm_provider = get_llm_provider()
        
        # Build citation reference for the prompt
        citation_refs = []
        for i, cit in enumerate(citations):
            page_ref = ""
            if cit.page_number:
                page_ref = f", page {cit.page_number}"
                if cit.page_end and cit.page_end != cit.page_number:
                    page_ref += f"-{cit.page_end}"
            citation_refs.append(
                f"Source {i+1}: {cit.document_filename}{page_ref}"
            )
        
        citation_list = "\n".join(citation_refs)
        
        # System prompt for grounded generation
        system_prompt = f"""You are a helpful assistant that answers questions based ONLY on the provided context. 
You must follow these rules strictly:

1. Answer ONLY using information from the provided context
2. If the context doesn't contain enough information, say "I don't have enough information in the uploaded documents to answer this question."
3. Do NOT use external knowledge or make assumptions
4. For each factual claim in your answer, cite the relevant source(s) using the format [Source X]
5. If multiple sources support a claim, cite all relevant sources: [Source 1, Source 3]
6. If sources conflict, mention the conflict and cite both sources
7. Keep answers concise and natural
8. Support both Hindi and English questions

Available sources:
{citation_list}

Context:
{context}"""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": query},
        ]
        
        # Generate answer
        answer = await self.llm_provider.generate(messages)
        
        # Post-process: map citations to claims
        updated_citations = self._map_citations_to_answer(answer, citations)
        
        return answer, updated_citations
    
    def _map_citations_to_answer(
        self,
        answer: str,
        citations: List[Citation],
    ) -> List[Citation]:
        """
        Map citations to specific claims in the answer.
        This is a heuristic approach - looks for [Source X] patterns.
        """
        import re
        
        # Find all source references in the answer (handles [Source 1, Source 3] format)
        source_pattern = r'\[Source\s+\d+(?:\s*,\s*Source\s*\d+)*\]'
        matches = re.findall(source_pattern, answer)
        
        # Extract all source numbers from matches
        used_indices = set()
        for match in matches:
            # Find all "Source X" patterns within the match
            for num_match in re.finditer(r'Source\s+(\d+)', match):
                try:
                    idx = int(num_match.group(1)) - 1
                    if 0 <= idx < len(citations):
                        used_indices.add(idx)
                except ValueError:
                    pass
        
        # Update citations: only keep used ones, set claim text
        updated = []
        for i, cit in enumerate(citations):
            if i in used_indices:
                # Extract the sentence/claim near this citation
                claim = self._extract_claim_near_citation(answer, i + 1)
                cit.claim = claim
                updated.append(cit)
        
        return updated
    
    def _extract_claim_near_citation(self, answer: str, source_num: int) -> str:
        """Extract the claim/sentence associated with a source citation."""
        import re
        
        # Find the citation position - Source N can appear anywhere in the bracket
        # Pattern matches [Source 1, Source 3] and finds Source 3 within it
        pattern = rf'\[[^\]]*Source\s+{source_num}[^\]]*\]'
        match = re.search(pattern, answer)
        if not match:
            return ""
        
        # Get text before the citation - go back to find a complete sentence
        # Look for the sentence ending before the citation (at least 20 chars back)
        end_pos = match.start()
        start_pos = answer.rfind('.', 0, end_pos)
        if start_pos >= 0:
            # Found a period, now find the start of that sentence
            sentence_start = answer.rfind('.', 0, start_pos) + 1
            if sentence_start > 0:
                start_pos = sentence_start
            else:
                start_pos = start_pos + 1
        else:
            start_pos = 0
        
        # Ensure we capture a reasonable amount of text (at least last 200 chars)
        if end_pos - start_pos < 50 and start_pos > 0:
            # Too short, expand to capture more context
            expanded_start = max(0, end_pos - 200)
            start_pos = answer.rfind('.', 0, expanded_start) + 1
            if start_pos <= 0:
                start_pos = expanded_start
        
        claim = answer[start_pos:end_pos].strip()
        return claim
    
    def _is_abstention(self, answer: str) -> bool:
        """Detect if the LLM abstained from answering."""
        # Check for the standard abstention phrase
        abstention_phrases = [
            "i don't have enough information",
            "i don't have any information",
            "i cannot answer",
            "unable to answer",
            "not enough information",
            "no information available",
        ]
        answer_lower = answer.lower()
        return any(phrase in answer_lower for phrase in abstention_phrases)
    
    def _calculate_confidence(
        self,
        answer: str,
        citations: List[Citation],
        retrieval_results: List[Dict[str, Any]],
    ) -> float:
        """Calculate confidence score for the answer."""
        if not citations:
            return 0.0
        
        # Base confidence on average retrieval score of cited sources
        cited_scores = [cit.score for cit in citations if cit.score > 0]
        if not cited_scores:
            return 0.1
        
        avg_score = sum(cited_scores) / len(cited_scores)
        
        # Boost if multiple sources cited
        source_count = len(set(cit.document_filename for cit in citations))
        if source_count > 1:
            avg_score *= 1.1
        
        # Cap at 1.0
        return min(avg_score, 1.0)


async def generate_grounded_answer(
    user_id: str,
    query: str,
    strategy: str = "hybrid_rrf",
    top_k: int = 8,
) -> Dict[str, Any]:
    """
    Convenience function for generating grounded answers.
    
    Returns dict compatible with API response format.
    """
    strategy_enum = RetrievalStrategy(strategy)
    generator = GroundedAnswerGenerator()
    
    result = await generator.generate_answer(
        user_id=user_id,
        query=query,
        strategy=strategy_enum,
        top_k=top_k,
    )
    
    return {
        "answer": result.answer,
        "citations": [
            {
                "claim": cit.claim,
                "document_filename": cit.document_filename,
                "page_number": cit.page_number,
                "page_end": cit.page_end,
                "chunk_id": cit.chunk_id,
                "document_id": cit.document_id,
                "evidence_text": cit.evidence_text[:500] if cit.evidence_text else "",
                "score": cit.score,
                "source": cit.source,
            }
            for cit in result.citations
        ],
        "retrieval_strategy": result.retrieval_strategy.value,
        "retrieved_chunks_count": result.retrieved_chunks_count,
        "confidence": result.confidence,
        "abstention_reason": result.abstention_reason.value if result.abstention_reason else None,
        "raw_retrieval_results": result.raw_retrieval_results,
    }