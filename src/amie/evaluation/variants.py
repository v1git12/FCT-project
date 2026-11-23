"""Generate labelled name variants (positives) and unlisted names (negatives).

Variants are synthetic approximations of how a real client record may differ from a list
entry. They are NOT real-world error rates; use them to compare configurations, not to
promise production accuracy.
"""

from __future__ import annotations

import random

KINDS = ("reorder", "drop_token", "typo", "alias")  # case/accent changes are no-ops after Step 3


def typo(name: str, rng: random.Random) -> str:
    """One edit (delete, swap adjacent, or substitute) inside a random word of 4+ letters."""
    words = name.split()
    cand = [i for i, w in enumerate(words) if len(w) >= 4 and w.isalpha()]
    if not cand:
        return name
    i = rng.choice(cand)
    w, p = words[i], rng.randrange(1, len(words[i]) - 1)
    op = rng.choice(("delete", "swap", "sub"))
    if op == "delete":
        w = w[:p] + w[p + 1 :]
    elif op == "swap":
        w = w[:p] + w[p + 1] + w[p] + w[p + 2 :]
    else:
        w = w[:p] + rng.choice("aeiounrst") + w[p + 1 :]
    words[i] = w
    return " ".join(words)


def make_variant(
    name: str, aliases: list[str], kind: str, rng: random.Random
) -> str | None:
    """Return a variant of `name`, or None if this kind does not apply to the entry."""
    words = name.split()
    if kind == "reorder":
        if len(words) < 2:
            return None
        out = words[:]
        while out == words:
            rng.shuffle(out)
            if len(set(words)) == 1:
                return None
        return " ".join(out)
    if kind == "drop_token":
        if len(words) < 3:
            return None
        i = rng.randrange(len(words))
        return " ".join(words[:i] + words[i + 1 :])
    if kind == "typo":
        v = typo(name, rng)
        return v if v != name else None
    if kind == "alias":
        return rng.choice(aliases) if aliases else None
    raise ValueError(kind)


def make_negatives(
    names: list[str], known_keys: set[str], n: int, rng: random.Random, key_fn
) -> list[str]:
    """Plausible unlisted names: first word of one entry + last word of another.

    Any combination whose normalised key exists on the list is discarded. Because the
    parts come from real entries, these are *hard* negatives (they share tokens with
    listed names), so the false-positive rate is deliberately pessimistic.
    """
    pool = [w.split() for w in names if len(w.split()) >= 2]
    out: list[str] = []
    while len(out) < n:
        a, b = rng.choice(pool), rng.choice(pool)
        cand = f"{a[0]} {b[-1]}"
        if key_fn(cand) not in known_keys and cand not in out:
            out.append(cand)
    return out
