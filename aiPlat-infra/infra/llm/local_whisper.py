"""本地 Whisper STT 加载（faster-whisper / openai-whisper 唯一入口）。

非目标：不做 TTS；不负责 core 侧模型名解析 / 缓存策略。
入口：``load_faster_whisper_model`` / ``detect_language_sync`` /
``transcribe_faster_whisper_sync`` / ``transcribe_openai_whisper_sync``。
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

_log = logging.getLogger("infra.llm.local_whisper")


def load_faster_whisper_model(
    name: str,
    *,
    device: str = "cpu",
    compute_type: str = "int8",
) -> Any:
    """加载 faster-whisper ``WhisperModel``。

    Args:
        name: 模型名（如 ``tiny`` / ``base``）或本地路径。
        device: 推理设备。
        compute_type: 量化/计算类型。

    Returns:
        WhisperModel 实例。

    Raises:
        ImportError: 未安装 faster-whisper。
        Exception: 模型加载失败（原样抛出）。
    """
    # 为什么：F4 — faster_whisper 直载只允许落在 infra
    from faster_whisper import WhisperModel

    return WhisperModel(name, device=device, compute_type=compute_type)


def detect_language_sync(model: Any, audio_path: str) -> Dict[str, Any]:
    """用已加载 Whisper 模型做语种识别（丢弃转写正文）。

    Args:
        model: ``load_faster_whisper_model`` 返回值。
        audio_path: 音频文件路径。

    Returns:
        含 ``language_code``；可选 ``language_probability``。
    """
    segments, info = model.transcribe(
        audio_path,
        beam_size=1,
        vad_filter=True,
        without_timestamps=True,
    )
    for _ in segments:
        pass
    out: Dict[str, Any] = {
        "language_code": str(getattr(info, "language", "") or "").strip().lower()
        or "unknown",
    }
    conf = getattr(info, "language_probability", None)
    if conf is not None:
        try:
            out["language_probability"] = float(conf)
        except (TypeError, ValueError):
            # 为什么：语种置信度非数值时降级省略字段，不阻断识别结果
            _log.debug("language_probability not numeric: %r", conf)
    return out


def transcribe_faster_whisper_sync(
    model: Any,
    audio_path: str,
    *,
    language: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """faster-whisper 转写为 ``[{start_ms,end_ms,text}]``。

    Args:
        model: ``load_faster_whisper_model`` 返回值。
        audio_path: 音频路径。
        language: 语种；``None`` 表示自动。

    Returns:
        分段列表。
    """
    segs, _info = model.transcribe(audio_path, language=language, vad_filter=True)
    out: List[Dict[str, Any]] = []
    for s in segs:
        txt = str(getattr(s, "text", "") or "").strip()
        if not txt:
            continue
        out.append(
            {
                "start_ms": int(float(getattr(s, "start", 0.0)) * 1000),
                "end_ms": int(float(getattr(s, "end", 0.0)) * 1000),
                "text": txt,
            }
        )
    return out


def transcribe_openai_whisper_sync(
    model_name: str,
    audio_path: str,
    *,
    language: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """openai-whisper 回退转写。

    Args:
        model_name: whisper 模型名。
        audio_path: 音频路径。
        language: 语种；``None`` 表示自动。

    Returns:
        分段列表。

    Raises:
        ImportError: 未安装 openai-whisper。
        Exception: 转写失败（原样抛出）。
    """
    # 为什么：F4 — openai whisper 回退也只允许在 infra
    import whisper

    model = whisper.load_model(model_name)
    result = model.transcribe(audio_path, language=language, verbose=False)
    return [
        {
            "start_ms": int(s.get("start", 0) * 1000),
            "end_ms": int(s.get("end", 0) * 1000),
            "text": str(s.get("text", "")).strip(),
        }
        for s in result.get("segments", [])
    ]
