"""
Corpus loading and chunking.

Chunking strategy: section-aware. Markdown '## ' headers define semantic
boundaries, so we split there first and only fall back to size-based splitting
when a section exceeds MAX_TOKENS. This keeps a retrieved chunk readable as a
standalone answer, which matters for citation quality.

Every chunk carries its provenance (doc_id, title, section, source_url) so the
UI can show a real citation instead of a decorative one.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, asdict, field
from pathlib import Path

CORPUS_DIR = Path(__file__).resolve().parent.parent / "data" / "corpus"

MAX_WORDS = 220      # approx 300 tokens
OVERLAP_WORDS = 40


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    doc_title: str
    section: str
    text: str
    source_name: str = ""
    source_url: str = ""
    topic: str = ""
    priority: str = ""
    meta: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)

    @property
    def embed_text(self) -> str:
        """Prefixing the titles gives the embedder topical anchoring that a bare
        section body often lacks (e.g. a 'Limits' section mentions no disease)."""
        return f"{self.doc_title} | {self.section}\n{self.text}"


def _parse_front_matter(raw: str) -> tuple[dict, str]:
    if not raw.startswith("---"):
        return {}, raw
    parts = raw.split("---", 2)
    if len(parts) < 3:
        return {}, raw
    meta: dict = {}
    for line in parts[1].strip().splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta, parts[2]


def _split_sections(body: str) -> list[tuple[str, str]]:
    pattern = re.compile(r"^##\s+(.*)$", re.MULTILINE)
    matches = list(pattern.finditer(body))
    if not matches:
        return [("Overview", body.strip())]
    sections = []
    for i, m in enumerate(matches):
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(body)
        text = body[start:end].strip()
        if text:
            sections.append((m.group(1).strip(), text))
    return sections


def _window(text: str) -> list[str]:
    words = text.split()
    if len(words) <= MAX_WORDS:
        return [text]
    out, step = [], MAX_WORDS - OVERLAP_WORDS
    for i in range(0, len(words), step):
        piece = words[i : i + MAX_WORDS]
        if len(piece) < 30 and out:
            break
        out.append(" ".join(piece))
    return out


def load_chunks(corpus_dir: Path | str = CORPUS_DIR) -> list[Chunk]:
    corpus_dir = Path(corpus_dir)
    chunks: list[Chunk] = []
    for path in sorted(corpus_dir.glob("*.md")):
        meta, body = _parse_front_matter(path.read_text(encoding="utf-8"))
        doc_id = meta.get("doc_id", path.stem)
        for section, section_text in _split_sections(body):
            for j, piece in enumerate(_window(section_text)):
                slug = re.sub(r"[^a-z0-9]+", "-", section.lower()).strip("-")
                chunks.append(
                    Chunk(
                        chunk_id=f"{doc_id}::{slug}::{j}",
                        doc_id=doc_id,
                        doc_title=meta.get("title", doc_id),
                        section=section,
                        text=" ".join(piece.split()),
                        source_name=meta.get("source_name", ""),
                        source_url=meta.get("source_url", ""),
                        topic=meta.get("topic", ""),
                        priority=meta.get("priority", ""),
                        meta=meta,
                    )
                )
    return chunks


if __name__ == "__main__":
    cs = load_chunks()
    print(f"{len(cs)} chunks from {len(set(c.doc_id for c in cs))} documents")
    wc = [len(c.text.split()) for c in cs]
    print(f"words per chunk: min {min(wc)} / mean {sum(wc)//len(wc)} / max {max(wc)}")
    for c in cs[:3]:
        print(f"  {c.chunk_id}  ({len(c.text.split())}w)")
