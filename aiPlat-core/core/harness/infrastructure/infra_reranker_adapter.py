"""
InfraRerankerAdapter — cross-encoder reranker through infra model management.
Inherits BaseModelAdapter for shared model resolution + caching.

F4-debt-3：禁止本文件直载 CrossEncoder；加载/打分走 infra.llm.local_reranker。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .base_model_adapter import BaseModelAdapter


class InfraRerankerAdapter(BaseModelAdapter):
    """InfraRerankerAdapter。"""
    capability = "reranker"

    def _load_model(self, name: str) -> Any:
        # 为什么：F4-debt-3 — CrossEncoder 直载只在 infra；此处仅委托
        try:
            from infra.llm.local_reranker import load_local_reranker_model

            return load_local_reranker_model(
                name,
                max_length=512,
                trust_remote_code=True,
                local_files_only=True,
            )
        except ImportError:
            return None
        except Exception:
            return None

    def rerank(
        self, query: str, candidates: List[Dict[str, Any]], top_k: int = 8
    ) -> Optional[List[Dict[str, Any]]]:
        """rerank。

        Args:
            query: 查询。
            candidates: candidates 参数。
            top_k: top_k 参数。
        """
        model = self._get_model()
        if model is None:
            return None
        from infra.llm.local_reranker import predict_pairs_sync

        pairs = [(query, str(c.get("text", "")[:2000])) for c in candidates]
        scores = predict_pairs_sync(model, pairs)
        scored = list(zip(scores, candidates))
        scored.sort(key=lambda x: x[0], reverse=True)
        result = [c for _, c in scored[:top_k]]
        for i, c in enumerate(result):
            c["score"] = float(scores[i]) if i < len(scores) else c.get("score", 0.0)
        return result


def create_infra_reranker_adapter(**kwargs) -> InfraRerankerAdapter:
    """创建 infra_reranker_adapter。

    Args:
        kwargs: kwargs 参数。
    """
    return InfraRerankerAdapter(**kwargs)


__all__ = ["InfraRerankerAdapter", "create_infra_reranker_adapter"]
