import hashlib
import re
from dataclasses import dataclass

# ~500-1000 tokens => roughly 2000-4000 characters
TARGET_CHUNK_CHARS = 3000
OVERLAP_CHARS = 300
MIN_CHUNK_CHARS = 40

_HEADING_RE = re.compile(r"^#{1,6}\s", re.MULTILINE)


@dataclass(frozen=True)
class TextChunk:
    text: str
    chunk_hash: str


def _hash_text(text: str) -> str:
    return hashlib.sha256(text.strip().lower().encode("utf-8")).hexdigest()


def _split_on_headings(text: str) -> list[str]:
    """Split markdown-ish text on headings, keeping the heading with its body."""
    positions = [m.start() for m in _HEADING_RE.finditer(text)]
    if not positions:
        return [text]
    sections: list[str] = []
    if positions[0] > 0:
        sections.append(text[: positions[0]])
    for i, start in enumerate(positions):
        end = positions[i + 1] if i + 1 < len(positions) else len(text)
        sections.append(text[start:end])
    return sections


def _split_long(section: str) -> list[str]:
    if len(section) <= TARGET_CHUNK_CHARS:
        return [section]
    pieces: list[str] = []
    start = 0
    while start < len(section):
        end = start + TARGET_CHUNK_CHARS
        if end < len(section):
            # try to break on a paragraph or line boundary near the target
            window = section[start:end]
            break_at = max(window.rfind("\n\n"), window.rfind("\n"))
            if break_at > TARGET_CHUNK_CHARS // 2:
                end = start + break_at
        pieces.append(section[start:end])
        if end >= len(section):
            break
        start = max(end - OVERLAP_CHARS, start + 1)
    return pieces


def chunk_text(text: str) -> list[TextChunk]:
    """Chunk text into heading-aware, overlapping pieces with dedupe hashes."""
    if not text or not text.strip():
        return []
    chunks: list[TextChunk] = []
    seen: set[str] = set()
    for section in _split_on_headings(text):
        for piece in _split_long(section):
            cleaned = piece.strip()
            if len(cleaned) < MIN_CHUNK_CHARS:
                continue
            chunk_hash = _hash_text(cleaned)
            if chunk_hash in seen:
                continue
            seen.add(chunk_hash)
            chunks.append(TextChunk(text=cleaned, chunk_hash=chunk_hash))
    return chunks
