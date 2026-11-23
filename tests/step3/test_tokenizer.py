import pytest

from amie.step3_tokenization import name_key, tokenize
from amie.step3_tokenization.__main__ import main
from amie.step3_tokenization.tokenizer import subwords


@pytest.mark.parametrize("variant", ["Petrov", "Petroff", "Petrow", "Pétrov", "ПЕТРОВ", "Петров"])
def test_name_variants_share_a_key(variant):
    assert name_key(variant) == "petrov"


def test_full_name_key_matches_across_scripts():
    assert name_key("Иван Петров Тестов") == name_key("Ivan Petroff Testov")


def test_different_names_stay_different():
    assert name_key("Petrov") != name_key("Petrova")


def test_subwords_have_boundaries():
    assert subwords("petrov") == ["<pe", "pet", "etr", "tro", "rov", "ov>"]
    assert subwords("a") == ["<a>"]


def test_tokenize_emits_word_and_subword_tokens():
    toks = tokenize("Ivan Petroff")
    assert "w:ivan" in toks and "w:petrov" in toks and "g:<pe" in toks


def test_empty_and_punctuation_only():
    assert tokenize("") == [] and tokenize("... --") == []


def test_cli_end_to_end(tmp_path):
    import json

    from amie.step2_chunking.__main__ import main as m2

    src = tmp_path / "docs.jsonl"
    from amie.step1_ingestion.__main__ import main as m1

    sample = __import__("pathlib").Path(__file__).parents[2] / "data" / "sample"
    m1([str(sample), "--out", str(src), "--quarantine", str(tmp_path / "q")])
    m2(["--in", str(src), "--out", str(tmp_path / "c.jsonl")])
    assert main(["--in", str(tmp_path / "c.jsonl"), "--out", str(tmp_path / "t.jsonl")]) == 0
    rows = [json.loads(line) for line in (tmp_path / "t.jsonl").read_text().splitlines()]
    assert len(rows) == 5 and all(r["tokens"] for r in rows)
    assert any("ivan petrov testov" in r["entity_keys"] for r in rows)
