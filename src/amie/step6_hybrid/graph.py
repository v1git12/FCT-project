"""In-memory entity graph: entities <-> chunks, with alias and variant resolution.

Implements the `GraphStore` protocol. Watchlist chunks define canonical entities (first entity
is the listed name, the rest are aliases); other entity mentions are resolved onto them when
the normalised key equals a name/alias or is a 2+ token subset of one (fixes Step 2's
"Acme Shell Holdings" vs "Acme Shell Holdings Ltd" duplicates).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from amie.schema import Chunk, SourceType
from amie.step3_tokenization import name_key


@dataclass
class EntityNode:
    key: str
    display: str
    on_watchlist: bool = False
    names: dict[str, str] = field(default_factory=dict)  # name key -> original spelling
    chunk_ids: list[str] = field(default_factory=list)


class EntityGraph:
    def __init__(self) -> None:
        self.nodes: dict[str, EntityNode] = {}
        self._name_to_node: dict[str, str] = {}  # any name/alias key -> canonical node key
        self._chunk_entities: dict[str, list[str]] = {}  # chunk_id -> node keys

    def register_watchlist(self, chunk: Chunk) -> None:
        if not chunk.entities:
            return
        canonical = name_key(chunk.entities[0])
        node = self.nodes.setdefault(
            canonical, EntityNode(canonical, chunk.entities[0], on_watchlist=True)
        )
        node.on_watchlist = True
        for name in chunk.entities:
            k = name_key(name)
            node.names[k] = name
            self._name_to_node[k] = canonical
        self._link(chunk.chunk_id, [canonical])

    def _resolve(self, name: str) -> str | None:
        k = name_key(name)
        if not k:
            return None
        if k in self._name_to_node:
            return self._name_to_node[k]
        toks = set(k.split())
        if len(toks) >= 2:
            for known, node_key in self._name_to_node.items():
                kt = set(known.split())
                if len(kt) >= 2 and (toks <= kt or kt <= toks):
                    return node_key
        node = self.nodes.setdefault(k, EntityNode(k, name))
        node.names[k] = name
        self._name_to_node[k] = k
        return node.key

    def _link(self, chunk_id: str, keys: list[str]) -> None:
        keys = list(dict.fromkeys(keys))
        self._chunk_entities[chunk_id] = keys
        for k in keys:
            if chunk_id not in self.nodes[k].chunk_ids:
                self.nodes[k].chunk_ids.append(chunk_id)

    def add_entities(self, chunk_id: str, entities: list[str]) -> None:
        resolved = [r for e in entities if (r := self._resolve(e))]
        self._link(chunk_id, resolved)

    def neighbors(self, entity: str, hops: int = 1) -> list[str]:
        """Display names of entities within `hops` co-mentions (shared chunks) of `entity`."""
        start = self._resolve_existing(entity)
        if start is None:
            return []
        seen, frontier = {start}, {start}
        for _ in range(hops):
            nxt: set[str] = set()
            for k in frontier:
                for cid in self.nodes[k].chunk_ids:
                    nxt.update(self._chunk_entities[cid])
            frontier = nxt - seen
            seen |= nxt
        return [self.nodes[k].display for k in sorted(seen - {start})]

    def _resolve_existing(self, entity: str) -> str | None:
        k = name_key(entity)
        return k if k in self.nodes else self._name_to_node.get(k)

    def node_for(self, entity: str) -> EntityNode | None:
        k = self._resolve_existing(entity)
        return self.nodes[k] if k else None

    @classmethod
    def from_chunks(cls, chunks: list[Chunk]) -> EntityGraph:
        g = cls()
        for c in chunks:  # watchlist first so news mentions resolve onto canonical entities
            if c.provenance.source_type == SourceType.WATCHLIST:
                g.register_watchlist(c)
        for c in chunks:
            if c.provenance.source_type != SourceType.WATCHLIST:
                g.add_entities(c.chunk_id, c.entities)
        return g
