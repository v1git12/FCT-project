import json
from pathlib import Path

from amie.schema import SourceType
from amie.step1_ingestion.ingest import dedupe, ingest_file

FIX = Path(__file__).parent.parent / "fixtures"


def test_watchlist_csv(tmp_path):
    docs = ingest_file(FIX / "watchlist.csv", SourceType.WATCHLIST, tmp_path)
    assert len(docs) == 2
    assert "Иван Петров" in docs[0].text
    assert docs[0].provenance.content_hash
    assert not list(tmp_path.iterdir())


def test_html_article_strips_boilerplate(tmp_path):
    (doc,) = ingest_file(FIX / "article.html", SourceType.NEWS, tmp_path)
    assert doc.title == "Synthetic: Testov Charged"
    assert "charged with fraud" in doc.text
    assert "var x" not in doc.text and "Home" not in doc.text


def test_malformed_input_is_quarantined_not_dropped(tmp_path):
    assert ingest_file(FIX / "bad_watchlist.csv", SourceType.WATCHLIST, tmp_path) == []
    (item,) = list(tmp_path.iterdir())
    assert "missing required columns" in json.loads(item.read_text())["reason"]


def test_unsupported_format_quarantined(tmp_path):
    f = tmp_path / "x.bin"
    f.write_bytes(b"\x00\x01")
    assert ingest_file(f, SourceType.NEWS, tmp_path / "q") == []
    assert len(list((tmp_path / "q").iterdir())) == 1


def test_dedupe(tmp_path):
    docs = ingest_file(FIX / "watchlist.csv", SourceType.WATCHLIST, tmp_path)
    assert len(dedupe(docs + docs)) == 2


def test_partial_watchlist_loads_valid_rows_and_quarantines_bad_ones(tmp_path):
    f = tmp_path / "watchlist.csv"
    f.write_text("list_id,name\nA,Good Name\nB,\n", encoding="utf-8")
    docs = ingest_file(f, SourceType.WATCHLIST, tmp_path / "q")
    assert [d.title for d in docs] == ["Good Name"]
    (item,) = (tmp_path / "q").iterdir()
    assert "row 3" in json.loads(item.read_text())["reason"]


def test_rss_and_json(tmp_path):
    sample = Path(__file__).parent.parent.parent / "data" / "sample"
    rss = ingest_file(sample / "news_synthetic.rss", SourceType.NEWS, tmp_path / "q")
    assert len(rss) == 1 and rss[0].published_at is not None
    js = ingest_file(sample / "news_synthetic.json", SourceType.NEWS, tmp_path / "q")
    assert js[0].language == "cyrillic"


def test_rss_with_entity_declaration_rejected(tmp_path):
    f = tmp_path / "evil.rss"
    f.write_text('<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]><rss/>')
    assert ingest_file(f, SourceType.NEWS, tmp_path / "q") == []
    assert len(list((tmp_path / "q").iterdir())) == 1


def test_cli_end_to_end(tmp_path):
    from amie.step1_ingestion.__main__ import main

    sample = Path(__file__).parent.parent.parent / "data" / "sample"
    out = tmp_path / "docs.jsonl"
    assert main([str(sample), "--out", str(out), "--quarantine", str(tmp_path / "q")]) == 0
    assert len(out.read_text().splitlines()) == 5
