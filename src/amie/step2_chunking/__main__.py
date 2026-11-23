"""Run: python -m amie.step2_chunking [--in out/documents.jsonl] [--out out/chunks.jsonl]"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from amie.schema import Document
from amie.step2_chunking.chunker import chunk_documents


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="amie.step2_chunking")
    ap.add_argument("--in", dest="src", type=Path, default=Path("out/documents.jsonl"))
    ap.add_argument("--out", type=Path, default=Path("out/chunks.jsonl"))
    ap.add_argument("--max-chars", type=int, default=500)
    args = ap.parse_args(argv)
    if not args.src.is_file():
        print(f"error: {args.src} not found (run step 1 first)", file=sys.stderr)
        return 2
    docs = [
        Document.model_validate_json(line)
        for line in args.src.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    chunks = chunk_documents(docs, args.max_chars)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("".join(c.model_dump_json() + "\n" for c in chunks), encoding="utf-8")
    tagged = sum(1 for c in chunks if c.entities)
    print(f"documents={len(docs)} chunks={len(chunks)} with_entities={tagged} out={args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
