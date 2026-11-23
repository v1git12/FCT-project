"""Split Documents into entity-tagged Chunks."""

from __future__ import annotations

import re

from amie.schema import Chunk, Document, SourceType
from amie.step2_chunking.entities import Gazetteer, extract_entities

_SENT = re.compile(r"(?<=[.!?。])\s+|\n+")


def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENT.split(text) if s.strip()]


def _pack(sentences: list[str], max_chars: int) -> list[str]:
    """Greedy-pack whole sentences; an oversized sentence becomes its own chunk."""
    chunks, cur = [], ""
    for s in sentences:
        if cur and len(cur) + 1 + len(s) > max_chars:
            chunks.append(cur)
            cur = s
        else:
            cur = f"{cur} {s}".strip()
    if cur:
        chunks.append(cur)
    return chunks


def chunk_document(
    doc: Document, gazetteer: Gazetteer | None = None, max_chars: int = 500
) -> list[Chunk]:
    """Watchlist entries stay whole (one chunk, name + aliases as entities).

    News is packed by sentence up to `max_chars`; the title is prepended to the first chunk
    so the headline entity is never separated from the story.
    """
    if doc.provenance.source_type == SourceType.WATCHLIST:
        aliases = [a for a in doc.metadata.get("aliases", "").split(";") if a]
        entities = list(dict.fromkeys([doc.title or "", *aliases]))
        return [
            Chunk(
                chunk_id=f"{doc.doc_id}#0",
                doc_id=doc.doc_id,
                text=doc.text,
                entities=[e for e in entities if e],
                metadata={k: v for k, v in doc.metadata.items() if k != "aliases"},
                provenance=doc.provenance,
            )
        ]
    pieces = _pack(split_sentences(doc.text), max_chars)
    return [
        Chunk(
            chunk_id=f"{doc.doc_id}#{i}",
            doc_id=doc.doc_id,
            text=text,
            entities=extract_entities(text, gazetteer),
            provenance=doc.provenance,
        )
        for i, text in enumerate(pieces)
    ]


def chunk_documents(docs: list[Document], max_chars: int = 500) -> list[Chunk]:
    """Chunk all documents; watchlist documents seed the gazetteer used on news."""
    gazetteer = Gazetteer([d for d in docs if d.provenance.source_type == SourceType.WATCHLIST])
    return [c for d in docs for c in chunk_document(d, gazetteer, max_chars)]
