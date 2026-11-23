"""Run: python -m amie.step3_tokenization [--in out/chunks.jsonl] [--out out/tokens.jsonl]"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from amie.schema import Chunk
from amie.step3_tokenization.tokenizer import tokenize_chunk


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="amie.step3_tokenization")
    ap.add_argument("--in", dest="src", type=Path, default=Path("out/chunks.jsonl"))
    ap.add_argument("--out", type=Path, default=Path("out/tokens.jsonl"))
    args = ap.parse_args(argv)
    if not args.src.is_file():
        print(f"error: {args.src} not found (run step 2 first)", file=sys.stderr)
        return 2
    chunks = [
        Chunk.model_validate_json(line)
        for line in args.src.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    tokenized = [tokenize_chunk(c) for c in chunks]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("".join(t.model_dump_json() + "\n" for t in tokenized), encoding="utf-8")
    total = sum(len(t.tokens) for t in tokenized)
    print(f"chunks={len(tokenized)} tokens={total} out={args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
