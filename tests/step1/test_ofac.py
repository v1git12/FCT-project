import json
from pathlib import Path

from amie.step1_ingestion.ingest import ingest_ofac

FIX = Path(__file__).parent.parent / "fixtures" / "ofac"


def test_ofac_parses_joins_aliases_and_quarantines_bad_rows(tmp_path):
    docs = ingest_ofac(FIX / "sdn.csv", FIX / "alt.csv", tmp_path)
    by_id = {d.doc_id.split(":")[1]: d for d in docs}
    assert set(by_id) == {"9001", "9002", "9003"}
    ivan = by_id["9001"]
    assert ivan.title == "Ivan Petrovich TESTOV"  # 'FAMILY, Given' reordered for individuals
    assert ivan.metadata["aliases"].split(";") == ["Ivan TESTOFF", "Ivan PETROV"]
    assert ivan.metadata["program"] == "SYNTH-PROGRAM" and ivan.metadata["type"] == "individual"
    assert by_id["9002"].metadata["type"] == "entity" and by_id["9002"].title == by_id["9002"].text.split(";")[0]
    reasons = [json.loads(p.read_text())["reason"] for p in tmp_path.iterdir()]
    assert any("empty ent_num or name" in r for r in reasons)
    assert any("expected 12 columns" in r for r in reasons)
    assert any("alt row 4" in r for r in reasons)
    assert len(reasons) == 3


def test_ofac_works_without_alias_file(tmp_path):
    docs = ingest_ofac(FIX / "sdn.csv", None, tmp_path)
    assert len(docs) == 3 and docs[0].metadata["aliases"] == ""


def test_missing_sdn_file_is_quarantined(tmp_path):
    assert ingest_ofac(tmp_path / "nope.csv", None, tmp_path / "q") == []
    assert len(list((tmp_path / "q").iterdir())) == 1


def test_trailing_dos_eof_marker_is_not_quarantined(tmp_path):
    f = tmp_path / "sdn.csv"
    f.write_bytes(b'1,"A B",-0- ,"P",-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0- \r\n\x1a')
    assert len(ingest_ofac(f, None, tmp_path / "q")) == 1
    assert not (tmp_path / "q").exists()
