import json
import math
from pathlib import Path

from amie.step1_ingestion.__main__ import main as m1
from amie.step2_chunking.__main__ import main as m2
from amie.step3_tokenization.__main__ import main as m3
from amie.step4_embedding import HashingEmbedder, cosine, embed_query
from amie.step4_embedding.__main__ import main as m4

E = HashingEmbedder()


def test_unit_norm_and_deterministic():
    v = embed_query(E, "Ivan Petrov")
    assert math.isclose(math.sqrt(sum(x * x for x in v)), 1.0, abs_tol=1e-4)
    assert v == embed_query(E, "Ivan Petrov")


def test_name_variants_are_closer_than_unrelated_names():
    base = embed_query(E, "Ivan Petrov Testov")
    same = [embed_query(E, q) for q in ("Иван Петров Тестов", "Ivan Petroff Testov")]
    other = embed_query(E, "Maria Gonzalez Lopez")
    for s in same:
        assert cosine(base, s) > 0.9
        assert cosine(base, s) > cosine(base, other) + 0.5


def test_empty_text_gives_zero_vector():
    assert not any(embed_query(E, ""))


def test_cli_end_to_end(tmp_path):
    sample = Path(__file__).parents[2] / "data" / "sample"
    d, c, t, e = (tmp_path / f"{n}.jsonl" for n in "dcte")
    m1([str(sample), "--out", str(d), "--quarantine", str(tmp_path / "q")])
    m2(["--in", str(d), "--out", str(c)])
    m3(["--in", str(c), "--out", str(t)])
    assert m4(["--in", str(t), "--out", str(e), "--dim", "64"]) == 0
    rows = [json.loads(x) for x in e.read_text().splitlines()]
    assert len(rows) == 5 and all(len(r["vector"]) == 64 for r in rows)
    assert rows[0]["model"] == "hashing-v1-d64"
