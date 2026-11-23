# Step 5: Dual Indexing Architecture

**Goal:** index every embedded chunk twice so retrieval can combine exact/fuzzy name matching with vector similarity.

## Indexes ([memory.py](../../src/amie/step5_indexing/memory.py))
- **Lexical, `InMemoryLexicalStore`:** BM25 (k1 1.5, b 0.75) over the Step 3 tokens (`w:` words, `g:` trigrams) plus one `e:<entity key>` token per entity. Queries are tokenized the same way. Good for names, aliases and typos.
- **Vector, `InMemoryVectorStore`:** brute-force cosine over Step 4 vectors. It records the embedding model and dimension and rejects any batch that differs, before indexing any of it.
- **`DualIndex`:** holds both plus a `chunk_id → Chunk` lookup. `add()` is idempotent (re-indexing a chunk replaces it). `search(text, k)` returns both rankings separately; fusing them is Step 6's job.

Both stores implement the Protocols in [stores/](../../src/amie/stores/__init__.py), so OpenSearch (lexical) and Qdrant (vector) adapters can replace them unchanged.

## Run it
`python3 -m amie.step5_indexing --query "Ivan Petroff Testov" -k 3` builds the index from `out/embeddings.jsonl` and prints both rankings. Without `--query` it only reports the chunk count.

## Known limits
- **No persistence:** the index is rebuilt from `embeddings.jsonl` on every run. Persistence comes with the real datastores.
- **Scale:** exact search is linear in chunk count; fine to roughly 100k chunks. Past that, use the Qdrant/OpenSearch adapters (approximate search).
- **Scores are not comparable** between the lexical and vector rankings; Step 6 must fuse by rank, not raw score.
- The real-datastore adapters are not written, and they are untested because Docker isn't available in this environment.
