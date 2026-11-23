from pathlib import Path

from amie.schema import SourceType
from amie.step1_ingestion.ingest import ingest_file
from amie.step2_chunking import chunk_documents
from amie.step2_chunking.chunker import split_sentences
from amie.step2_chunking.entities import Gazetteer, heuristic_entities

SAMPLE = Path(__file__).parent.parent.parent / "data" / "sample"


def _docs(tmp_path):
    return ingest_file(
        SAMPLE / "watchlist_synthetic.csv", SourceType.WATCHLIST, tmp_path
    ) + ingest_file(SAMPLE / "news_synthetic.rss", SourceType.NEWS, tmp_path)


def test_heuristic_entities_strips_leading_stopword():
    assert heuristic_entities("The Acme Shell Holdings Ltd was probed.") == [
        "Acme Shell Holdings Ltd"
    ]
    assert heuristic_entities("Regulators opened a probe.") == []


def test_alias_resolves_to_canonical_name(tmp_path):
    docs = _docs(tmp_path)
    gaz = Gazetteer([d for d in docs if d.provenance.source_type == SourceType.WATCHLIST])
    assert gaz.find("Reports name ivan petrof in the case.") == ["Ivan Petrov Testov"]
    assert gaz.find("Иван Петров was charged") == ["Ivan Petrov Testov"]


def test_news_chunk_links_to_watchlist_entity(tmp_path):
    chunks = chunk_documents(_docs(tmp_path))
    news = [c for c in chunks if c.provenance.source_type == SourceType.NEWS]
    assert any("Acme Shell Holdings Ltd" in c.entities for c in news)
    assert all(c.chunk_id.startswith(c.doc_id) for c in chunks)


def test_watchlist_entry_is_single_chunk_with_aliases(tmp_path):
    wl = [c for c in chunk_documents(_docs(tmp_path)) if c.doc_id.endswith("SYN-001")]
    assert len(wl) == 1
    assert {"Ivan Petrov Testov", "Ivan Petrof", "Иван Петров"} <= set(wl[0].entities)


def test_long_text_is_split_without_losing_text(tmp_path):
    from datetime import UTC, datetime

    from amie.schema import Document, Provenance
    from amie.step2_chunking import chunk_document

    prov = Provenance(
        source="x", source_type=SourceType.NEWS, retrieved_at=datetime.now(UTC), content_hash="h"
    )
    text = " ".join(f"Sentence number {i} about John Smith." for i in range(60))
    doc = Document(doc_id="d", text=text, provenance=prov)
    chunks = chunk_document(doc, max_chars=200)
    assert len(chunks) > 1 and all(len(c.text) <= 200 for c in chunks)
    assert sum(len(split_sentences(c.text)) for c in chunks) == 60
