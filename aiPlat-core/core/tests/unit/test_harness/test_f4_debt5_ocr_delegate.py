"""F4-debt-5：OCR paddle 加载委托 infra.llm.local_ocr。"""

from __future__ import annotations

from pathlib import Path


def test_infra_ocr_adapter_no_paddleocr_import():
    path = (
        Path(__file__).resolve().parents[3]
        / "harness"
        / "infrastructure"
        / "infra_ocr_adapter.py"
    )
    text = path.read_text(encoding="utf-8")
    assert "from paddleocr import" not in text
    assert "import paddleocr" not in text
    assert "from infra.llm.local_ocr import" in text


def test_get_paddle_ocr_delegates(monkeypatch):
    calls: list[str] = []

    def _fake(*, lang="ch", use_angle_cls=True):
        calls.append(f"{lang}:{use_angle_cls}")
        return object()

    monkeypatch.setattr("infra.llm.local_ocr.load_paddle_ocr", _fake)
    import core.harness.infrastructure.infra_ocr_adapter as ocr

    ocr._PADDLE_OCR_CACHE.clear()
    m = ocr._get_paddle_ocr(lang="en")
    assert m is not None
    assert "en:True" in calls
