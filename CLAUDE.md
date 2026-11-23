# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

AMIE (Adverse Media & Entity Intelligence Engine) for the Financial Crimes Technology (FCT) group: screens client names against watchlists and news and explains each hit. All six pipeline steps exist, running in memory on synthetic sample data. [fct-system-prompt.md](fct-system-prompt.md) is the system prompt for agents building FCT applications; its `[placeholders]` stay unfilled unless the user supplies values.

## Commands

Python 3.11+. `uv` and `docker` are not installed in this environment, so use pip.

- Install: `python3 -m pip install -e ".[dev]"`
- Test: `python3 -m pytest` (single test: `python3 -m pytest tests/step1/test_ingest.py -k quarantined`)
- Lint: `python3 -m ruff check .`
- Run the pipeline in order; each step reads the previous step's file in `out/`:
  1. `python3 -m amie.step1_ingestion data/sample` → `out/documents.jsonl`
  2. `python3 -m amie.step2_chunking` → `out/chunks.jsonl`
  3. `python3 -m amie.step3_tokenization` → `out/tokens.jsonl`
  4. `python3 -m amie.step4_embedding` → `out/embeddings.jsonl`
  5. `python3 -m amie.step5_indexing --query "Ivan Petroff Testov"` (in-memory index; prints lexical and vector rankings)
  6. `python3 -m amie.step6_hybrid --query "Ivan Petroff Testov"` (screening result; `--json` for the full record)
- Web page: `python3 -m amie.webapp [--in out/embeddings.jsonl] [--port 8000]` serves a search UI on 127.0.0.1 only (no auth). It never logs query text; keep it that way. Results are rendered with `textContent`, never `innerHTML` (a test enforces this).
- Semantic embeddings: `python3 -m pip install -e ".[ml]"`, then `python3 -m amie.step4_embedding --embedder fastembed`. Tests in `tests/step4/test_fastembed.py` skip when `fastembed` or the model is unavailable.
- Real OFAC data: download `sdn.csv` and `alt.csv` from `https://www.treasury.gov/ofac/downloads/` into `data/real/` (git-ignored) and point Step 1 at that folder.
- Evaluation: `python3 -m amie.evaluation --docs out/documents.jsonl --embeddings out/embeddings.jsonl [--embeddings other.jsonl]` writes `docs/evaluation.md` (labelled name variants built from the loaded watchlist; seeded, reproducible).
- Datastores: `docker compose up -d` starts OpenSearch, Qdrant and Neo4j, but no adapters for them are written and nothing uses them yet.

## Architecture

Six-step pipeline, one package per step under `src/amie/`:
`step1_ingestion` → `step2_chunking` → `step3_tokenization` → `step4_embedding` → `step5_indexing` → `step6_hybrid`.

- Steps pass data only through the models in [schema.py](src/amie/schema.py): `Document` → `Chunk` → `TokenizedChunk` → `EmbeddedChunk`. Every record carries `Provenance` (source, UTC retrieval time, content hash, pipeline version).
- Name matching is layered, and each layer is deliberately lossy or approximate:
  - Step 2 tags chunks with entities and maps watchlist aliases to the canonical watchlist name (gazetteer plus a capitalised-name heuristic that can produce duplicates).
  - Step 3 folds spelling and script variants into one key (`name_key`). The folding is for matching only, and a key match is a candidate, not a confirmed hit.
  - Step 4 has two `Embedder`s: `HashingEmbedder` (default; lexical/sub-word similarity only, not meaning) and `FastEmbedEmbedder` (optional `[ml]` extra; multilingual semantic model, downloads ~220 MB on first use). Both are text only. Steps 5-6 rebuild the embedder from the `model` name stored with each vector via `embedder_for_model`, so queries always use the same model as the chunks. Never mix vectors from different `model` values in one index.
  - Step 5 `DualIndex` returns separate lexical (BM25) and vector rankings whose scores are not comparable. Step 6 fuses them by rank (RRF).
  - Step 6 `EntityGraph` resolves duplicate entity mentions onto canonical watchlist entities. `HybridEngine.screen` scores candidates by trigram name similarity and attaches adverse-media evidence and an explanation.
- `screen()` only returns candidates with `disposition="REVIEW_REQUIRED"`. It never confirms or clears a match, and an empty result is "no candidate found", not clearance. Keep it that way.
- `stores/` holds the Protocol interfaces (`LexicalStore`, `VectorStore`, `GraphStore`). The in-memory implementations (Step 5 stores, Step 6 `EntityGraph`) are replaceable by the real datastores. `Embedder` is the same kind of seam for models.
- Fail safe: input that cannot be parsed goes to `quarantine/` with a reason and is never silently dropped. Bad rows/items in a valid file are quarantined individually and the rest load; a file with no valid rows is quarantined whole.
- New input formats are added to `PARSERS` in `step1_ingestion/parsers.py`. Design notes per step live in `docs/steps/`.

## Data rules

Synthetic or public data only. No real client data or PII in code, fixtures or logs.
