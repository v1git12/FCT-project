"""Hybrid retrieval (lexical + vector, rank-fused) plus graph evidence, with explanations.

`screen()` returns *candidates for analyst review*. It never confirms or clears a match:
an empty result means "no candidate found", not "client is clean".
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field

from amie.schema import PIPELINE_VERSION, SourceType
from amie.step3_tokenization import name_key
from amie.step5_indexing import DualIndex
from amie.step6_hybrid.graph import EntityGraph

RRF_K = 60
MatchType = Literal["exact_normalised", "close_variant", "partial"]


def _trigrams(key: str) -> set[str]:
    s = f" {' '.join(sorted(key.split()))} "  # token order does not matter
    return {s[i : i + 3] for i in range(len(s) - 2)}


def name_similarity(a: str, b: str) -> float:
    """Dice coefficient over character trigrams of the normalised, token-sorted names."""
    ka, kb = name_key(a), name_key(b)
    if not ka or not kb:
        return 0.0
    if sorted(ka.split()) == sorted(kb.split()):
        return 1.0
    ta, tb = _trigrams(ka), _trigrams(kb)
    return 2 * len(ta & tb) / (len(ta) + len(tb))


def rrf(rankings: dict[str, list[tuple[str, float]]]) -> dict[str, float]:
    """Reciprocal rank fusion: scores from different retrievers are not comparable, ranks are."""
    fused: dict[str, float] = {}
    for hits in rankings.values():
        for rank, (cid, _score) in enumerate(hits, start=1):
            fused[cid] = fused.get(cid, 0.0) + 1.0 / (RRF_K + rank)
    return fused


class Evidence(BaseModel):
    chunk_id: str
    source: str
    source_type: SourceType
    snippet: str
    retrieved: bool  # also surfaced by lexical/vector retrieval for this query


class ScreeningHit(BaseModel):
    entity: str
    on_watchlist: bool
    list_entry: str | None = None  # doc_id of the watchlist entry
    list_metadata: dict[str, str] = Field(default_factory=dict)  # program, type, ...
    matched_name: str  # the name or alias that matched the query best
    similarity: float
    match_type: MatchType
    adverse_media: list[Evidence] = Field(default_factory=list)
    related_entities: list[str] = Field(default_factory=list)
    explanation: str
    disposition: str = "REVIEW_REQUIRED"


class ScreeningResult(BaseModel):
    query: str
    query_key: str
    status: Literal["candidates", "no_candidates"]
    hits: list[ScreeningHit]
    audit: dict[str, str | float | int]


class HybridEngine:
    def __init__(self, index: DualIndex, graph: EntityGraph) -> None:
        self.index, self.graph = index, graph

    @classmethod
    def from_index(cls, index: DualIndex) -> HybridEngine:
        return cls(index, EntityGraph.from_chunks(list(index.chunks.values())))

    def screen(
        self, name: str, k: int = 5, threshold: float = 0.6, depth: int = 20
    ) -> ScreeningResult:
        ranked = self.index.search(name, depth)
        fused = rrf(ranked)
        retrieved = set(fused)
        seen_nodes: dict[str, float] = {}
        for cid in sorted(fused, key=fused.get, reverse=True):  # type: ignore[arg-type]
            for key in self.graph._chunk_entities.get(cid, []):
                seen_nodes[key] = max(seen_nodes.get(key, 0.0), fused[cid])

        hits: list[tuple[float, float, ScreeningHit]] = []
        for key, fscore in seen_nodes.items():
            node = self.graph.nodes[key]
            matched, sim = max(
                ((orig, name_similarity(name, orig)) for orig in node.names.values()),
                key=lambda t: t[1],
            )
            if sim < threshold:
                continue
            entries = [c for c in node.chunk_ids if self._is_watchlist(c)]
            media = [
                Evidence(
                    chunk_id=c,
                    source=self.index.chunks[c].provenance.source,
                    source_type=self.index.chunks[c].provenance.source_type,
                    snippet=self.index.chunks[c].text[:160],
                    retrieved=c in retrieved,
                )
                for c in node.chunk_ids
                if not self._is_watchlist(c)
            ]
            mtype: MatchType = (
                "exact_normalised" if sim == 1.0 else "close_variant" if sim >= 0.85 else "partial"
            )
            related = [r for r in self.graph.neighbors(node.display, 1) if r != node.display]
            hit = ScreeningHit(
                entity=node.display,
                on_watchlist=node.on_watchlist,
                list_entry=self.index.chunks[entries[0]].doc_id if entries else None,
                list_metadata=self.index.chunks[entries[0]].metadata if entries else {},
                matched_name=matched,
                similarity=round(sim, 3),
                match_type=mtype,
                adverse_media=media[:5],
                related_entities=related,
                explanation=self._explain(name, node.display, node.on_watchlist, matched, sim,
                                          mtype, len(media), related),
            )
            hits.append((sim, fscore, hit))
        hits.sort(key=lambda t: (-t[0], -t[1], t[2].entity))
        out = [h for _, _, h in hits[:k]]
        return ScreeningResult(
            query=name,
            query_key=name_key(name),
            status="candidates" if out else "no_candidates",
            hits=out,
            audit={
                "screened_at": datetime.now(UTC).isoformat(),
                "pipeline_version": PIPELINE_VERSION,
                "embedding_model": self.index.embedder.name,
                "similarity_threshold": threshold,
                "retrieval_depth": depth,
                "chunks_indexed": len(self.index.chunks),
            },
        )

    def _is_watchlist(self, chunk_id: str) -> bool:
        return self.index.chunks[chunk_id].provenance.source_type == SourceType.WATCHLIST

    @staticmethod
    def _explain(query, entity, on_list, matched, sim, mtype, n_media, related) -> str:
        how = {
            "exact_normalised": "identical after normalisation (case, accents, script, spelling)",
            "close_variant": "a close spelling/script variant",
            "partial": "only a partial name match",
        }[mtype]
        where = "a watchlist entry" if on_list else "adverse media only (not on any loaded list)"
        parts = [
            f"'{query}' vs '{matched}': {how}, similarity {sim:.2f}.",
            f"Entity '{entity}' is {where}.",
            f"{n_media} adverse-media chunk(s) mention it.",
        ]
        if related:
            parts.append("Co-mentioned: " + ", ".join(related) + ".")
        parts.append("Candidate only: analyst review required.")
        return " ".join(parts)
