"""Name-aware sub-word tokenizer (no dependencies, no training).

Goal: variants of the same name ("Petrov", "Petroff", "Петров", "Pétrov") produce the same
normalised key and overlapping sub-word tokens, so Step 5 can match them lexically.
Folding is lossy by design and is for matching only; the original text is never altered.
"""

from __future__ import annotations

import re
import unicodedata

from amie.schema import Chunk, TokenizedChunk

_CYR = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e", "ж": "zh",
    "з": "z", "и": "i", "й": "i", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o",
    "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f", "х": "kh", "ц": "ts",
    "ч": "ch", "ш": "sh", "щ": "shch", "ъ": "", "ы": "i", "ь": "", "э": "e", "ю": "iu",
    "я": "ia",
}  # fmt: skip
_WORD = re.compile(r"\w+", re.UNICODE)
NGRAM = 3


def _strip_marks(s: str) -> str:
    """Remove diacritics/combining marks (é→e, Arabic tashkeel) after NFKD."""
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def normalize_word(word: str) -> str:
    """Casefold, strip marks, transliterate Cyrillic, then fold common spelling variants."""
    w = _strip_marks(word.casefold())
    w = "".join(_CYR.get(c, c) for c in w)
    w = w.replace("ph", "f").replace("ck", "k").replace("w", "v").replace("kh", "h")
    w = re.sub(r"(.)\1+", r"\1", w)  # collapse doubled letters (Petroff -> Petrof)
    w = re.sub(r"(?<=o)f$", "v", w)  # Slavic -off / -ov endings
    w = w.replace("y", "i")
    return w


def words(text: str) -> list[str]:
    return [normalize_word(m.group(0)) for m in _WORD.finditer(text)]


def subwords(word: str, n: int = NGRAM) -> list[str]:
    """Character n-grams over the boundary-marked word: 'petrov' -> '<pe','pet',...,'ov>'."""
    marked = f"<{word}>"
    if len(marked) <= n:
        return [marked]
    return [marked[i : i + n] for i in range(len(marked) - n + 1)]


def name_key(name: str) -> str:
    """Normalised key for an entity name, e.g. 'Ivan Petroff' -> 'ivan petrov'."""
    return " ".join(words(name))


def tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    for w in words(text):
        tokens.append(f"w:{w}")
        tokens.extend(f"g:{g}" for g in subwords(w))
    return tokens


def tokenize_chunk(chunk: Chunk) -> TokenizedChunk:
    return TokenizedChunk(
        chunk=chunk,
        tokens=tokenize(chunk.text),
        entity_keys=list(dict.fromkeys(name_key(e) for e in chunk.entities if name_key(e))),
    )
