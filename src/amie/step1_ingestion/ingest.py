"""Ingest a file: parse to Documents, or quarantine it. Never drop silently."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from pathlib import Path

from amie.schema import Document, Provenance, QuarantinedItem, SourceType
from amie.step1_ingestion.language import detect_language
from amie.step1_ingestion.parsers import PARSERS, ParseError, parse_ofac_alt, parse_ofac_sdn


def _quarantine(path: Path, reason: str, digest: str, qdir: Path) -> None:
    qdir.mkdir(parents=True, exist_ok=True)
    item = QuarantinedItem(
        source=str(path), reason=reason, content_hash=digest, quarantined_at=datetime.now(UTC)
    )
    (qdir / f"{digest[:16]}.json").write_text(item.model_dump_json(indent=2))


def ingest_file(
    path: Path,
    source_type: SourceType,
    quarantine_dir: Path = Path("quarantine"),
) -> list[Document]:
    """Return Documents for `path`. On any failure, quarantine and return []."""
    try:
        raw = path.read_bytes()
    except OSError as e:
        _quarantine(path, f"unreadable: {e}", "0" * 64, quarantine_dir)
        return []
    digest = hashlib.sha256(raw).hexdigest()
    parser = PARSERS.get(path.suffix.lower())
    if path.suffix.lower() == ".csv" and path.name.lower().startswith("sdn"):
        parser = parse_ofac_sdn
    if parser is None:
        _quarantine(path, f"unsupported format {path.suffix!r}", digest, quarantine_dir)
        return []
    prov = Provenance(
        source=path.name,
        source_type=source_type,
        retrieved_at=datetime.now(UTC),
        content_hash=digest,
    )
    try:
        res = parser(raw, prov)
    except (ParseError, ValueError) as e:
        _quarantine(path, str(e), digest, quarantine_dir)
        return []
    for i, err in enumerate(res.row_errors):
        _quarantine(path, err, hashlib.sha256(f"{digest}:{i}".encode()).hexdigest(), quarantine_dir)
    for d in res.docs:
        d.language = detect_language(d.text)
    return res.docs


def ingest_ofac(
    sdn_path: Path, alt_path: Path | None, quarantine_dir: Path = Path("quarantine")
) -> list[Document]:
    """Ingest OFAC sdn.csv joined with alt.csv aliases. Same quarantine rules as ingest_file."""
    aliases: dict[str, list[str]] = {}
    if alt_path is not None:
        try:
            alt_raw = alt_path.read_bytes()
            aliases, alt_errors = parse_ofac_alt(alt_raw)
        except (OSError, ParseError, ValueError) as e:
            _quarantine(alt_path, f"alias file unusable, continuing without aliases: {e}",
                        "0" * 64, quarantine_dir)
            alt_errors = []
        else:
            alt_digest = hashlib.sha256(alt_raw).hexdigest()
            for i, err in enumerate(alt_errors):
                _quarantine(alt_path, err, hashlib.sha256(f"{alt_digest}:{i}".encode()).hexdigest(),
                            quarantine_dir)
    try:
        raw = sdn_path.read_bytes()
    except OSError as e:
        _quarantine(sdn_path, f"unreadable: {e}", "0" * 64, quarantine_dir)
        return []
    digest = hashlib.sha256(raw).hexdigest()
    prov = Provenance(
        source=sdn_path.name,
        source_type=SourceType.WATCHLIST,
        retrieved_at=datetime.now(UTC),
        content_hash=digest,
    )
    try:
        res = parse_ofac_sdn(raw, prov, aliases)
    except (ParseError, ValueError) as e:
        _quarantine(sdn_path, str(e), digest, quarantine_dir)
        return []
    for i, err in enumerate(res.row_errors):
        _quarantine(sdn_path, err, hashlib.sha256(f"{digest}:{i}".encode()).hexdigest(),
                    quarantine_dir)
    for d in res.docs:
        d.language = detect_language(d.text)
    return res.docs


def dedupe(docs: list[Document]) -> list[Document]:
    """Drop documents with an already-seen content hash + doc_id."""
    seen: set[tuple[str, str]] = set()
    out = []
    for d in docs:
        key = (d.doc_id, d.provenance.content_hash)
        if key not in seen:
            seen.add(key)
            out.append(d)
    return out


__all__ = ["dedupe", "ingest_file", "ingest_ofac"]
