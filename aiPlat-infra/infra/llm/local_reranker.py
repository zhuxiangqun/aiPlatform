"""本地 CrossEncoder reranker 加载（唯一入口）。

非目标：不替代远程 rerank API；不负责 core 侧缓存。
入口：``load_local_reranker_model`` / ``predict_pairs_sync``。
"""

from __future__ import annotations

from typing import Any, List, Sequence, Tuple


def load_local_reranker_model(
    name: str,
    *,
    max_length: int = 512,
    trust_remote_code: bool = True,
    local_files_only: bool = False,
) -> Any:
    """加载本地 CrossEncoder 模型。

    Args:
        name: 模型名或本地路径。
        max_length: CrossEncoder 最大序列长度。
        trust_remote_code: 是否允许远程代码（与既有 adapter 行为对齐）。
        local_files_only: True 时禁止联网拉权重（core adapter 默认）。

    Returns:
        CrossEncoder 实例。

    Raises:
        ImportError: 未安装 sentence-transformers。
        Exception: 模型加载失败（原样抛出）。
    """
    # 为什么：F4 — CrossEncoder 直载只允许落在 infra
    from sentence_transformers import CrossEncoder

    kwargs: dict = {
        "max_length": max_length,
        "trust_remote_code": trust_remote_code,
    }
    if local_files_only:
        kwargs["local_files_only"] = True
    return CrossEncoder(name, **kwargs)


def predict_pairs_sync(
    model: Any, pairs: Sequence[Tuple[str, str]]
) -> List[float]:
    """同步对 (query, text) 对打分。

    Args:
        model: ``load_local_reranker_model`` 返回的模型（或兼容 ``predict``）。
        pairs: (query, passage) 列表。

    Returns:
        每对对应的 float 分数列表。
    """
    scores = model.predict(list(pairs))
    return [float(s) for s in scores]
