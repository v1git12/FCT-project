# AMIE: Adverse Media & Entity Intelligence Engine

A prototype for the Financial Crimes Technology (FCT) group. It screens a client name against sanctions watchlists and adverse news, and explains every candidate match. It is a six-step pipeline that runs in memory with no external services.

> **Status: prototype.** It has been run on synthetic samples and the public OFAC SDN list. Every hit is a candidate for analyst review (`REVIEW_REQUIRED`). The engine never confirms or clears a match, and "no candidate found" is not a clearance. It has not been validated on real client data and is not production-ready.

## Pipeline

| Step | Package | What it does |
|---|---|---|
| 1 | `step1_ingestion` | Parses watchlist CSV, OFAC SDN, HTML, RSS/XML and news JSON into `Document`s. Bad input is quarantined, never dropped. |
| 2 | `step2_chunking` | Splits documents into entity-tagged chunks and maps aliases to canonical watchlist names. |
| 3 | `step3_tokenization` | Name-aware sub-word tokens. "Petrov", "Petroff" and "Петров" share one key. |
| 4 | `step4_embedding` | Vectors from a hashing embedder (default) or a multilingual model (`fastembed`, optional). |
| 5 | `step5_indexing` | Dual index: BM25 lexical and cosine vector, built in memory. |
| 6 | `step6_hybrid` | Rank-fuses both indexes, resolves entities in a graph, scores name similarity, and explains each hit. |
| UI | `webapp` | Local search page over Step 6 (standard library only). |

Design notes for each step are in [docs/steps/](docs/steps/). Measured quality is in [docs/evaluation.md](docs/evaluation.md).

## Quick start

Requires Python 3.11+.

```bash
python3 -m pip install -e ".[dev]"
python3 -m pytest
python3 -m ruff check .

# Run the pipeline on the synthetic samples; each step reads the previous step's file in out/
python3 -m amie.step1_ingestion data/sample
python3 -m amie.step2_chunking
python3 -m amie.step3_tokenization
python3 -m amie.step4_embedding
python3 -m amie.step6_hybrid --query "Ivan Petroff Testov" --query "Иван Петров Тестов"
```

Add `--json` to the last command for the full record, including the audit block.

### Local web page
```bash
python3 -m amie.webapp            # then open http://127.0.0.1:8000/
python3 -m amie.webapp --in /tmp/real/embeddings.jsonl --port 8000   # e.g. the full OFAC index
```
Type a name and get ranked candidates with the match explanation, watchlist program, adverse-media evidence and an audit line. It uses only the standard library and binds to `127.0.0.1`. There is **no authentication**, so do not expose it beyond your machine. Client names are never written to the server log.

![AMIE screening page, showing "Ivan Petroff Testov" matched to the synthetic watchlist entry with two adverse-media articles](docs/images/screening-page.png)

*Synthetic sample data. A misspelled name matches the listed entity and is marked REVIEW REQUIRED.*

### Real OFAC data
Download `sdn.csv` and `alt.csv` from `https://www.treasury.gov/ofac/downloads/` into `data/real/` (git-ignored), then run Step 1 on `data/real`. The full list (about 19,600 entries) runs through Steps 1-4 in roughly 15 seconds with the hashing embedder.

### Semantic embeddings (optional)
```bash
python3 -m pip install -e ".[ml]"
python3 -m amie.step4_embedding --embedder fastembed
```
The first run downloads a ~220 MB model. Embedding the full SDN list takes about 18 minutes on 4 CPUs.

### Evaluation
```bash
python3 -m amie.evaluation --docs out/documents.jsonl --embeddings out/embeddings.jsonl
```
Builds seeded name variants (typos, reordering, dropped names, aliases) from the loaded list and reports recall and false-positive rates by threshold. These are synthetic variants for comparing configurations, not production accuracy.

## Safety rules built in
- Candidates only: `disposition="REVIEW_REQUIRED"` on every hit.
- Fail safe: unparseable input goes to `quarantine/` with a reason. Bad rows are quarantined individually and valid rows still load.
- Audit: each result records time, pipeline version, embedding model, threshold and index size. Every record carries provenance (source, retrieval time, content hash).
- Data: synthetic or public data only. No real client data or PII in code, fixtures or logs.

## Known limits
- Everything is in memory and rebuilt on each run. The OpenSearch, Qdrant and Neo4j adapters are not written (`docker-compose.yml` is untested; Docker was not available during development).
- Text only. Image and multi-modal embedding is not built.
- Parsers exist for OFAC SDN and generic formats. UN, EU and PDF inputs are not built.
- The graph only links entities mentioned in the same chunk. There are no ownership or association relationships.
- Not validated on real client data.

## Other files
- [fct-system-prompt.md](fct-system-prompt.md): system prompt for AI agents building FCT applications (contains `[placeholders]` to fill in).
- [CLAUDE.md](CLAUDE.md): guidance for Claude Code working in this repository.
