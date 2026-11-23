"""Run: python -m amie.step6_hybrid --query "Ivan Petroff Testov" [--json] [--threshold 0.6]

Screens one or more names against the indexed watchlists and adverse media.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from amie.step5_indexing.__main__ import load_index
from amie.step6_hybrid.engine import HybridEngine


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="amie.step6_hybrid")
    ap.add_argument("--in", dest="src", type=Path, default=Path("out/embeddings.jsonl"))
    ap.add_argument("--query", action="append", required=True)
    ap.add_argument("--threshold", type=float, default=0.6)
    ap.add_argument("-k", type=int, default=5)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if not args.src.is_file():
        print(f"error: {args.src} not found (run step 4 first)", file=sys.stderr)
        return 2
    try:
        engine = HybridEngine.from_index(load_index(args.src))
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    for q in args.query:
        res = engine.screen(q, k=args.k, threshold=args.threshold)
        if args.json:
            print(res.model_dump_json(indent=2))
            continue
        print(f"\nquery: {q}  [{res.status}]")
        for h in res.hits:
            print(f"  - {h.entity} ({h.match_type}, {h.similarity:.2f}) {h.disposition}")
            print(f"    {h.explanation}")
            for e in h.adverse_media:
                print(f"    * {e.source}: {e.snippet[:80]}")
        if not res.hits:
            print("  No candidate found. This is NOT a clearance; review lists/coverage.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
