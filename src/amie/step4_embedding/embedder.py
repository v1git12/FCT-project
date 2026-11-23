"""Embedding interface plus two implementations.

- `HashingEmbedder`: dependency-free signed feature hashing of Step 3 tokens. Captures lexical
  and sub-word similarity (spelling/script variants of a name), NOT meaning.
- `FastEmbedEmbedder` (optional `[ml]` extra): a multilingual sentence-embedding model run
  locally through ONNX. Captures meaning ("fraud" ~ "embezzlement") and cross-lingual
  similarity, but is weaker than hashing on exact spelling of unusual names.

Queries must be embedded by the same embedder that embedded the chunks (see `model` on
`EmbeddedChunk`). The vector store refuses to mix models.
"""

from __future__ import annotations

import hashlib
import math
from collections import Counter
from typing import Protocol

from amie.schema import EmbeddedChunk, TokenizedChunk
from amie.step3_tokenization import name_key, tokenize

_WEIGHTS = {"w": 2.0, "g": 1.0, "e": 3.0}  # whole word, trigram, entity key
FASTEMBED_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


class Embedder(Protocol):
    name: str
    dim: int

    def embed_chunks(self, items: list[TokenizedChunk]) -> list[EmbeddedChunk]: ...
    def embed_query(self, text: str) -> list[float]: ...


class HashingEmbedder:
    def __init__(self, dim: int = 256) -> None:
        self.dim = dim
        self.name = f"hashing-v1-d{dim}"

    def _slot(self, token: str) -> tuple[int, float]:
        h = int.from_bytes(hashlib.blake2b(token.encode(), digest_size=8).digest(), "big")
        return h % self.dim, 1.0 if (h >> 63) & 1 else -1.0

    def embed_tokens(self, tokens: list[str]) -> list[float]:
        vec = [0.0] * self.dim
        for tok, n in Counter(tokens).items():
            idx, sign = self._slot(tok)
            vec[idx] += sign * _WEIGHTS.get(tok[:1], 1.0) * (1.0 + math.log(n))
        norm = math.sqrt(sum(x * x for x in vec))
        return [round(x / norm, 6) for x in vec] if norm else vec

    def embed_chunks(self, items: list[TokenizedChunk]) -> list[EmbeddedChunk]:
        return [
            EmbeddedChunk(
                chunk=t.chunk,
                vector=self.embed_tokens([*t.tokens, *(f"e:{k}" for k in t.entity_keys)]),
                model=self.name,
            )
            for t in items
        ]

    def embed_query(self, text: str) -> list[float]:
        key = name_key(text)
        return self.embed_tokens(tokenize(text) + ([f"e:{key}"] if key else []))


class FastEmbedEmbedder:
    """Local multilingual sentence embeddings. Needs `pip install -e ".[ml]"`; the model
    (~220 MB) is downloaded from Hugging Face on first use and then cached."""

    def __init__(self, model: str = FASTEMBED_MODEL, batch_size: int = 256) -> None:
        try:
            from fastembed import TextEmbedding
        except ImportError as e:  # pragma: no cover - depends on environment
            raise RuntimeError('fastembed is not installed: pip install -e ".[ml]"') from e
        self._model = TextEmbedding(model_name=model)
        self._batch = batch_size
        self.name = f"fastembed:{model.rsplit('/', 1)[-1]}"
        self.dim = len(next(iter(self._model.embed(["probe"]))))

    def _embed(self, texts: list[str]) -> list[list[float]]:
        out = []
        for v in self._model.embed(texts, batch_size=self._batch):
            norm = math.sqrt(sum(float(x) * float(x) for x in v)) or 1.0
            out.append([round(float(x) / norm, 6) for x in v])
        return out

    def embed_chunks(self, items: list[TokenizedChunk]) -> list[EmbeddedChunk]:
        vectors = self._embed([t.chunk.text for t in items])
        return [
            EmbeddedChunk(chunk=t.chunk, vector=v, model=self.name)
            for t, v in zip(items, vectors, strict=True)
        ]

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text])[0] if text.strip() else [0.0] * self.dim


def embedder_for_model(model_name: str) -> Embedder:
    """Rebuild the embedder that produced vectors tagged `model_name`."""
    if model_name.startswith("hashing-v1-d"):
        return HashingEmbedder(int(model_name.rsplit("d", 1)[1]))
    if model_name.startswith("fastembed:"):
        return FastEmbedEmbedder(f"sentence-transformers/{model_name.split(':', 1)[1]}")
    raise ValueError(f"unknown embedding model {model_name!r}")


def embed_chunk(embedder: Embedder, t: TokenizedChunk) -> EmbeddedChunk:
    return embedder.embed_chunks([t])[0]


def embed_query(embedder: Embedder, text: str) -> list[float]:
    """Embed a free-text/name query exactly like indexed chunks (used by Step 6)."""
    return embedder.embed_query(text)


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))  # vectors are unit length
