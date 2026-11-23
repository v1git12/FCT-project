"""Run: python -m amie.step4_embedding [--in out/tokens.jsonl] [--out out/embeddings.jsonl]"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from amie.schema import TokenizedChunk
from amie.step4_embedding.embedder import FastEmbedEmbedder, HashingEmbedder


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="amie.step4_embedding")
    ap.add_argument("--in", dest="src", type=Path, default=Path("out/tokens.jsonl"))
    ap.add_argument("--out", type=Path, default=Path("out/embeddings.jsonl"))
    ap.add_argument("--embedder", choices=["hashing", "fastembed"], default="hashing")
    ap.add_argument("--dim", type=int, default=256, help="hashing embedder only")
    args = ap.parse_args(argv)
    if not args.src.is_file():
        print(f"error: {args.src} not found (run step 3 first)", file=sys.stderr)
        return 2
    items = [
        TokenizedChunk.model_validate_json(line)
        for line in args.src.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    try:
        emb = FastEmbedEmbedder() if args.embedder == "fastembed" else HashingEmbedder(args.dim)
    except RuntimeError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    out = emb.embed_chunks(items)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("".join(e.model_dump_json() + "\n" for e in out), encoding="utf-8")
    print(f"chunks={len(out)} model={emb.name} out={args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
