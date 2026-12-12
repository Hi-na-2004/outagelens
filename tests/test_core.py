import math

import pytest

from app.metrics import mrr, ndcg_at_k, percentile, recall_at_k
from app.services.chunking import chunk_text
from app.services.extraction import heuristic_category
from app.services.retrieval import rrf_fuse, _tokens


def test_chunk_overlap_and_coverage():
    text = " ".join(f"w{i}" for i in range(500))
    chunks = chunk_text(text, max_words=200, overlap=50)
    assert chunks[0].split()[-50:] == chunks[1].split()[:50]
    assert "w499" in chunks[-1]


def test_chunk_short_and_empty():
    assert chunk_text("") == []
    assert chunk_text("a b c", 200, 40) == ["a b c"]


def test_chunk_rejects_bad_overlap():
    with pytest.raises(ValueError):
        chunk_text("a b c", 10, 10)


def test_rrf_prefers_items_ranked_high_in_both_lists():
    fused = rrf_fuse([[1, 2, 3], [3, 1, 4]], k=60)
    assert [cid for cid, _ in fused][:2] == [1, 3]
    assert math.isclose(dict(fused)[1], 1 / 61 + 1 / 62)


def test_tokens_drops_short_words_and_dupes():
    assert _tokens("DNS is down, DNS!") == ["dns", "down"]


def test_metrics():
    ranked = ["a", "b", "c", "d"]
    assert recall_at_k(ranked, ["b", "z"], 2) == 0.5
    assert mrr(ranked, ["c"]) == pytest.approx(1 / 3)
    assert ndcg_at_k(ranked, ["a"], 10) == 1.0
    assert ndcg_at_k(ranked, ["z"], 10) == 0.0
    assert percentile([1, 2, 3, 4, 5], 50) == 3


def test_heuristic_category():
    assert heuristic_category("We deployed a release and had to roll back the rollout") == "bad_deploy"
    assert heuristic_category("nothing recognisable here") == "unknown"


def test_onnx_model_name_maps_cross_encoder_to_xenova():
    from app.services.rerank import onnx_model_name

    assert onnx_model_name("cross-encoder/ms-marco-MiniLM-L-6-v2") == "Xenova/ms-marco-MiniLM-L-6-v2"
    assert onnx_model_name("Xenova/other") == "Xenova/other"


def test_normalize_gives_unit_vectors():
    import numpy as np

    from app.services.embeddings import _normalize

    out = _normalize(np.array([[3.0, 4.0], [0.0, 0.0]]))
    assert out[0] == pytest.approx([0.6, 0.8])
    assert out[1] == pytest.approx([0.0, 0.0])  # zero vector stays finite


def test_rerank_top_limits_cross_encoder_input(monkeypatch):
    from app.config import get_settings
    from app.services import retrieval

    chunks = [{"id": i, "incident_id": i, "content": f"chunk {i}"} for i in range(1, 31)]
    monkeypatch.setattr(retrieval.embeddings, "embed_query", lambda q: [0.0])
    monkeypatch.setattr(
        retrieval, "_query",
        lambda sql, params: [{"id": i, "url": f"u{i}", "title": "", "company": "", "year": 0,
                              "category": "", "summary": "", "root_cause": "", "detection": "",
                              "mitigation": "", "prevention": "", "impact": ""} for i in params[0]]
        if "FROM incidents WHERE id = ANY" in sql else chunks,
    )
    seen = {}

    def fake_scores(query, passages):
        seen["n"] = len(passages)
        return list(range(len(passages)))  # last passage scores highest

    monkeypatch.setattr(retrieval.reranker, "score_pairs", fake_scores)
    monkeypatch.setattr(get_settings(), "rerank_top", 10)
    out = retrieval.search("db pool full", mode="vector", rerank=True, top_k=3)
    assert seen["n"] == 10
    assert [r["url"] for r in out["results"]] == ["u10", "u9", "u8"]
