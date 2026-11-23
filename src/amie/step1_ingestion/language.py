"""Dependency-free script-based language hint (not full language ID)."""

from __future__ import annotations

import unicodedata

_SCRIPTS = {
    "LATIN": "latin",
    "CYRILLIC": "cyrillic",
    "ARABIC": "arabic",
    "CJK": "cjk",
    "HIRAGANA": "cjk",
    "KATAKANA": "cjk",
    "HANGUL": "cjk",
}


def detect_language(text: str) -> str:
    """Return the dominant script ('latin', 'cyrillic', 'arabic', 'cjk', 'mixed', 'unknown').

    Script, not language: it tells Step 3 which tokenization/transliteration rules to apply.
    """
    counts: dict[str, int] = {}
    for ch in text:
        if not ch.isalpha():
            continue
        name = unicodedata.name(ch, "")
        for key, label in _SCRIPTS.items():
            if name.startswith(key):
                counts[label] = counts.get(label, 0) + 1
                break
    total = sum(counts.values())
    if not total:
        return "unknown"
    label, top = max(counts.items(), key=lambda kv: kv[1])
    return label if top / total >= 0.8 else "mixed"
