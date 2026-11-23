# Step 6: Hybrid Vector DB & Graph Engine

**Goal:** answer "does this name match anyone on a watchlist or in adverse media?" with ranked candidates, evidence and a reason for every match.

## Flow (`HybridEngine.screen`, [engine.py](../../src/amie/step6_hybrid/engine.py))
1. **Retrieve:** run the query through both Step 5 indexes (default depth 20).
2. **Fuse:** reciprocal rank fusion (`1/(60+rank)` summed across retrievers). Ranks are fused because lexical and vector scores are not comparable.
3. **Graph:** map retrieved chunks to entities in the `EntityGraph` ([graph.py](../../src/amie/step6_hybrid/graph.py)).
4. **Score:** each candidate entity is scored by `name_similarity` (Dice over character trigrams of the normalised, token-sorted name) against its canonical name and aliases. Candidates below `--threshold` (default 0.6) are dropped.
5. **Evidence:** all adverse-media chunks linked to the entity in the graph, whether or not retrieval surfaced them (`retrieved` says which), plus entities co-mentioned with it.
6. **Explain:** each hit carries `matched_name`, `similarity`, `match_type` (`exact_normalised`, `close_variant` at 0.85+, `partial`), and a plain-language `explanation`.

## Graph
`EntityGraph` implements `GraphStore`. Watchlist chunks define canonical entities (first entity is the listed name, the rest aliases). Other mentions are resolved onto them when their normalised key equals a name/alias or is a 2+ token subset of one, so "Acme Shell Holdings" in news merges into "Acme Shell Holdings Ltd". `neighbors(entity, hops)` returns entities that share a chunk within N hops.

## Safety behaviour
- Every hit has `disposition = "REVIEW_REQUIRED"`. The engine never confirms or clears a match.
- `no_candidates` is reported as "not a clearance".
- Each result has an `audit` block: time (UTC), pipeline version, embedding model, threshold, retrieval depth, chunks indexed.

## Run it
`python3 -m amie.step6_hybrid --query "Иван Петров Тестов" [--query ...] [--threshold 0.6] [-k 5] [--json]` (needs `out/embeddings.jsonl` from Step 4).

## Known limits
- **Graph is small:** it only links entities to the chunks that mention them. There are no relationship types (owner, associate, employer) because the sources don't provide them yet.
- **Resolution is heuristic:** the token-subset rule can wrongly merge distinct entities (e.g. "John Smith" into "John Smith Jr"). Hits are candidates for review, not decisions.
- **Watchlist metadata:** `list_metadata` returns what Step 1 kept (for OFAC: program, type, remarks). Country and address data are not loaded.
- **No persistence:** graph and indexes are rebuilt on each run. OpenSearch, Qdrant and Neo4j adapters are not written and are untested because Docker is not available here.
- **Embedder choice:** with the hashing embedder, vector retrieval matches spelling only. The `fastembed` embedder adds meaning (e.g. topic search for "fraud"). Scoring is the same either way.
- Quality was measured on synthetic name variants of the real OFAC list (see [evaluation.md](../evaluation.md)). That is a comparison tool, not production accuracy.
- Two list entries with the same normalised name share one alias slot in the graph; the later one wins.
