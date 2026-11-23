"""Dependency-free entity detection: watchlist gazetteer plus capitalised-name heuristic."""

from __future__ import annotations

import re

from amie.schema import Document

_CAP = r"[A-ZÀ-ÖØ-ÞА-ЯЁ][\w'’.\-]*"
_NAME = re.compile(rf"\b{_CAP}(?:\s+(?:(?:al|bin|de|del|van|von|of|the)\s+)?{_CAP})+")
_LEADING_STOP = {"The", "A", "An", "In", "On", "At", "After", "Before", "Regulators", "Police"}


class Gazetteer:
    """Maps names/aliases (case-insensitive) to the canonical watchlist name."""

    def __init__(self, watchlist_docs: list[Document] | None = None) -> None:
        self._alias_to_canonical: dict[str, str] = {}
        for d in watchlist_docs or []:
            canonical = d.title or ""
            if not canonical:
                continue
            names = [canonical, *d.metadata.get("aliases", "").split(";")]
            for n in names:
                n = n.strip()
                if len(n) >= 4:  # avoid matching very short strings
                    self._alias_to_canonical[n.casefold()] = canonical
        ordered = sorted(self._alias_to_canonical, key=len, reverse=True)
        self._pattern = (
            re.compile(r"(?<!\w)(" + "|".join(re.escape(a) for a in ordered) + r")(?!\w)", re.IGNORECASE)
            if ordered
            else None
        )

    def find(self, text: str) -> list[str]:
        if not self._pattern:
            return []
        return [self._alias_to_canonical[m.group(1).casefold()] for m in self._pattern.finditer(text)]


def heuristic_entities(text: str) -> list[str]:
    out = []
    for m in _NAME.finditer(text):
        words = m.group(0).split()
        while words and words[0] in _LEADING_STOP:
            words.pop(0)
        if len(words) >= 2:
            out.append(" ".join(words).rstrip(".,"))
    return out


def extract_entities(text: str, gazetteer: Gazetteer | None = None) -> list[str]:
    """Unique entities in order of first appearance; gazetteer hits use the canonical name."""
    found = (gazetteer.find(text) if gazetteer else []) + heuristic_entities(text)
    return list(dict.fromkeys(found))
