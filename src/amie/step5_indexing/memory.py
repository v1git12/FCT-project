"""In-memory lexical (BM25) and vector (brute-force cosine) stores, plus the dual index.

These implement the `amie.stores` Protocols and are exact, deterministic and fine up to
roughly 100k chunks. OpenSearch/Qdrant adapters replace them behind the same interfaces.
"""

from __future__ import annotations

import heapq
import math
from collections import Counter

from amie.schema import Chunk, EmbeddedChunk
from amie.step3_tokenization import name_key, tokenize
from amie.step4_embedding import Embedder, embed_query


def index_tokens(text: str, entities: list[str]) -> list[str]:
    """Tokens for lexical indexing/querying: Step 3 tokens plus one `e:` token per entity."""
    keys = dict.fromkeys(name_key(e) for e in entities)
    return tokenize(text) + [f"e:{k}" for k in keys if k]


class InMemoryLexicalStore:
    K1, B = 1.5, 0.75

    def __init__(self) -> None:
        self._postings: dict[str, dict[str, int]] = {}
        self._doc_tokens: dict[str, Counter[str]] = {}

    def _remove(self, chunk_id: str) -> None:
        for tok in self._doc_tokens.pop(chunk_id, {}):
            self._postings[tok].pop(chunk_id, None)
            if not self._postings[tok]:
                del self._postings[tok]

    def index(self, chunks: list[EmbeddedChunk]) -> None:
        for ec in chunks:
            c = ec.chunk
            self._remove(c.chunk_id)  # re-indexing replaces: idempotent
            counts = Counter(index_tokens(c.text, c.entities))
            self._doc_tokens[c.chunk_id] = counts
            for tok, n in counts.items():
                self._postings.setdefault(tok, {})[c.chunk_id] = n

    def search(
        self, query: str, k: int, entities: list[str] | None = None
    ) -> list[tuple[str, float]]:
        n_docs = len(self._doc_tokens)
        if not n_docs:
            return []
        avg_len = sum(sum(c.values()) for c in self._doc_tokens.values()) / n_docs
        scores: dict[str, float] = {}
        for tok in set(index_tokens(query, entities if entities is not None else [query])):
            posting = self._postings.get(tok)
            if not posting:
                continue
            idf = math.log(1 + (n_docs - len(posting) + 0.5) / (len(posting) + 0.5))
            for cid, tf in posting.items():
                dl = sum(self._doc_tokens[cid].values())
                norm = tf + self.K1 * (1 - self.B + self.B * dl / avg_len)
                scores[cid] = scores.get(cid, 0.0) + idf * tf * (self.K1 + 1) / norm
        return heapq.nlargest(k, scores.items(), key=lambda kv: (kv[1], kv[0]))


class InMemoryVectorStore:
    def __init__(self) -> None:
        self._vecs: dict[str, list[float]] = {}
        self.model: str | None = None
        self.dim: int | None = None

    def upsert(self, chunks: list[EmbeddedChunk]) -> None:
        """Validate the whole batch first so a bad batch never half-indexes."""
        model = self.model or (chunks[0].model if chunks else None)
        dim = self.dim or (len(chunks[0].vector) if chunks else None)
        for ec in chunks:
            if ec.model != model or len(ec.vector) != dim:
                raise ValueError(
                    f"index holds {model}/{dim}; refusing {ec.model}/{len(ec.vector)}"
                )
        self.model, self.dim = model, dim
        for ec in chunks:
            self._vecs[ec.chunk.chunk_id] = ec.vector

    def search(self, vector: list[float], k: int) -> list[tuple[str, float]]:
        if not any(vector):
            return []
        scored = (
            (cid, sum(a * b for a, b in zip(v, vector, strict=True)))
            for cid, v in self._vecs.items()
        )
        return heapq.nlargest(k, scored, key=lambda kv: (kv[1], kv[0]))


class DualIndex:
    """Lexical + vector index over the same chunks, with chunk lookup for result display."""

    def __init__(self, embedder: Embedder) -> None:
        self.embedder = embedder
        self.lexical = InMemoryLexicalStore()
        self.vector = InMemoryVectorStore()
        self.chunks: dict[str, Chunk] = {}

    def add(self, embedded: list[EmbeddedChunk]) -> None:
        if any(e.model != self.embedder.name for e in embedded):
            raise ValueError(f"chunks were not embedded with {self.embedder.name}")
        self.vector.upsert(embedded)  # validates first, so a bad batch never half-indexes
        self.lexical.index(embedded)
        self.chunks.update({e.chunk.chunk_id: e.chunk for e in embedded})

    def search(self, text: str, k: int = 5) -> dict[str, list[tuple[str, float]]]:
        return {
            "lexical": self.lexical.search(text, k),
            "vector": self.vector.search(embed_query(self.embedder, text), k),
        }
