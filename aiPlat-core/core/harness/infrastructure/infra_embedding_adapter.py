"""
InfraEmbeddingAdapter — embedding through infra model management.
Inherits BaseModelAdapter for shared model resolution + caching.

F4-debt-2：禁止本文件直载本地向量库；加载/编码走 infra.llm.local_embedding。
"""

from __future__ import annotations

from typing import Any, List

from .base_model_adapter import BaseModelAdapter, get_cached_model


class InfraEmbeddingAdapter(BaseModelAdapter):
    """InfraEmbeddingAdapter。"""
    capability = "embedding"

    def _load_model(self, name: str) -> Any:  # noqa: boundary — legitimate adapter override
        # 为什么：F4-debt-2 — ST 直载只在 infra；此处仅委托
        try:
            from infra.llm.local_embedding import load_local_embedding_model

            return load_local_embedding_model(name, local_files_only=True)
        except ImportError:
            return None
        except Exception:
            return None  # Network errors, huggingface unreachable

    def embed_sync(self, text: str) -> List[float]:
        """embed_sync。

        Args:
            text: text 参数。
        """
        model = self._get_model()
        if model is None:
            raise RuntimeError("No embedding model available")
        from infra.llm.local_embedding import encode_texts_sync

        return encode_texts_sync(model, [text])[0]

    def embed_batch_sync(self, texts: List[str]) -> List[List[float]]:
        """embed_batch_sync。

        Args:
            texts: texts 参数。
        """
        model = self._get_model()
        if model is None:
            raise RuntimeError("No embedding model available")
        from infra.llm.local_embedding import encode_texts_sync

        return encode_texts_sync(model, texts)

    async def embed(self, text: str) -> List[float]:
        """embed。

        Args:
            text: text 参数。
        """
        import asyncio
        return await asyncio.to_thread(self.embed_sync, text)

    async def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """embed_batch。

        Args:
            texts: texts 参数。
        """
        import asyncio
        return await asyncio.to_thread(self.embed_batch_sync, texts)


def create_infra_embedding_adapter(**kwargs) -> InfraEmbeddingAdapter:
    """创建 infra_embedding_adapter。

    Args:
        kwargs: kwargs 参数。
    """
    return InfraEmbeddingAdapter(**kwargs)


def _get_semantic_model() -> Any:
    """Legacy loader — delegates to InfraEmbeddingAdapter for compat."""
    return get_cached_model("embedding", lambda name: InfraEmbeddingAdapter(model_name=name), model_name="")


__all__ = ["InfraEmbeddingAdapter", "create_infra_embedding_adapter", "_get_semantic_model"]
