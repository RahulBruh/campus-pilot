"""Split page-aware text into overlapping chunks on paragraph / sentence boundaries."""

import re
from dataclasses import dataclass, field


@dataclass
class Chunk:
    index: int
    content: str
    metadata: dict = field(default_factory=dict)


def normalize_text(text: str) -> str:
    text = text.replace("\x00", "")
    text = re.sub(r"[ \t\f\v]+", " ", text)
    text = re.sub(r"-\n(?=[a-z])", "", text)  # re-join words hyphenated across lines
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _split_units(text: str, max_chars: int) -> list[str]:
    """Paragraphs, falling back to sentences, falling back to hard cuts."""
    units: list[str] = []
    for para in re.split(r"\n\s*\n", text):
        para = para.strip()
        if not para:
            continue
        if len(para) <= max_chars:
            units.append(para)
            continue
        for sent in re.split(r"(?<=[.!?])\s+", para):
            while len(sent) > max_chars:
                units.append(sent[:max_chars])
                sent = sent[max_chars:]
            if sent:
                units.append(sent)
    return units


def chunk_pages(pages: list[str], size: int = 3000, overlap: int = 400) -> list[Chunk]:
    """pages: text per page. Chunks carry page_start/page_end (1-indexed) metadata."""
    if overlap >= size:
        raise ValueError("overlap must be smaller than size")
    units = [(u, n) for n, page in enumerate(pages, start=1) for u in _split_units(normalize_text(page), size)]

    chunks: list[Chunk] = []
    buf: list[tuple[str, int]] = []
    has_new = False  # buffer holds at least one unit not yet emitted

    def length(items: list[tuple[str, int]]) -> int:
        return sum(len(u) for u, _ in items) + 2 * max(0, len(items) - 1)

    def emit() -> None:
        content = "\n\n".join(u for u, _ in buf)
        pages_in = [p for _, p in buf]
        chunks.append(
            Chunk(
                index=len(chunks),
                content=content,
                metadata={"page_start": min(pages_in), "page_end": max(pages_in), "char_count": len(content)},
            )
        )

    for unit in units:
        if buf and length(buf + [unit]) > size:
            emit()
            tail: list[tuple[str, int]] = []
            for item in reversed(buf):
                if length([item] + tail) > overlap:
                    break
                tail.insert(0, item)
            buf = tail if length(tail + [unit]) <= size else []
        buf.append(unit)
        has_new = True
        if length(buf) > size:  # single oversized unit can't happen after _split_units, but be safe
            emit()
            buf, has_new = [], False
    if buf and has_new:
        emit()
    return chunks
