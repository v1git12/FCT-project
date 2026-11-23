"""Format parsers. Each takes raw bytes and returns Documents or raises ParseError."""

from __future__ import annotations

import csv
import io
import json
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser

from amie.schema import Document, Provenance


@dataclass
class ParseResult:
    docs: list[Document] = field(default_factory=list)
    row_errors: list[str] = field(default_factory=list)  # quarantined individually


Parser = Callable[[bytes, Provenance], ParseResult]


class ParseError(Exception):
    """Raised when input cannot be parsed. The caller quarantines the input."""


def _decode(raw: bytes) -> str:
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        raise ParseError(f"not valid UTF-8: {e}") from e


def parse_watchlist_csv(raw: bytes, prov: Provenance) -> ParseResult:
    """Expected columns: list_id, name, aliases (';'-separated), country, program."""
    reader = csv.DictReader(io.StringIO(_decode(raw)))
    required = {"list_id", "name"}
    if not reader.fieldnames or not required <= set(reader.fieldnames):
        raise ParseError(f"missing required columns {sorted(required)}")
    res = ParseResult()
    for n, row in enumerate(reader, start=2):
        name = (row.get("name") or "").strip()
        list_id = (row.get("list_id") or "").strip()
        if not name or not list_id:
            res.row_errors.append(f"row {n}: empty name or list_id")
            continue
        aliases = [a.strip() for a in (row.get("aliases") or "").split(";") if a.strip()]
        res.docs.append(
            Document(
                doc_id=f"{prov.source}:{list_id}",
                title=name,
                text="; ".join([name, *aliases]),
                metadata={
                    "country": (row.get("country") or "").strip(),
                    "program": (row.get("program") or "").strip(),
                    "aliases": ";".join(aliases),
                },
                provenance=prov,
            )
        )
    if not res.docs and res.row_errors:
        raise ParseError("no valid rows: " + "; ".join(res.row_errors[:3]))
    return res


class _ArticleExtractor(HTMLParser):
    SKIP = frozenset({"script", "style", "nav", "footer", "header", "aside"})

    def __init__(self) -> None:
        super().__init__()
        self.title = ""
        self.parts: list[str] = []
        self._skip = 0
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip += 1
        elif tag == "title":
            self._in_title = True

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip:
            self._skip -= 1
        elif tag == "title":
            self._in_title = False

    def handle_data(self, data):
        text = data.strip()
        if not text:
            return
        if self._in_title:
            self.title += text
        elif not self._skip:
            self.parts.append(text)


def parse_html_article(raw: bytes, prov: Provenance) -> ParseResult:
    ex = _ArticleExtractor()
    ex.feed(_decode(raw))
    text = "\n".join(ex.parts)
    if not text:
        raise ParseError("no article text found")
    return ParseResult(
        docs=[
            Document(
                doc_id=f"{prov.source}:{prov.content_hash[:16]}",
                title=ex.title or None,
                text=text,
                provenance=prov,
            )
        ]
    )


def _parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        try:
            dt = datetime.fromisoformat(value)
        except ValueError:
            return None
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def parse_rss(raw: bytes, prov: Provenance) -> ParseResult:
    text = _decode(raw)
    if "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper():
        raise ParseError("DOCTYPE/ENTITY declarations are not allowed")
    try:
        root = ET.fromstring(text)
    except ET.ParseError as e:
        raise ParseError(f"invalid XML: {e}") from e
    res = ParseResult()
    for n, item in enumerate(root.iter("item"), start=1):
        title = (item.findtext("title") or "").strip()
        body = (item.findtext("description") or "").strip()
        link = (item.findtext("link") or "").strip()
        if not (title or body):
            res.row_errors.append(f"item {n}: no title or description")
            continue
        res.docs.append(
            Document(
                doc_id=f"{prov.source}:{link or n}",
                title=title or None,
                text="\n".join(x for x in (title, body) if x),
                url=link or None,
                published_at=_parse_date(item.findtext("pubDate")),
                provenance=prov,
            )
        )
    if not res.docs:
        raise ParseError("no usable <item> entries")
    return res


def parse_news_json(raw: bytes, prov: Provenance) -> ParseResult:
    """A JSON list (or {"articles": [...]}) of {title, text|description, url, published}."""
    try:
        data = json.loads(_decode(raw))
    except json.JSONDecodeError as e:
        raise ParseError(f"invalid JSON: {e}") from e
    items = data.get("articles") if isinstance(data, dict) else data
    if not isinstance(items, list):
        raise ParseError("expected a list of articles")
    res = ParseResult()
    for n, it in enumerate(items, start=1):
        if not isinstance(it, dict):
            res.row_errors.append(f"article {n}: not an object")
            continue
        title = str(it.get("title") or "").strip()
        body = str(it.get("text") or it.get("description") or "").strip()
        if not (title or body):
            res.row_errors.append(f"article {n}: no title or text")
            continue
        url = str(it.get("url") or "").strip()
        res.docs.append(
            Document(
                doc_id=f"{prov.source}:{url or n}",
                title=title or None,
                text="\n".join(x for x in (title, body) if x),
                url=url or None,
                published_at=_parse_date(it.get("published")),
                provenance=prov,
            )
        )
    if not res.docs:
        raise ParseError("no usable articles")
    return res


_OFAC_COLS = 12  # ent_num, name, type, program, title, call_sign, vess_type, tonnage, grt, flag, owner, remarks


def _ofac_val(v: str) -> str:
    v = v.strip()
    return "" if v == "-0-" else v


def _is_blank_or_eof(row: list[str]) -> bool:
    """OFAC files end with a DOS Ctrl-Z (\\x1a) marker line; it is not data."""
    return not row or all(c.strip().strip("\x1a") == "" for c in row)


def _natural_name(name: str, sdn_type: str) -> str:
    """OFAC lists individuals as 'FAMILY, Given'; reorder to 'Given FAMILY' for matching."""
    if sdn_type == "individual" and name.count(",") == 1:
        family, given = (p.strip() for p in name.split(","))
        if family and given:
            return f"{given} {family}"
    return name


def parse_ofac_alt(raw: bytes) -> tuple[dict[str, list[str]], list[str]]:
    """OFAC alt.csv (headerless: ent_num, alt_num, alt_type, alt_name, remarks)."""
    aliases: dict[str, list[str]] = {}
    errors: list[str] = []
    for n, row in enumerate(csv.reader(io.StringIO(_decode(raw))), start=1):
        if _is_blank_or_eof(row):
            continue
        name = _ofac_val(row[3]) if len(row) >= 4 else ""
        ent = _ofac_val(row[0])
        if not (ent and name):
            errors.append(f"alt row {n}: missing ent_num or alt_name")
            continue
        aliases.setdefault(ent, []).append(name)
    return aliases, errors


def parse_ofac_sdn(
    raw: bytes, prov: Provenance, aliases: dict[str, list[str]] | None = None
) -> ParseResult:
    """OFAC sdn.csv (headerless, 12 columns). `aliases` comes from `parse_ofac_alt`."""
    res = ParseResult()
    aliases = aliases or {}
    for n, row in enumerate(csv.reader(io.StringIO(_decode(raw))), start=1):
        if _is_blank_or_eof(row):
            continue
        if len(row) != _OFAC_COLS:
            res.row_errors.append(f"row {n}: expected {_OFAC_COLS} columns, got {len(row)}")
            continue
        ent, name = _ofac_val(row[0]), _ofac_val(row[1])
        if not (ent and name):
            res.row_errors.append(f"row {n}: empty ent_num or name")
            continue
        sdn_type = _ofac_val(row[2]).lower() or "entity"
        title = _natural_name(name, sdn_type)
        alts = [_natural_name(a, sdn_type).replace(";", ",") for a in aliases.get(ent, [])]
        alts = [a for a in dict.fromkeys(alts) if a != title]
        res.docs.append(
            Document(
                doc_id=f"{prov.source}:{ent}",
                title=title,
                text="; ".join([title, *alts]),
                metadata={
                    "aliases": ";".join(alts),
                    "program": _ofac_val(row[3]),
                    "type": sdn_type,
                    "sdn_name": name,
                    "remarks": _ofac_val(row[11])[:300],
                },
                provenance=prov,
            )
        )
    if not res.docs:
        raise ParseError("no valid SDN rows")
    return res


# Keyed by file extension. PDF and OFAC/UN/EU XML parsers are not implemented yet.
PARSERS: dict[str, Parser] = {
    ".csv": parse_watchlist_csv,
    ".html": parse_html_article,
    ".htm": parse_html_article,
    ".rss": parse_rss,
    ".xml": parse_rss,
    ".json": parse_news_json,
}
