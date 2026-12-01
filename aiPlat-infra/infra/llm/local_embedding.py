"""本地 embedding 模型加载（SentenceTransformer 唯一入口）。

非目标：不替代远程 OpenAI-compatible embed；不负责 core 侧缓存策略。
入口：``load_local_embedding_model`` / ``encode_texts_sync``。
"""

from __future__ import annotations

from typing import Any, List


def load_local_embedding_model(name: str, *, local_files_only: bool = False) -> Any:
    """加载本地 SentenceTransformer 模型。

    Args:
        name: 模型名或本地路径。
        local_files_only: True 时禁止联网拉权重（core adapter 默认）。

    Returns:
        SentenceTransformer 实例。

    Raises:
        ImportError: 未安装 sentence-transformers。
        Exception: 模型加载失败（原样抛出）。
    """
    # 为什么：F4 — ST 直载只允许落在 infra，core adapter 不得 import sentence_transformers
    from sentence_transformers import SentenceTransformer

    kwargs: dict = {}
    if local_files_only:
        kwargs["local_files_only"] = True
    return SentenceTransformer(name, **kwargs)


def encode_texts_sync(model: Any, texts: List[str]) -> List[List[float]]:
    """同步批量编码文本。

    Args:
        model: ``load_local_embedding_model`` 返回的模型（或兼容 ``encode``）。
        texts: 待编码文本列表。

    Returns:
        每个文本对应的 float 向量列表。
    """
    embeddings = model.encode(texts, show_progress_bar=False)
    return [[float(v) for v in emb] for emb in embeddings]
