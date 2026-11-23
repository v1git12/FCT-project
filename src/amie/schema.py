"""Canonical records passed between pipeline steps.

Each step reads the previous step's output only through these models.
Every record carries provenance so any hit can be traced to its source.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field

PIPELINE_VERSION = "0.1.0"


class SourceType(str, Enum):
    NEWS = "news"
    WATCHLIST = "watchlist"


class Provenance(BaseModel):
    source: str  # feed name / list name / file path
    source_type: SourceType
    retrieved_at: datetime  # UTC
    content_hash: str  # sha256 of raw bytes
    pipeline_version: str = PIPELINE_VERSION


class Document(BaseModel):
    """Step 1 output."""

    doc_id: str
    title: str | None = None
    text: str
    language: str | None = None
    published_at: datetime | None = None
    url: str | None = None
    metadata: dict[str, str] = Field(default_factory=dict)
    provenance: Provenance


class Chunk(BaseModel):
    """Step 2 output."""

    chunk_id: str
    doc_id: str
    text: str
    entities: list[str] = Field(default_factory=list)
    metadata: dict[str, str] = Field(default_factory=dict)  # watchlist: program, type, ...
    provenance: Provenance


class TokenizedChunk(BaseModel):
    """Step 3 output."""

    chunk: Chunk
    tokens: list[str]  # "w:<word>" whole-word and "g:<trigram>" sub-word tokens
    entity_keys: list[str] = Field(default_factory=list)  # normalised keys of chunk.entities


class EmbeddedChunk(BaseModel):
    """Step 4 output."""

    chunk: Chunk
    vector: list[float]
    model: str


class QuarantinedItem(BaseModel):
    """A raw input that failed to parse. Never silently dropped."""

    source: str
    reason: str
    content_hash: str
    quarantined_at: datetime
