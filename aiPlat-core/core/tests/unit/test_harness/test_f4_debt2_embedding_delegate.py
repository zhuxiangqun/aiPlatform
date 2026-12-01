"""F4-debt-2：InfraEmbeddingAdapter 委托 infra.llm.local_embedding。"""

from __future__ import annotations

from pathlib import Path


def test_infra_embedding_adapter_has_no_sentence_transformers_import():
    """机读：adapter 源码不得出现 sentence_transformers 导入。"""
    path = (
        Path(__file__).resolve().parents[3]
        / "harness"
        / "infrastructure"
        / "infra_embedding_adapter.py"
    )
    text = path.read_text(encoding="utf-8")
    assert "import sentence_transformers" not in text
    assert "from sentence_transformers" not in text
    assert "from infra.llm.local_embedding import" in text


def test_infra_embedding_adapter_load_delegates(monkeypatch):
    """_load_model / encode 走 infra 入口。"""
    calls: list[str] = []

    def _fake_load(name: str, *, local_files_only: bool = False):
        calls.append(f"load:{name}:{local_files_only}")
        return object()

    def _fake_encode(model, texts):
        calls.append(f"encode:{len(texts)}")
        return [[0.1, 0.2] for _ in texts]

    monkeypatch.setattr(
        "infra.llm.local_embedding.load_local_embedding_model", _fake_load
    )
    monkeypatch.setattr(
        "infra.llm.local_embedding.encode_texts_sync", _fake_encode
    )

    from core.harness.infrastructure.infra_embedding_adapter import (
        InfraEmbeddingAdapter,
    )

    adapter = InfraEmbeddingAdapter(model_name="unit-model")
    model = adapter._load_model("unit-model")
    assert model is not None
    # bypass cache: call encode helpers with injected model
    adapter._model = model  # type: ignore[attr-defined]
    # BaseModelAdapter may use get_cached_model — force via public sync API
    # by stubbing _get_model
    monkeypatch.setattr(adapter, "_get_model", lambda: model)
    vec = adapter.embed_sync("hello")
    batch = adapter.embed_batch_sync(["a", "b"])
    assert vec == [0.1, 0.2]
    assert batch == [[0.1, 0.2], [0.1, 0.2]]
    assert any(c.startswith("load:unit-model:True") for c in calls)
    assert "encode:1" in calls and "encode:2" in calls
