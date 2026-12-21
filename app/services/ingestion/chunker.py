"""Generalized structure-aware text chunking for any uploaded document.

Splits text along natural structural boundaries (paragraphs -> lines ->
sentences -> words -> hard character fallback) and packs units up to
``chunk_size`` with boundary-aligned overlap. Preserves short definitions,
bullet lists, equations, and SQL/code blocks without slicing mid-word.
"""

import re
from typing import List


_MULTI_BLANK_RE = re.compile(r"\n{3,}")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9(\"\'\u201c])")
_HEADING_RE = re.compile(
    r"^(?:#{1,6}\s+.+|\d+(?:\.\d+)*[.)]?\s+[A-Z].+|[A-Z][.)]\s+[A-Z].+)$"
)


def _normalize_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip() for line in text.split("\n")]
    normalized = "\n".join(lines).strip()
    return _MULTI_BLANK_RE.sub("\n\n", normalized)


def _is_heading(line: str) -> bool:
    stripped = line.strip()
    if not stripped or len(stripped) > 90:
        return False
    if stripped.endswith((".", ",", ";", "?", "!")):
        return False
    if _HEADING_RE.match(stripped):
        return True
    alpha_chars = [c for c in stripped if c.isalpha()]
    if len(alpha_chars) >= 4 and len(stripped.split()) <= 8:
        if all(c.isupper() for c in alpha_chars):
            return True
    return False


def _hard_split_words(text: str, max_size: int) -> List[str]:
    words = text.split()
    if not words:
        return []

    parts: List[str] = []
    current = ""

    for word in words:
        if len(word) > max_size:
            if current:
                parts.append(current)
                current = ""
            for i in range(0, len(word), max_size):
                parts.append(word[i:i + max_size])
            continue

        candidate = f"{current} {word}" if current else word
        if len(candidate) <= max_size:
            current = candidate
        else:
            if current:
                parts.append(current)
            current = word

    if current:
        parts.append(current)

    return parts


def _split_oversized_unit(unit: str, max_size: int) -> List[str]:
    unit = unit.strip()
    if len(unit) <= max_size:
        return [unit] if unit else []

    # 1. Try line boundaries first (preserves lists, tables, code/SQL lines).
    lines = [line.strip() for line in unit.split("\n") if line.strip()]
    if len(lines) > 1:
        sub_units: List[str] = []
        for line in lines:
            if len(line) <= max_size:
                sub_units.append(line)
            else:
                sub_units.extend(_split_by_sentences(line, max_size))
        return sub_units

    # 2. Try sentence boundaries for a single long line/paragraph.
    return _split_by_sentences(unit, max_size)


def _split_by_sentences(text: str, max_size: int) -> List[str]:
    sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(text) if s.strip()]
    if len(sentences) <= 1:
        return _hard_split_words(text, max_size)

    units: List[str] = []
    for sentence in sentences:
        if len(sentence) <= max_size:
            units.append(sentence)
        else:
            units.extend(_hard_split_words(sentence, max_size))
    return units


def _build_overlap_units(units: List[str], overlap: int) -> List[str]:
    if overlap <= 0 or not units:
        return []

    kept: List[str] = []
    total = 0

    for unit in reversed(units):
        added = len(unit) + (1 if kept else 0)
        if kept and total + added > overlap:
            break
        if len(unit) > overlap and not kept:
            # Take a word-aligned tail of the single large unit.
            tail = unit[-overlap:]
            space_idx = tail.find(" ")
            if space_idx != -1 and space_idx < len(tail) - 1:
                tail = tail[space_idx + 1:]
            tail = tail.strip()
            if tail:
                kept.append(tail)
            break
        kept.append(unit)
        total += added

    kept.reverse()
    return kept


def chunk_text_structured(
    text: str,
    chunk_size: int = 700,
    overlap: int = 70,
) -> List[str]:
    """Chunk text along natural document boundaries with boundary-aligned overlap."""
    normalized = _normalize_text(text)
    if not normalized:
        return []

    if len(normalized) <= chunk_size:
        return [normalized]

    # Split into paragraph blocks separated by blank lines.
    raw_blocks = [block.strip() for block in normalized.split("\n\n") if block.strip()]

    units: List[str] = []
    for block in raw_blocks:
        if len(block) <= chunk_size:
            units.append(block)
        else:
            units.extend(_split_oversized_unit(block, chunk_size))

    if not units:
        return []

    chunks: List[str] = []
    current_units: List[str] = []
    current_len = 0
    active_heading: str | None = None

    def flush() -> None:
        if current_units:
            chunk = "\n\n".join(current_units).strip()
            if chunk:
                chunks.append(chunk)

    for unit in units:
        separator = 2 if current_units else 0
        if current_units and current_len + separator + len(unit) > chunk_size:
            flush()

            overlap_units = _build_overlap_units(current_units, overlap)

            # Avoid starting the next chunk with an orphaned overlap that leaves no room.
            overlap_len = sum(len(u) for u in overlap_units) + max(0, len(overlap_units) - 1) * 2
            while overlap_units and overlap_len + 2 + len(unit) > chunk_size:
                removed = overlap_units.pop(0)
                overlap_len -= len(removed) + (2 if overlap_units else 0)

            current_units = list(overlap_units)
            current_len = overlap_len

            # If we have an active heading not already in the overlap/unit, keep
            # context only when it fits comfortably inside the chunk budget.
            if (
                active_heading
                and active_heading not in unit
                and all(active_heading not in u for u in current_units)
                and current_len + len(active_heading) + 2 + len(unit) <= chunk_size
            ):
                current_units.insert(0, active_heading)
                current_len += len(active_heading) + (2 if len(current_units) > 1 else 0)

        current_units.append(unit)
        current_len += (2 if len(current_units) > 1 else 0) + len(unit)

        first_line = unit.split("\n", 1)[0].strip()
        if _is_heading(first_line):
            active_heading = first_line

    flush()
    return chunks
