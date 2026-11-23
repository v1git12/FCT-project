import random
from pathlib import Path

from amie.evaluation.__main__ import build_cases, evaluate
from amie.evaluation.variants import KINDS, make_negatives, make_variant, typo
from amie.step1_ingestion.ingest import ingest_ofac
from amie.step2_chunking import chunk_documents
from amie.step3_tokenization import name_key, tokenize_chunk
from amie.step4_embedding import HashingEmbedder
from amie.step5_indexing import DualIndex
from amie.step6_hybrid import HybridEngine

FIX = Path(__file__).parent.parent / "fixtures" / "ofac"


def test_typo_changes_exactly_one_word():
    rng = random.Random(1)
    out = typo("Ivan Petrovich Testov", rng)
    assert out != "Ivan Petrovich Testov" and len(out.split()) == 3


def test_variant_kinds_and_inapplicable_cases():
    rng = random.Random(1)
    assert make_variant("Ivan Testov", [], "drop_token", rng) is None  # needs 3+ tokens
    assert make_variant("Ivan Testov", [], "alias", rng) is None
    assert make_variant("Ivan Testov", ["I Testov"], "alias", rng) == "I Testov"
    assert sorted(make_variant("Ivan Testov", [], "reorder", rng).split()) == ["Ivan", "Testov"]
    assert set(KINDS) == {"reorder", "drop_token", "typo", "alias"}


def test_negatives_are_not_on_the_list():
    names = ["Ivan Testov", "Maria Lopez Garcia", "Chen Wei"]
    known = {name_key(n) for n in names}
    negs = make_negatives(names, known, 3, random.Random(2), name_key)
    assert len(negs) == 3 and all(name_key(n) not in known for n in negs)


def test_cases_are_reproducible_and_pipeline_runs(tmp_path):
    docs = ingest_ofac(FIX / "sdn.csv", FIX / "alt.csv", tmp_path)
    a = build_cases(docs, 10, 0 + 1, seed=3)
    assert a == build_cases(docs, 10, 1, seed=3)
    emb = HashingEmbedder()
    chunks = chunk_documents(docs)
    index = DualIndex(emb)
    index.add(emb.embed_chunks([tokenize_chunk(c) for c in chunks]))
    pos = [("alias", "Ivan TESTOFF", docs[0].doc_id, name_key(docs[0].title))]
    result = evaluate(HybridEngine.from_index(index), pos, ["Zed Qux"])
    assert result["rows"][0.6]["recall@1"] == 1.0 and result["rows"][0.6]["neg_flagged"] == 0.0
    assert result["retrieval_recall"]["fused"] == 1.0
