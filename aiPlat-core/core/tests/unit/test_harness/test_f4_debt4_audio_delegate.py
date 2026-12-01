"""F4-debt-4：InfraAudioAdapter 委托 infra.llm.local_whisper。"""

from __future__ import annotations

from pathlib import Path


def test_infra_audio_adapter_has_no_whisper_imports():
    """机读：adapter 源码不得直载 faster_whisper / openai whisper。"""
    path = (
        Path(__file__).resolve().parents[3]
        / "harness"
        / "infrastructure"
        / "infra_audio_adapter.py"
    )
    text = path.read_text(encoding="utf-8")
    assert "from faster_whisper" not in text
    assert "import faster_whisper" not in text
    assert "import whisper" not in text
    assert "from infra.llm.local_whisper import" in text


def test_infra_audio_adapter_transcribe_delegates(monkeypatch):
    """transcribe 优先走 faster-whisper infra 入口。"""
    calls: list[str] = []

    class _Model:
        pass

    def _fake_load(name, *, device="cpu", compute_type="int8"):
        calls.append(f"load:{name}:{device}:{compute_type}")
        return _Model()

    def _fake_fw(model, audio_path, *, language=None):
        calls.append(f"fw:{audio_path}:{language}")
        return [{"start_ms": 0, "end_ms": 100, "text": "hi"}]

    monkeypatch.setattr(
        "infra.llm.local_whisper.load_faster_whisper_model", _fake_load
    )
    monkeypatch.setattr(
        "infra.llm.local_whisper.transcribe_faster_whisper_sync", _fake_fw
    )

    from core.harness.infrastructure.infra_audio_adapter import InfraAudioAdapter

    adapter = InfraAudioAdapter(model_name="tiny")
    out = adapter.transcribe("/tmp/a.wav", language="zh")
    assert out == [{"start_ms": 0, "end_ms": 100, "text": "hi"}]
    assert any(c.startswith("load:tiny:") for c in calls)
    assert "fw:/tmp/a.wav:zh" in calls


def test_infra_audio_adapter_detect_language_delegates(monkeypatch):
    """detect_language 委托 infra。"""

    class _Model:
        pass

    monkeypatch.setattr(
        "infra.llm.local_whisper.load_faster_whisper_model",
        lambda *a, **k: _Model(),
    )
    monkeypatch.setattr(
        "infra.llm.local_whisper.detect_language_sync",
        lambda model, path: {"language_code": "en", "language_probability": 0.9},
    )

    from core.harness.infrastructure.infra_audio_adapter import InfraAudioAdapter

    out = InfraAudioAdapter(model_name="tiny").detect_language("/tmp/b.wav")
    assert out["language_code"] == "en"
    assert out["language_probability"] == 0.9
