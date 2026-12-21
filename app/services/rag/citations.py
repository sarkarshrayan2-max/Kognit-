"""Generalized citation validation and lightweight grounding checks.

Validates course and web citation metadata before returning/persisting it
(no broken ``#page=?`` links, empty URLs, or silent missing metadata), and
computes a fast, deterministic sentence-to-source support ratio with zero
extra LLM calls.
"""

import re
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import urlparse


_STOPWORDS: Set[str] = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
    "of", "in", "on", "for", "to", "and", "or", "but", "if", "then", "else",
    "that", "this", "these", "those", "with", "from", "by", "as", "at",
    "into", "it", "its", "they", "their", "them", "we", "our", "you", "your",
    "can", "could", "will", "would", "shall", "should", "may", "might", "must",
    "has", "have", "had", "do", "does", "did", "not", "no", "also", "such",
    "more", "most", "some", "any", "each", "both", "between", "about", "which",
    "what", "when", "where", "why", "how", "who", "used", "using", "use",
}

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
_TOKEN_RE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_\-]*")


def _parse_valid_page(value: Any) -> Optional[int]:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value >= 1 else None
    text = str(value).strip()
    if text.isdigit():
        parsed = int(text)
        return parsed if parsed >= 1 else None
    return None


def _is_valid_http_url(url: str) -> bool:
    if not url:
        return False
    parsed = urlparse(url)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _extract_score(chunk: Dict[str, Any], metadata: Dict[str, Any]) -> float:
    if "rerank_score" in metadata and metadata["rerank_score"] is not None:
        return round(float(metadata["rerank_score"]), 4)
    if "rerank_score" in chunk and chunk["rerank_score"] is not None:
        return round(float(chunk["rerank_score"]), 4)
    return round(float(chunk.get("score", 0.0)), 4)


def build_validated_citations(
    routed_context: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Construct validated citation entries from routed course/web chunks."""
    citations: List[Dict[str, Any]] = []

    for chunk in routed_context:
        text = str(chunk.get("text", "")).strip()
        if not text:
            continue

        metadata = chunk.get("metadata") or {}
        source_type = str(metadata.get("source_type", "course")).strip().lower()
        source = str(metadata.get("source") or "Course Document").strip()
        document_id = str(metadata.get("document_id") or "").strip()
        issues: List[str] = []
        url = ""
        page: Any = metadata.get("page")

        if source_type == "course":
            valid_page = _parse_valid_page(page)
            if valid_page is None:
                issues.append("missing_or_invalid_page")
                page = None
            else:
                page = valid_page

            if not document_id:
                issues.append("missing_document_id")
            elif valid_page is not None:
                url = f"/documents/files/{document_id}#page={valid_page}"
            else:
                url = f"/documents/files/{document_id}"

        elif source_type == "web":
            raw_url = str(metadata.get("url") or "").strip()
            if _is_valid_http_url(raw_url):
                url = raw_url
            else:
                issues.append("missing_or_invalid_url")
            page = "Web"
        else:
            issues.append("unknown_source_type")

        citations.append(
            {
                "source": source,
                "page": page,
                "score": _extract_score(chunk, metadata),
                "excerpt": text[:400] + ("..." if len(text) > 400 else ""),
                "source_type": source_type,
                "document_id": document_id,
                "url": url,
                "metadata_valid": len(issues) == 0,
                "validation_issues": issues,
            }
        )

    return citations


def _content_tokens(text: str) -> Set[str]:
    return {
        tok.lower()
        for tok in _TOKEN_RE.findall(text)
        if len(tok) > 2 and tok.lower() not in _STOPWORDS
    }


def estimate_grounding(
    answer: str,
    context_chunks: List[Dict[str, Any]],
    min_token_overlap: float = 0.25,
) -> Dict[str, Any]:
    """Fast deterministic check estimating how well answer sentences align
    with retrieved evidence tokens (no extra LLM call)."""
    answer = (answer or "").strip()
    if not answer or not context_chunks:
        return {
            "support_ratio": 0.0,
            "supported_sentences": 0,
            "total_sentences": 0,
        }

    evidence_tokens: Set[str] = set()
    for chunk in context_chunks:
        evidence_tokens |= _content_tokens(str(chunk.get("text", "")))

    sentences = [
        s.strip()
        for s in _SENTENCE_SPLIT_RE.split(answer)
        if len(s.strip()) >= 20
    ]

    supported = 0
    evaluated = 0
    for sentence in sentences:
        tokens = _content_tokens(sentence)
        if len(tokens) < 3:
            continue
        evaluated += 1
        overlap = len(tokens & evidence_tokens) / len(tokens)
        if overlap >= min_token_overlap:
            supported += 1

    if evaluated == 0:
        return {
            "support_ratio": 1.0,
            "supported_sentences": 0,
            "total_sentences": 0,
        }

    return {
        "support_ratio": round(supported / evaluated, 4),
        "supported_sentences": supported,
        "total_sentences": evaluated,
    }
