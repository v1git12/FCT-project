"""Run: python -m amie.step1_ingestion <input_dir> [--out documents.jsonl] [--quarantine DIR]

Files named watchlist*/sanction* are treated as watchlists; everything else as news.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from amie.schema import SourceType
from amie.step1_ingestion.ingest import dedupe, ingest_file, ingest_ofac
from amie.step1_ingestion.parsers import PARSERS


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="amie.step1_ingestion")
    ap.add_argument("input_dir", type=Path)
    ap.add_argument("--out", type=Path, default=Path("out/documents.jsonl"))
    ap.add_argument("--quarantine", type=Path, default=Path("quarantine"))
    args = ap.parse_args(argv)
    if not args.input_dir.is_dir():
        print(f"error: {args.input_dir} is not a directory", file=sys.stderr)
        return 2

    docs, files = [], 0
    sdn = args.input_dir / "sdn.csv"
    alt = args.input_dir / "alt.csv"
    handled: set[str] = set()
    if sdn.is_file():  # OFAC pair: sdn.csv + alias file alt.csv; add.csv (addresses) is unused
        docs.extend(ingest_ofac(sdn, alt if alt.is_file() else None, args.quarantine))
        handled = {"sdn.csv", "alt.csv", "add.csv"}
        files += 1 + alt.is_file()
    for path in sorted(args.input_dir.iterdir()):
        if not path.is_file() or path.name.lower() in handled:
            continue
        files += 1
        kind = (
            SourceType.WATCHLIST
            if path.name.lower().startswith(("watchlist", "sanction"))
            else SourceType.NEWS
        )
        docs.extend(ingest_file(path, kind, args.quarantine))
    docs = dedupe(docs)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("".join(d.model_dump_json() + "\n" for d in docs), encoding="utf-8")
    quarantined = len(list(args.quarantine.glob("*.json"))) if args.quarantine.is_dir() else 0
    print(
        f"files={files} documents={len(docs)} quarantined={quarantined} out={args.out} "
        f"(supported: {', '.join(sorted(PARSERS))})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
