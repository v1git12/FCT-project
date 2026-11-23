import pytest

from amie.step4_embedding import cosine, embedder_for_model

pytest.importorskip("fastembed")


@pytest.fixture(scope="module")
def fe():
    try:
        return embedder_for_model("fastembed:paraphrase-multilingual-MiniLM-L12-v2")
    except Exception as e:  # noqa: BLE001 - any download/load failure means skip
        pytest.skip(f"model unavailable: {e}")


def test_semantic_and_cross_lingual_similarity(fe):
    fraud = fe.embed_query("charged with fraud")
    assert cosine(fraud, fe.embed_query("accused of embezzlement")) > cosine(
        fraud, fe.embed_query("weather forecast for tomorrow")
    )
    assert cosine(fe.embed_query("fraud"), fe.embed_query("мошенничество")) > 0.5


def test_unit_norm_and_empty_query(fe):
    v = fe.embed_query("Ivan Petrov")
    assert abs(sum(x * x for x in v) - 1.0) < 1e-3 and len(v) == fe.dim
    assert not any(fe.embed_query("  "))


def test_unknown_model_name_rejected():
    with pytest.raises(ValueError):
        embedder_for_model("mystery-model")
