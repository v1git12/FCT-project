# Step 1: Data Format & Ingestion

**Goal:** turn raw inputs into canonical `Document` records (see [schema.py](../../src/amie/schema.py)) with full provenance, and never lose an input silently.

## Supported formats

| Format | Source type | Status |
|---|---|---|
| Watchlist CSV (`list_id,name,aliases,country,program`) | watchlist | implemented |
| HTML article | news | implemented |
| RSS / RSS-like XML (`.rss`, `.xml`) | news | implemented (DOCTYPE/ENTITY rejected) |
| News JSON (`[...]` or `{"articles": [...]}`) | news | implemented |
| OFAC SDN (`sdn.csv` + `alt.csv` aliases) | watchlist | implemented, tested on the real 19,599-entry list |
| PDF text | news | planned |
| UN / EU watchlist XML | watchlist | planned (`.xml` currently parses as RSS) |

Parsers are registered by file extension in `PARSERS` ([parsers.py](../../src/amie/step1_ingestion/parsers.py)). A parser takes raw bytes plus a `Provenance` and returns `Document`s, or raises `ParseError`.

## Document record
`doc_id`, `title`, `text`, `language`, `published_at`, `url`, `metadata`, and `provenance` (source, source_type, retrieved_at in UTC, sha256 content_hash, pipeline_version). `language` holds the dominant script (`latin`, `cyrillic`, `arabic`, `cjk`, `mixed`, `unknown`), detected without dependencies. It is a hint for Step 3 transliteration, not full language ID.

## Error handling (fail safe)
Any unreadable, unsupported or malformed input is written to `quarantine/<hash>.json` with the reason, source and timestamp, and `ingest_file` returns `[]`. Bad rows or items inside an otherwise valid file are quarantined one by one with their row number, and the valid ones still load. A file with no valid rows is quarantined whole.

## Deduplication
`dedupe()` removes documents with the same `(doc_id, content_hash)`. A changed file with the same `doc_id` is kept, so list updates are not lost.

## OFAC SDN
Download the public files (`sdn.csv`, `alt.csv`, optionally `add.csv`) from `https://www.treasury.gov/ofac/downloads/` into `data/real/` (git-ignored), then run `python3 -m amie.step1_ingestion data/real`. If the folder contains `sdn.csv`, it is joined with `alt.csv` by entity number. `add.csv` (addresses) is ignored.
- Individuals are listed as `FAMILY, Given`; they are reordered to `Given FAMILY` for matching. The original is kept in `metadata["sdn_name"]`.
- `-0-` means empty. The DOS Ctrl-Z end-of-file marker at the end of OFAC files is skipped, not quarantined.
- `program`, `type` and the first 300 characters of `remarks` are kept as metadata and carried into `Chunk.metadata` and Step 6 results.
- Bad rows are quarantined per row, as for other formats. The real list quarantines none.

## Run it
`python3 -m amie.step1_ingestion data/sample` writes `out/documents.jsonl` and prints counts. Files named `watchlist*` or `sanction*` are treated as watchlists, everything else as news. `data/sample/` is synthetic and includes deliberately bad rows.

## Open questions
- UN and EU consolidated lists, and PDF input, still need parsers.
- The quarantine directory is not cleared between runs, so its count includes earlier runs.
