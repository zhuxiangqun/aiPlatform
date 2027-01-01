"""
Knowledge System Module

Provides knowledge management: types, retrieval.
"""

from .types import (
    KnowledgeType,
    KnowledgeSource,
    KnowledgeStatus,
    KnowledgeMetadata,
    KnowledgeEntry,
    KnowledgeQuery,
    KnowledgeResult,
)

from .retriever import (
    IRetriever,
    IEmbedder,
    HashEmbedder,
    SimpleEmbedder,
    InMemoryRetriever,
    VectorStoreRetriever,
    KnowledgeRetriever,
    create_retriever,
    create_vector_retriever,
)

from .sqlite_retriever import (
    SqliteEmbeddingRetriever,
    create_sqlite_retriever,
)

from .embedder import (
    SemanticEmbedder,
    create_default_embedder,
)

from .utils import (
    extract_keywords,
    score_text,
    text_quality_score,
    is_low_quality_video_ocr,
    element_source,
)

from .callbacks import (
    KBIngestCallback,
    KBQueryCallback,
    KBEnqueueIngestCallback,
    KBLoadDocKindsCallback,
)

# 为什么：F2 禁 harness→apps 直导；model_fingerprint/audit 请经 CoreFacade /
# core.apps.evaluation.*（本包不再做 apps 再导出，避免 residual 边）。

__all__ = [
    "KnowledgeType",
    "KnowledgeSource",
    "KnowledgeStatus",
    "KnowledgeMetadata",
    "KnowledgeEntry",
    "KnowledgeQuery",
    "KnowledgeResult",
    "IRetriever",
    "IEmbedder",
    "HashEmbedder",
    "SimpleEmbedder",
    "SemanticEmbedder",
    "InMemoryRetriever",
    "VectorStoreRetriever",
    "KnowledgeRetriever",
    "create_retriever",
    "create_vector_retriever",
    "create_sqlite_retriever",
    "SqliteEmbeddingRetriever",
    "create_default_embedder",
    "extract_keywords",
    "score_text",
    "text_quality_score",
    "is_low_quality_video_ocr",
    "element_source",
    "KBIngestCallback",
    "KBQueryCallback",
    "KBEnqueueIngestCallback",
    "KBLoadDocKindsCallback",
]
