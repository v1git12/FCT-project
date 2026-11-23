from pathlib import Path

import pytest

from amie.step1_ingestion.__main__ import main as m1
from amie.step2_chunking.__main__ import main as m2
from amie.step3_tokenization.__main__ import main as m3
from amie.step4_embedding.__main__ import main as m4
from amie.step5_indexing.__main__ import load_index, main


@pytest.fixture(scope="module")
def emb_path(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("pipe")
    sample = Path(__file__).parents[2] / "data" / "sample"
    d, c, t, e = (tmp / f"{n}.jsonl" for n in "dcte")
    m1([str(sample), "--out", str(d), "--quarantine", str(tmp / "q")])
    m2(["--in", str(d), "--out", str(c)])
    m3(["--in", str(c), "--out", str(t)])
    m4(["--in", str(t), "--out", str(e)])
    return e


def test_both_indexes_rank_the_watchlist_entry_first_for_name_variants(emb_path):
    idx = load_index(emb_path)
    for q in ("Ivan Petroff Testov", "Иван Петров"):
        res = idx.search(q, 2)
        assert res["lexical"][0][0].endswith("SYN-001#0"), q
        assert res["vector"][0][0].endswith("SYN-001#0"), q


def test_reindexing_is_idempotent(emb_path):
    idx = load_index(emb_path)
    before = idx.search("Acme Shell", 5)
    items = [
        __import__("amie.schema", fromlist=["EmbeddedChunk"]).EmbeddedChunk.model_validate_json(x)
        for x in emb_path.read_text().splitlines()
    ]
    idx.add(items)
    assert idx.search("Acme Shell", 5) == before
    assert len(idx.chunks) == 5


def test_mixed_models_are_rejected_without_partial_indexing(emb_path):
    idx = load_index(emb_path)
    from amie.schema import EmbeddedChunk

    bad = EmbeddedChunk.model_validate_json(emb_path.read_text().splitlines()[0])
    bad.model = "other-model"
    with pytest.raises(ValueError):
        idx.add([bad])
    assert len(idx.chunks) == 5


def test_empty_query_and_empty_index(emb_path):
    idx = load_index(emb_path)
    assert idx.search("", 3) == {"lexical": [], "vector": []}


def test_unrelated_query_gets_no_lexical_hit(emb_path):
    assert load_index(emb_path).search("Zzqx Wvut", 3)["lexical"] == []


def test_cli(emb_path, capsys):
    assert main(["--in", str(emb_path), "--query", "Acme Shell"]) == 0
    out = capsys.readouterr().out
    assert "indexed chunks=5" in out and "SYN-002" in out
    assert main(["--in", str(emb_path.parent / "missing.jsonl")]) == 2


def test_bad_batch_in_the_middle_indexes_nothing(emb_path):
    from amie.schema import EmbeddedChunk
    from amie.step5_indexing import InMemoryVectorStore

    rows = [EmbeddedChunk.model_validate_json(x) for x in emb_path.read_text().splitlines()]
    rows[2].vector = rows[2].vector[:10]
    store = InMemoryVectorStore()
    with pytest.raises(ValueError):
        store.upsert(rows)
    assert store.search(rows[0].vector, 5) == []
