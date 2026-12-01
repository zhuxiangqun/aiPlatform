"""F4-debt-3：InfraRerankerAdapter 委托 infra.llm.local_reranker。"""

from __future__ import annotations

from pathlib import Path


def test_infra_reranker_adapter_has_no_crossencoder_import():
    """机读：adapter 源码不得出现 sentence_transformers / CrossEncoder 导入。"""
    path = (
        Path(__file__).resolve().parents[3]
        / "harness"
        / "infrastructure"
        / "infra_reranker_adapter.py"
    )
    text = path.read_text(encoding="utf-8")
    assert "from sentence_transformers" not in text
    assert "import sentence_transformers" not in text
    assert "from infra.llm.local_reranker import" in text


def test_infra_reranker_adapter_load_delegates(monkeypatch):
    """_load_model / rerank 走 infra 入口。"""
    calls: list[str] = []

    def _fake_load(name: str, **kwargs):
        calls.append(f"load:{name}:{kwargs.get('local_files_only')}")
        return object()

    def _fake_predict(model, pairs):
        calls.append(f"predict:{len(pairs)}")
        # higher score for first pair
        return [float(len(pairs) - i) for i in range(len(pairs))]

    monkeypatch.setattr(
        "infra.llm.local_reranker.load_local_reranker_model", _fake_load
    )
    monkeypatch.setattr(
        "infra.llm.local_reranker.predict_pairs_sync", _fake_predict
    )

    from core.harness.infrastructure.infra_reranker_adapter import (
        InfraRerankerAdapter,
    )

    adapter = InfraRerankerAdapter(model_name="unit-rerank")
    model = adapter._load_model("unit-rerank")
    assert model is not None
    monkeypatch.setattr(adapter, "_get_model", lambda: model)
    out = adapter.rerank(
        "q",
        [{"text": "a"}, {"text": "b"}, {"text": "c"}],
        top_k=2,
    )
    assert out is not None and len(out) == 2
    assert any(c.startswith("load:unit-rerank:True") for c in calls)
    assert "predict:3" in calls
