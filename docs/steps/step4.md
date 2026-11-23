# Step 4: Multi-Modal Embedding

**Goal:** turn each `TokenizedChunk` into a fixed-size vector so Step 5 can run nearest-neighbour search.

## Interface
`Embedder` (Protocol, [embedder.py](../../src/amie/step4_embedding/embedder.py)): `name`, `dim`, `embed_chunks(items)`, `embed_query(text)`. `EmbeddedChunk.model` records which embedder produced a vector, and `embedder_for_model(name)` rebuilds the right one. Step 5 and 6 read the model name from the data, so queries are always embedded by the same model as the chunks. Vectors from different models are never mixed in one index.

## Embedders
| `--embedder` | Needs | Strength | Weakness |
|---|---|---|---|
| `hashing` (default) | nothing | exact/sub-word spelling and script variants of names; offline; fast | no meaning: "fraud" and "embezzlement" look unrelated |
| `fastembed` | `pip install -e ".[ml]"`, one-time ~220 MB download | meaning and cross-lingual similarity (`paraphrase-multilingual-MiniLM-L12-v2`, 384 dims, local ONNX) | weaker on exact spelling of unusual names; slower |

`hashing`: signed feature hashing of the Step 3 tokens plus an `e:<entity key>` token per entity (weights entity 3, word 2, trigram 1, log-scaled counts, L2-normalised, 256 dims).
`fastembed`: embeds the raw chunk text. About 20k chunks take several minutes on 4 CPUs.

Step 6's final score is name similarity, not vector distance, so the embedder affects which candidates are *retrieved*, not how they are scored. See [evaluation.md](../evaluation.md) for the measured difference.

## Multi-modal: not built yet
The step is named multi-modal, but only text is implemented. Images (ID scans, photos in articles) need an image/text model such as CLIP, and Step 1 does not yet ingest images. Plan: add an image path in Step 1, then an `Embedder` backed by an image+text model (e.g. CLIP) that embeds both into one space. The `Embedder` interface already allows this.

## Run it
`python3 -m amie.step4_embedding [--embedder hashing|fastembed] [--dim 256]` reads `out/tokens.jsonl`, writes `out/embeddings.jsonl`.
