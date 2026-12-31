import logging

from fastapi import APIRouter, Depends, HTTPException, status

from backend.app.core.rate_limit import enforce_rate_limit
from backend.app.schemas.assistant import (
    AssistantChatRequest,
    AssistantChatResponse,
    AssistantCitation,
    AssistantHealthResponse,
    AssistantSourceEntry,
    AssistantSourcesResponse,
)
from backend.rag.rag_service import RAGService, get_rag_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/assistant", tags=["AI Farming Assistant (RAG)"])


@router.get("/health", response_model=AssistantHealthResponse, summary="Inspect RAG index and retriever readiness")
def assistant_health(rag: RAGService = Depends(get_rag_service)) -> AssistantHealthResponse:
    status_data = rag.health_status()
    return AssistantHealthResponse(
        ready=status_data["ready"],
        embedding_model=status_data["embedding_model"],
        vector_store=status_data["vector_store"],
        generation_mode=status_data["generation_mode"],
        llm_available=status_data["llm_available"],
        documents_indexed=status_data["documents_indexed"],
        chunks_indexed=status_data["chunks_indexed"],
        min_similarity=status_data["min_similarity"],
        top_k=status_data["top_k"],
        error=status_data["error"],
    )


@router.get("/sources", response_model=AssistantSourcesResponse, summary="List indexed agricultural knowledge sources")
def assistant_sources(rag: RAGService = Depends(get_rag_service)) -> AssistantSourcesResponse:
    entries = [AssistantSourceEntry(**item) for item in rag.list_sources()]
    return AssistantSourcesResponse(count=len(entries), sources=entries)


@router.post(
    "/chat",
    response_model=AssistantChatResponse,
    summary="Ask a grounded agricultural question",
    dependencies=[Depends(enforce_rate_limit)],
)
def assistant_chat(
    payload: AssistantChatRequest,
    rag: RAGService = Depends(get_rag_service),
) -> AssistantChatResponse:
    """Answer using retrieved verified agricultural documents (extractive retrieval mode)."""
    if not rag.is_ready:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Agricultural knowledge index is not built or loaded yet. "
                "Run `.venv/bin/python scripts/build_rag_index.py` to build the FAISS index."
            ),
        )

    try:
        generated, conv_id = rag.ask(
            question=payload.question.strip(),
            crop=payload.crop.strip() if payload.crop else None,
            location=payload.location.strip() if payload.location else None,
            conversation_id=payload.conversation_id,
            top_k=payload.top_k,
        )
    except Exception as exc:
        logger.exception("RAG assistant query failed.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Assistant could not process this question.",
        ) from exc

    return AssistantChatResponse(
        conversation_id=conv_id,
        answer=generated.answer,
        sources=[
            AssistantCitation(
                title=s.title,
                publisher=s.publisher,
                source_url=s.source_url,
                document_name=s.document_name,
                category=s.category,
                page_number=s.page_number,
            )
            for s in generated.sources
        ],
        insufficient_information=generated.insufficient_information,
        generation_mode=generated.generation_mode,
        follow_up_questions=generated.follow_up_questions,
    )
