# Evaluation

Watchlist: 19599 entries (OFAC SDN). 300 positive queries (synthetic variants of listed names) and 300 hard negative queries (first word of one entry + last word of another, not on the list). Seed 7.

**What this shows:** how the configurations compare on synthetic variants. **What it does not show:** real client-data error rates, real false-positive volumes, or performance on names the variants do not imitate. Negatives share tokens with listed names, so false-positive rates are pessimistic. Do not quote these figures as production accuracy.

## hashing-v1-d256

Candidate retrieval recall (target in top 20, before scoring): lexical only **99.7%**, vector only **95.7%**, either **99.7%**. 600 queries in 369s.

| threshold | recall@1 | recall@5 | negatives flagged | avg hits per negative |
|---|---|---|---|---|
| 0.5 | 98.0% | 99.3% | 64.3% | 2.73 |
| 0.6 | 97.0% | 98.0% | 31.3% | 0.74 |
| 0.7 | 94.7% | 95.7% | 9.7% | 0.23 |
| 0.8 | 85.3% | 86.0% | 3.7% | 0.09 |
| 0.9 | 63.3% | 63.3% | 0.0% | 0.00 |

Recall@5 at threshold 0.6 by variant kind: reorder 100%, drop_token 96%, typo 96%, alias 100%

## fastembed:paraphrase-multilingual-MiniLM-L12-v2

Candidate retrieval recall (target in top 20, before scoring): lexical only **99.7%**, vector only **80.3%**, either **100.0%**. 600 queries in 511s.

| threshold | recall@1 | recall@5 | negatives flagged | avg hits per negative |
|---|---|---|---|---|
| 0.5 | 98.0% | 99.3% | 64.0% | 2.62 |
| 0.6 | 97.0% | 98.0% | 30.0% | 0.72 |
| 0.7 | 94.7% | 95.7% | 9.7% | 0.23 |
| 0.8 | 85.3% | 86.0% | 3.7% | 0.09 |
| 0.9 | 63.3% | 63.3% | 0.0% | 0.00 |

Recall@5 at threshold 0.6 by variant kind: reorder 100%, drop_token 96%, typo 96%, alias 100%

## Findings

- **The embedder does not change the final results.** Both configurations give identical recall and almost identical false-positive rates. Scoring uses name similarity, and lexical (keyword) retrieval alone already finds 99.7% of the targets.
- **The semantic model is worse at name retrieval.** On its own, its vector search found 80.3% of targets against 95.7% for the hashing embedder. It also cost about 18 minutes to embed the list and made queries about 40% slower. For name matching, keep `hashing` as the default.
- **Not tested here:** the semantic model's real purpose, finding adverse news by topic or meaning (e.g. "fraud" ~ "embezzlement"), because the test queries are names only.
- **The threshold is a trade-off for Compliance to decide, not a tuned value.** At the default 0.6, recall@5 is 98.0% and 31.3% of the hard negatives are flagged (0.74 false candidates per query). At 0.7, recall@5 is 95.7% and 9.7% of negatives are flagged. These negatives share words with listed names, so the false-positive rates are pessimistic. Above 0.8, recall drops quickly (typos and dropped name parts score lower).
- **Weakest cases:** typos and dropped name parts (96% recall@5 at 0.6). Aliases and reordered names are found 100% of the time.
- **Data quality:** the variants are synthetic and only imitate four kinds of difference. Transliteration between scripts, nicknames and company-name changes are not tested.
