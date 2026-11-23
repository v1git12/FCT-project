"""Run: python -m amie.evaluation --docs DOCS.jsonl --embeddings EMB.jsonl [--embeddings EMB2 ...]

Measures screening quality on labelled name variants built from the loaded watchlist.
Writes a markdown report (default docs/evaluation.md).
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from collections import defaultdict
from pathlib import Path

from amie.evaluation.variants import KINDS, make_negatives, make_variant
from amie.schema import Document, SourceType
from amie.step3_tokenization import name_key
from amie.step5_indexing.__main__ import load_index
from amie.step6_hybrid import HybridEngine

THRESHOLDS = (0.5, 0.6, 0.7, 0.8, 0.9)
DEPTH = 20


def build_cases(docs: list[Document], n_pos: int, n_neg: int, seed: int):
    rng = random.Random(seed)
    wl = sorted(
        (d for d in docs if d.provenance.source_type == SourceType.WATCHLIST and d.title),
        key=lambda d: d.doc_id,
    )
    keys = {name_key(d.title): d.doc_id for d in wl}
    for d in wl:
        for a in d.metadata.get("aliases", "").split(";"):
            if a:
                keys.setdefault(name_key(a), d.doc_id)
    positives = []
    for kind in KINDS:
        picked, attempts = 0, 0
        while picked < n_pos // len(KINDS) and attempts < 20 * n_pos:
            attempts += 1
            d = rng.choice(wl)
            aliases = [a for a in d.metadata.get("aliases", "").split(";") if a]
            v = make_variant(d.title, aliases, kind, rng)
            if v and name_key(v) != name_key(d.title):
                positives.append((kind, v, d.doc_id, name_key(d.title)))
                picked += 1
    negatives = make_negatives([d.title for d in wl], set(keys), n_neg, rng, name_key)
    return positives, negatives


def evaluate(engine: HybridEngine, positives, negatives) -> dict:
    t0 = time.perf_counter()
    low = min(THRESHOLDS)
    pos_hits = []
    retrieved = {"lexical": 0, "vector": 0, "fused": 0}
    for kind, q, doc_id, key in positives:
        res = engine.screen(q, k=10, threshold=low, depth=DEPTH)
        pos_hits.append((kind, doc_id, key, res.hits))
        ranked = engine.index.search(q, DEPTH)
        per = {n: {cid.rsplit("#", 1)[0] for cid, _ in hits} for n, hits in ranked.items()}
        retrieved["lexical"] += doc_id in per["lexical"]
        retrieved["vector"] += doc_id in per["vector"]
        retrieved["fused"] += doc_id in (per["lexical"] | per["vector"])
    neg_hits = [engine.screen(q, k=10, threshold=low, depth=DEPTH).hits for q in negatives]
    elapsed = time.perf_counter() - t0

    def correct(hit, doc_id, key):
        return hit.list_entry == doc_id or name_key(hit.entity) == key

    rows = {}
    for t in THRESHOLDS:
        top1 = top5 = 0
        for _kind, doc_id, key, hits in pos_hits:
            hs = [h for h in hits if h.similarity >= t]
            top1 += bool(hs) and correct(hs[0], doc_id, key)
            top5 += any(correct(h, doc_id, key) for h in hs[:5])
        flagged = [[h for h in hits if h.similarity >= t] for hits in neg_hits]
        rows[t] = {
            "recall@1": top1 / len(pos_hits),
            "recall@5": top5 / len(pos_hits),
            "neg_flagged": sum(bool(f) for f in flagged) / len(neg_hits),
            "neg_avg_hits": sum(len(f) for f in flagged) / len(neg_hits),
        }
    by_kind = defaultdict(lambda: [0, 0])
    for kind, doc_id, key, hits in pos_hits:
        by_kind[kind][1] += 1
        by_kind[kind][0] += any(correct(h, doc_id, key) for h in hits[:5] if h.similarity >= 0.6)
    return {
        "rows": rows,
        "by_kind": {k: v[0] / v[1] for k, v in by_kind.items()},
        "retrieval_recall": {k: v / len(pos_hits) for k, v in retrieved.items()},
        "seconds": elapsed,
        "queries": len(pos_hits) + len(neg_hits),
    }


def report(results: dict[str, dict], n_pos: int, n_neg: int, n_entries: int, seed: int) -> str:
    out = [
        "# Evaluation",
        "",
        (f"Watchlist: {n_entries} entries (OFAC SDN). {n_pos} positive queries "
        f"(synthetic variants of listed names) and {n_neg} hard negative queries "
        f"(first word of one entry + last word of another, not on the list). Seed {seed}."),
        "",
        ("**What this shows:** how the configurations compare on synthetic variants. "
        "**What it does not show:** real client-data error rates, real false-positive "
        "volumes, or performance on names the variants do not imitate. Negatives share "
        "tokens with listed names, so false-positive rates are pessimistic. Do not quote "
        "these figures as production accuracy."),
        "",
    ]
    for model, r in results.items():
        out += [
            f"## {model}",
            "",
            (
                f"Candidate retrieval recall (target in top {DEPTH}, before scoring): "
                f"lexical only **{r['retrieval_recall']['lexical']:.1%}**, "
                f"vector only **{r['retrieval_recall']['vector']:.1%}**, "
                f"either **{r['retrieval_recall']['fused']:.1%}**. "
                f"{r['queries']} queries in {r['seconds']:.0f}s."
            ),
            "",
            "| threshold | recall@1 | recall@5 | negatives flagged | avg hits per negative |",
            "|---|---|---|---|---|",
        ]
        for t, row in r["rows"].items():
            out.append(
                f"| {t:.1f} | {row['recall@1']:.1%} | {row['recall@5']:.1%} | "
                f"{row['neg_flagged']:.1%} | {row['neg_avg_hits']:.2f} |"
            )
        out += ["", "Recall@5 at threshold 0.6 by variant kind: " + ", ".join(
            f"{k} {v:.0%}" for k, v in r["by_kind"].items()), ""]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="amie.evaluation")
    ap.add_argument("--docs", type=Path, required=True)
    ap.add_argument("--embeddings", type=Path, action="append", required=True)
    ap.add_argument("--positives", type=int, default=300)
    ap.add_argument("--negatives", type=int, default=300)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", type=Path, default=Path("docs/evaluation.md"))
    args = ap.parse_args(argv)
    for p in [args.docs, *args.embeddings]:
        if not p.is_file():
            print(f"error: {p} not found", file=sys.stderr)
            return 2
    docs = [
        Document.model_validate_json(x)
        for x in args.docs.read_text(encoding="utf-8").splitlines()
        if x.strip()
    ]
    positives, negatives = build_cases(docs, args.positives, args.negatives, args.seed)
    results = {}
    for emb in args.embeddings:
        index = load_index(emb)
        engine = HybridEngine.from_index(index)
        print(f"evaluating {index.embedder.name} ...", flush=True)
        results[index.embedder.name] = evaluate(engine, positives, negatives)
    raw = args.out.with_suffix(".json")  # saved first so a formatting bug cannot lose a long run
    raw.write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
    md = report(results, len(positives), len(negatives), len(docs), args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(md + "\n", encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
