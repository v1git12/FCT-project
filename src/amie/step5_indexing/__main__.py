"""Run: python -m amie.step5_indexing [--in out/embeddings.jsonl] [--query "Ivan Petroff"] [-k 3]

Builds the in-memory dual index from embeddings and, if --query is given, prints both rankings.
The index is rebuilt on each run; persistence arrives with the OpenSearch/Qdrant adapters.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from amie.schema import EmbeddedChunk
from amie.step4_embedding import embedder_for_model
from amie.step5_indexing.memory import DualIndex


def load_index(path: Path) -> DualIndex:
    items = [
        EmbeddedChunk.model_validate_json(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not items:
        raise ValueError(f"{path} contains no chunks")
    index = DualIndex(embedder_for_model(items[0].model))  # queries use the same model
    index.add(items)
    return index


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="amie.step5_indexing")
    ap.add_argument("--in", dest="src", type=Path, default=Path("out/embeddings.jsonl"))
    ap.add_argument("--query", action="append", default=[])
    ap.add_argument("-k", type=int, default=3)
    args = ap.parse_args(argv)
    if not args.src.is_file():
        print(f"error: {args.src} not found (run step 4 first)", file=sys.stderr)
        return 2
    try:
        index = load_index(args.src)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"indexed chunks={len(index.chunks)} model={index.embedder.name}")
    for q in args.query:
        print(f"\nquery: {q}")
        for kind, hits in index.search(q, args.k).items():
            print(f"  {kind}:")
            for cid, score in hits:
                print(f"    {score:6.2f}  {cid[:50]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
