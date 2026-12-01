"""本地 OCR 引擎加载（PaddleOCR 唯一入口）。

非目标：不替代 Tesseract 路径产品策略；不负责 core 侧缓存键。
入口：``load_paddle_ocr``。
"""

from __future__ import annotations

from typing import Any


def load_paddle_ocr(*, lang: str = "ch", use_angle_cls: bool = True) -> Any:
    """加载 PaddleOCR 实例。

    Args:
        lang: 语种（如 ``ch`` / ``en``）。
        use_angle_cls: 是否启用方向分类。

    Returns:
        PaddleOCR 实例。

    Raises:
        ImportError: 未安装 paddleocr。
        Exception: 加载失败（原样抛出）。
    """
    # 为什么：F4 — paddleocr 直载只允许落在 infra
    from paddleocr import PaddleOCR  # type: ignore

    return PaddleOCR(use_angle_cls=use_angle_cls, lang=lang)
