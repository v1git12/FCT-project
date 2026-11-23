# Step 2: Semantic & Entity Chunking

**Goal:** split each `Document` into `Chunk`s small enough to embed and index, each tagged with the entities it mentions so Step 6 can link chunks to graph nodes.

## Rules
- **Watchlist entries** stay whole: one chunk per entry, entities = canonical name + aliases.
- **News** is split into sentences and greedily packed up to `--max-chars` (default 500). Sentences are never cut; one longer than the limit becomes its own chunk.
- `chunk_id` is `<doc_id>#<n>`, deterministic, so re-runs produce the same ids.
- Each chunk copies the document's `Provenance`.

## Entity detection (`entities.py`, no dependencies)
1. **Gazetteer:** names and aliases (4+ chars) from watchlist documents, matched case-insensitively on word boundaries, longest first. A hit on an alias returns the **canonical** watchlist name, so "Ivan Petrof" and "Иван Петров" both link to "Ivan Petrov Testov".
2. **Heuristic:** runs of 2+ capitalised words (Latin and Cyrillic, allowing "al/bin/de/van/von/of"), with leading stopwords such as "The" stripped.

## Run it
`python3 -m amie.step2_chunking` reads `out/documents.jsonl`, writes `out/chunks.jsonl` and prints counts.

## Known limits
- The heuristic can duplicate a gazetteer hit (e.g. "Acme Shell Holdings" next to "Acme Shell Holdings Ltd"). Step 6 should resolve entities to canonical ids.
- Single-word names and non-Latin/Cyrillic scripts (Arabic, CJK) are only found through the gazetteer.
- No semantic (topic-shift) splitting yet: boundaries are sentence and size based. A model-based splitter can replace `_pack` once Step 4 embeddings exist.
- The gazetteer is an in-memory regex, fine for sample sizes but not for full real-world lists.
