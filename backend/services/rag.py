"""
RAG Service - Bridge between retrieval and LLM.
Formats retrieved context for the LLM.
"""

import logging
from typing import Optional

from backend.rag.retriever import retrieve_context

logger = logging.getLogger("rag.service")


RAG_SYSTEM_INSTRUCTION = """You are a helpful AI voice assistant.

Use the provided knowledge context to answer the user's question.

Rules:
- Prefer information from the provided context when the question is related to it.
- Do not invent facts that are not supported by the context.
- If the answer is not available in the context, clearly say that the available knowledge base does not contain enough information.
- Keep answers concise and natural because this is a voice assistant.
- Do not mention internal RAG, embeddings, FAISS, chunks, or vector databases to the user.
- The PDF is a temporary prototype knowledge source."""


def get_rag_context(user_query: str, top_k: int = 4) -> Optional[str]:
    """
    Retrieve relevant context for the user query and format it for the LLM.

    Args:
        user_query: The user's question
        top_k: Number of chunks to retrieve

    Returns:
        Formatted context string, or None if no relevant context found
    """
    logger.info(f"[RAG] Retrieving context for: '{user_query[:80]}...'")
    results = retrieve_context(user_query, top_k=top_k)

    if not results:
        logger.info("[RAG] No relevant context found")
        return None

    # Format context
    context_parts = []
    for i, result in enumerate(results, 1):
        context_parts.append(
            f"SOURCE: {result['source']}\n"
            f"PAGE: {result['page']}\n\n"
            f"{result['text']}"
        )

    formatted_context = "\n\n---\n\n".join(context_parts)
    logger.info(f"[RAG] Retrieved {len(results)} chunks, context length: {len(formatted_context)} chars")

    return formatted_context


def build_rag_messages(
    user_query: str,
    conversation_history: list[dict],
    system_prompt: str
) -> list[dict]:
    """
    Build messages for LLM with RAG context injected.

    Args:
        user_query: Current user question
        conversation_history: Previous conversation messages
        system_prompt: Base system prompt from config

    Returns:
        List of messages ready for LLM
    """
    # Get RAG context
    rag_context = get_rag_context(user_query)

    # Combine system prompt with RAG instruction
    combined_system_prompt = system_prompt.strip()
    if rag_context:
        combined_system_prompt += f"\n\n{RAG_SYSTEM_INSTRUCTION}\n\nKNOWLEDGE CONTEXT:\n{rag_context}"
    else:
        combined_system_prompt += f"\n\n{RAG_SYSTEM_INSTRUCTION}\n\n(No relevant knowledge context found for this query.)"

    # Build messages
    messages = [{"role": "system", "content": combined_system_prompt}]
    messages.extend(conversation_history)
    messages.append({"role": "user", "content": user_query})

    return messages