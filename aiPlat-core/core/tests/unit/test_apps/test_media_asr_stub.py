"""通用 ASR stub：fixture / 测真短路，不绑定具体业务应用。"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from core.apps.multimodal.media_ops import (
    fixture_stub_asr_result,
    is_fixture_media_path,
    resolve_asr_mode,
    transcribe_speech_asr,
)
from core.harness.execution.true_test_runtime import prepare_true_test_media_params


def test_is_fixture_media_path_generic():
    assert is_fixture_media_path("/Users/x/.aiplat/apps/anyapp/fixtures/with_audio.mp4")
    assert is_fixture_media_path(r"C:\aiplat\apps\demo\fixtures\a.mp4")
    assert is_fixture_media_path("upload://local.mp4")
    assert not is_fixture_media_path("/Users/x/.aiplat/apps/anyapp/media/task/video.mp4")
    assert not is_fixture_media_path("")


def test_resolve_asr_mode_priority(tmp_path, monkeypatch):
    monkeypatch.delenv("AIPLAT_MEDIA_ASR", raising=False)
    assert resolve_asr_mode(params={"asr_mode": "off"}) == "off"
    assert resolve_asr_mode(params={"asr_mode": "stub"}) == "stub"
    assert resolve_asr_mode(params={"asr_mode": "real"}) == "real"
    assert resolve_asr_mode(params={"_true_test": True}) == "stub"
    fixture = tmp_path / "apps" / "x" / "fixtures" / "a.mp4"
    fixture.parent.mkdir(parents=True)
    fixture.write_bytes(b"x")
    assert resolve_asr_mode(path=str(fixture)) == "stub"
    real = tmp_path / "apps" / "x" / "media" / "v.mp4"
    real.parent.mkdir(parents=True)
    real.write_bytes(b"x")
    assert resolve_asr_mode(path=str(real)) == "real"
    monkeypatch.setenv("AIPLAT_MEDIA_ASR", "stub")
    assert resolve_asr_mode(path=str(real)) == "stub"


def test_transcribe_stub_skips_whisper(monkeypatch, tmp_path):
    """stub 模式不得进入 InfraAudioAdapter / Whisper。"""
    called = {"n": 0}

    def _boom(*_a, **_k):
        called["n"] += 1
        raise AssertionError("whisper must not be called")

    monkeypatch.setattr(
        "core.apps.multimodal.media_ops._media_audio_adapter", _boom
    )
    fixture = tmp_path / "apps" / "demo" / "fixtures" / "with_audio.mp4"
    fixture.parent.mkdir(parents=True)
    fixture.write_bytes(b"fake")
    out = transcribe_speech_asr(str(fixture), work_dir=str(tmp_path / "w"))
    assert called["n"] == 0
    assert out.get("asr_method") == "fixture_stub"
    assert out.get("transcript")
    assert out.get("has_transcript") is True


def test_transcribe_true_test_param_stub(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "core.apps.multimodal.media_ops._media_audio_adapter",
        lambda: (_ for _ in ()).throw(AssertionError("no whisper")),
    )
    media = tmp_path / "media" / "real.mp4"
    media.parent.mkdir(parents=True)
    media.write_bytes(b"fake")
    out = transcribe_speech_asr(
        str(media),
        work_dir=str(tmp_path / "w"),
        params={"_true_test": True},
    )
    assert out.get("asr_method") == "fixture_stub"


def test_prepare_true_test_sets_generic_markers():
    out = prepare_true_test_media_params(
        {"url": "https://example.com/video.mp4", "app_name": "myapp"},
        skill="speech_analyzer",
    )
    assert out.get("_true_test") is True
    assert out.get("asr_mode") == "stub"
    assert out.get("app_name") == "myapp"
    # 不再硬编码 videosense
    assert "videosense" not in str(out.get("url") or "")


def test_fixture_stub_shape():
    r = fixture_stub_asr_result()
    assert r["status"] == "processed"
    assert isinstance(r["transcript_segments"], list) and r["transcript_segments"]
