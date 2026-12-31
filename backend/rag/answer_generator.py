"""Evidence-grounded extractive answer generator (no fabricated LLM claims).

Hardware note: Running a large local LLM on an 8 GB Intel Core i3 CPU is impractical.
This module explicitly operates in transparent `extractive_retrieval` mode, synthesizing
concise grounded responses directly from retrieved agricultural documents with citations.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from backend.rag.retriever import RetrievedChunk

SYSTEM_PROMPT = (
    "You are the AgriSense AI agricultural knowledge assistant. Answer ONLY using retrieved "
    "agricultural extension documents. Never invent pesticide dosages, fertilizer quantities, "
    "treatment schedules, or safety instructions. Distinguish general guidance from "
    "crop-specific recommendations. Say clearly when the knowledge base lacks enough "
    "information. Ask for missing crop, location, soil, or symptom details when needed. "
    "Never present retrieval similarity scores as answer confidence."
)

# Keywords indicating the user might need local/specific context we shouldn't guess
DOSAGE_RISK_PATTERN = re.compile(r"\b(dosage|dose|how much|ml|grams?|kg/ha|spray rate|quantity|schedule)\b", re.I)


@dataclass
class SourceCitation:
    title: str
    publisher: str
    source_url: str
    document_name: str
    category: str
    page_number: int | None


@dataclass
class GeneratedAnswer:
    answer: str
    sources: list[SourceCitation]
    insufficient_information: bool
    generation_mode: str = "extractive_retrieval"
    follow_up_questions: list[str] | None = None


def _unique_citations(chunks: list[RetrievedChunk]) -> list[SourceCitation]:
    seen: set[tuple[str, int | None]] = set()
    citations: list[SourceCitation] = []
    for ch in chunks:
        doc_name = ch.metadata.get("document_name", "unknown")
        key = (doc_name, ch.page_number)
        if key in seen:
            continue
        seen.add(key)
        citations.append(
            SourceCitation(
                title=ch.metadata.get("title", doc_name),
                publisher=ch.metadata.get("publisher", "Unspecified"),
                source_url=ch.metadata.get("source_url", ""),
                document_name=doc_name,
                category=ch.metadata.get("category", "general"),
                page_number=ch.page_number,
            )
        )
    return citations


def _tokenize(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]{3,}", text.lower()) if w not in {"the", "and", "for", "with", "what", "how", "can", "are", "you", "this", "that", "from"}}


def _select_best_sentences(question: str, chunks: list[RetrievedChunk], max_sentences: int = 5) -> list[str]:
    q_tokens = _tokenize(question)
    candidates: list[tuple[float, str]] = []
    seen_norm: set[str] = set()

    for rank, ch in enumerate(chunks):
        # Break chunks into readable sentences or bullet points
        raw_parts = re.split(r"(?<=[.!?])\s+|\s-\s+", ch.text)
        for part in raw_parts:
            sent = part.strip(" -•\n\t")
            if len(sent) < 25:
                continue
            norm = sent.lower()
            if norm in seen_norm:
                continue
            seen_norm.add(norm)
            s_tokens = _tokenize(sent)
            overlap = len(q_tokens & s_tokens) / max(len(q_tokens), 1)
            # Combine lexical overlap with retriever ranking (never exposed as "confidence")
            score = overlap + max(0.0, 0.35 - rank * 0.08)
            candidates.append((score, sent))

    candidates.sort(key=lambda x: x[0], reverse=True)
    return [s for _, s in candidates[:max_sentences]]


def generate_grounded_answer(
    question: str,
    chunks: list[RetrievedChunk],
    crop: str | None = None,
    location: str | None = None,
) -> GeneratedAnswer:
    """Build a transparent, citation-backed extractive answer from retrieved chunks."""
    if not chunks:
        prompts = [
            "Which crop and growth stage are you asking about?",
            "What location or climate conditions apply to your field?",
            "If checking a plant issue, what visible symptoms or soil test results do you have?",
        ]
        return GeneratedAnswer(
            answer=(
                "The current AgriSense AI knowledge base does not contain enough information to "
                "answer this question reliably. Try rephrasing with agricultural keywords or add "
                "verified ICAR/TNAU PDFs to `data/knowledge_base/` and rebuild the index."
            ),
            sources=[],
            insufficient_information=True,
            generation_mode="extractive_retrieval",
            follow_up_questions=prompts,
        )

    selected = _select_best_sentences(question, chunks, max_sentences=5)
    if not selected:
        selected = [chunks[0].text[:400].strip()]

    lines = [
        "Based on the retrieved agricultural extension references (general guidance — verify locally):",
        "",
    ]
    for sent in selected:
        lines.append(f"• {sent}")

    follow_ups: list[str] = []
    if not crop:
        follow_ups.append("Which specific crop are you growing?")
    if not location:
        follow_ups.append("What is your region or local climate?")

    if DOSAGE_RISK_PATTERN.search(question):
        lines.extend(
            [
                "",
                "Important safety note: Exact fertilizer quantities, pesticide dosages, or spray "
                "schedules are NOT provided here. Always confirm rates from a recent soil test, "
                "official product label, or local Krishi Vigyan Kendra (KVK) / extension officer.",
            ]
        )

    if follow_ups:
        lines.extend(
            [
                "",
                "For more tailored guidance, you may also share: " + " ".join(follow_ups),
            ]
        )

    lines.extend(
        [
            "",
            "Note: This response is generated in transparent extractive-retrieval mode (no local "
            "LLM). Retrieving a reference does not guarantee it fits your exact field conditions.",
        ]
    )

    return GeneratedAnswer(
        answer="\n".join(lines),
        sources=_unique_citations(chunks),
        insufficient_information=False,
        generation_mode="extractive_retrieval",
        follow_up_questions=follow_ups or None,
    )
