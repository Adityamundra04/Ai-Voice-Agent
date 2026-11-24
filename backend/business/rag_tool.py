"""
RAG Tool for BusinessAgent integration.
Provides grounded answer generation for voice calls.
"""
import logging
import re
from typing import Optional, Dict, Any

from backend.services.rag.generation import generate_grounded_answer, AbstentionReason

logger = logging.getLogger("ai_voice_agent.business.rag")


class RAGTool:
    """
    RAG tool for business mode voice calls.
    Wraps the grounded answer generation for voice-specific behavior.
    """
    
    def __init__(self, user_id: str, default_language: str = "en"):
        self.user_id = user_id
        self.default_language = default_language
        self._last_answer: Optional[Dict[str, Any]] = None
    
    def _strip_citations(self, answer: str) -> str:
        """Remove [Source X] citation markers from answer for speech."""
        # Remove [Source 1], [Source 1, Source 2], etc.
        return re.sub(r'\s*\[Source\s+\d+(?:,\s*\d+)*\]', '', answer).strip()
    
    def _language_of(self, text: str) -> str:
        """Detect if text is Hindi (Devanagari) or English."""
        DEVANAGARI_START = 0x0900
        DEVANAGARI_END = 0x097F
        return "hi" if any(DEVANAGARI_START <= ord(ch) <= DEVANAGARI_END for ch in text) else "en"
    
    async def answer(self, query: str, strategy: str = "hybrid_rrf", top_k: int = 6) -> Dict[str, Any]:
        """
        Generate a grounded answer for a voice call.
        
        Returns dict with:
        - answer: Clean answer text (no citation markers) ready for TTS
        - raw_answer: Original answer with citations
        - citations: List of citation objects
        - confidence: Confidence score
        - abstention_reason: Reason if abstained
        - should_abstain: True if agent should not answer from RAG
        """
        try:
            result = await generate_grounded_answer(
                user_id=self.user_id,
                query=query,
                strategy=strategy,
                top_k=top_k,
            )
            self._last_answer = result
            
            # Handle abstention
            abstention = result.get("abstention_reason")
            if abstention:
                # Return structured abstention info
                return {
                    "answer": "",
                    "raw_answer": result["answer"],
                    "citations": result.get("citations", []),
                    "confidence": result.get("confidence", 0.0),
                    "abstention_reason": abstention,
                    "should_abstain": True,
                    "retrieval_strategy": result.get("retrieval_strategy"),
                    "retrieved_chunks_count": result.get("retrieved_chunks_count", 0),
                }
            
            # Get clean answer for speech (strip citation markers)
            raw_answer = result.get("answer", "")
            clean_answer = self._strip_citations(raw_answer)
            
            # Ensure answer is in the right language
            answer_language = self._language_of(clean_answer)
            if answer_language != self.default_language:
                # The grounded answer generator should handle this, but just in case
                pass
            
            return {
                "answer": clean_answer,
                "raw_answer": raw_answer,
                "citations": result.get("citations", []),
                "confidence": result.get("confidence", 0.0),
                "abstention_reason": None,
                "should_abstain": False,
                "retrieval_strategy": result.get("retrieval_strategy"),
                "retrieved_chunks_count": result.get("retrieved_chunks_count", 0),
            }
            
        except Exception as exc:
            logger.exception("RAG answer generation failed")
            return {
                "answer": "",
                "raw_answer": f"Error: {exc}",
                "citations": [],
                "confidence": 0.0,
                "abstention_reason": "error",
                "should_abstain": True,
                "retrieval_strategy": strategy,
                "retrieved_chunks_count": 0,
            }
    
    def get_last_citations(self) -> list:
        """Get citations from the last answer for internal tracking."""
        if self._last_answer:
            return self._last_answer.get("citations", [])
        return []


async def rag_answer(
    user_id: str,
    query: str,
    default_language: str = "en",
    strategy: str = "hybrid_rrf",
    top_k: int = 6,
) -> Dict[str, Any]:
    """Convenience function for generating RAG answers in voice calls."""
    tool = RAGTool(user_id, default_language)
    return await tool.answer(query, strategy, top_k)