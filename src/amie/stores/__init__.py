"""Store adapter interfaces for Steps 5-6. Implementations come later."""

from __future__ import annotations

from typing import Protocol

from amie.schema import EmbeddedChunk


class LexicalStore(Protocol):
    def index(self, chunks: list[EmbeddedChunk]) -> None: ...
    def search(self, query: str, k: int) -> list[tuple[str, float]]: ...


class VectorStore(Protocol):
    def upsert(self, chunks: list[EmbeddedChunk]) -> None: ...
    def search(self, vector: list[float], k: int) -> list[tuple[str, float]]: ...


class GraphStore(Protocol):
    def add_entities(self, chunk_id: str, entities: list[str]) -> None: ...
    def neighbors(self, entity: str, hops: int) -> list[str]: ...
