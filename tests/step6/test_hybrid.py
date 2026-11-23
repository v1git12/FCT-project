import json
from pathlib import Path

import pytest

from amie.step1_ingestion.__main__ import main as m1
from amie.step2_chunking.__main__ import main as m2
from amie.step3_tokenization.__main__ import main as m3
from amie.step4_embedding.__main__ import main as m4
from amie.step5_indexing.__main__ import load_index
from amie.step6_hybrid import EntityGraph, HybridEngine, name_similarity
from amie.step6_hybrid.__main__ import main


@pytest.fixture(scope="module")
def emb(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("p6")
    sample = Path(__file__).parents[2] / "data" / "sample"
    d, c, t, e = (tmp / f"{n}.jsonl" for n in "dcte")
    m1([str(sample), "--out", str(d), "--quarantine", str(tmp / "q")])
    m2(["--in", str(d), "--out", str(c)])
    m3(["--in", str(c), "--out", str(t)])
    m4(["--in", str(t), "--out", str(e)])
    return e


@pytest.fixture(scope="module")
def engine(emb):
    return HybridEngine.from_index(load_index(emb))


def test_name_similarity():
    assert name_similarity("Ivan Petroff", "Иван Петров") == 1.0
    assert name_similarity("Testov Ivan", "Ivan Testov") == 1.0
    assert name_similarity("Ivan Petrov", "Maria Gonzalez") < 0.2


@pytest.mark.parametrize("q", ["Ivan Petroff Testov", "Иван Петров Тестов", "Testov Ivan Petrov"])
def test_variants_find_watchlist_entity_with_adverse_media(engine, q):
    res = engine.screen(q)
    assert res.status == "candidates"
    top = res.hits[0]
    assert top.entity == "Ivan Petrov Testov" and top.on_watchlist
    assert top.list_entry.endswith("SYN-001")
    assert len(top.adverse_media) == 2  # html article + json article
    assert top.disposition == "REVIEW_REQUIRED" and "analyst review" in top.explanation


def test_news_mention_is_resolved_onto_canonical_entity(engine):
    hit = engine.screen("Acme Shell Holdings Ltd").hits[0]
    assert hit.entity == "Acme Shell Holdings Ltd"
    assert len(hit.adverse_media) == 1  # "Acme Shell Holdings" duplicate merged, not separate
    assert len([h for h in engine.screen("Acme Shell Holdings").hits if "Acme" in h.entity]) == 1


def test_unrelated_name_gives_no_candidates_and_audit(engine):
    res = engine.screen("Maria Gonzalez Lopez")
    assert res.status == "no_candidates" and res.hits == []
    assert res.audit["embedding_model"].startswith("hashing") and res.audit["chunks_indexed"] == 5


def test_threshold_controls_partial_matches(engine):
    assert engine.screen("Ivan Smith", threshold=0.95).hits == []


def test_graph_neighbors_and_unknown_entity(engine):
    g = engine.graph
    assert g.neighbors("Nobody Known") == []
    assert isinstance(g, EntityGraph)
    assert g.node_for("Ivan Petroff Testov").display == "Ivan Petrov Testov"


def test_cli(emb, capsys):
    assert main(["--in", str(emb), "--query", "Ivan Petroff Testov", "--query", "Zed Qux"]) == 0
    out = capsys.readouterr().out
    assert "Ivan Petrov Testov" in out and "NOT a clearance" in out
    assert main(["--in", str(emb), "--query", "Acme Shell", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["hits"][0]["entity"] == "Acme Shell Holdings Ltd"
    assert main(["--in", str(emb.parent / "nope.jsonl"), "--query", "x"]) == 2
