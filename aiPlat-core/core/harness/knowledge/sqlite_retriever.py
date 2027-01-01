"""

SqliteEmbeddingRetriever — SQLite KB database bridge to the IRetriever interface.



Design principle (RAG unification):

  Paths 1 (sys_kb_retrieve) and 2 (intelligence/query) both read from the same

  SQLite kb_embeddings + kb_elements tables using numpy cosine similarity.

  This retriever wraps that data source in the IRetriever interface so that

  KnowledgeRetriever.search() can apply hybrid RRF, multi-factor rerank, and

  CRAG quality gate uniformly across all three retrieval paths.



Data schema (shared KB SQLite):

  kb_elements:   element_id, doc_id, type, page_idx, text, meta_json, tenant_id

  kb_embeddings: element_id, vector_json, tenant_id

"""



from __future__ import annotations



from core.harness.knowledge.domain_router import DomainRouter
import json as _json

import logging

import os

import sqlite3

import uuid

from typing import Any, Dict, List, Optional



from .retriever import IRetriever

from .types import (

    KnowledgeEntry,

    KnowledgeMetadata,

    KnowledgeQuery,

    KnowledgeResult,

    KnowledgeSource,

    KnowledgeStatus,

    KnowledgeType,

)



_log = logging.getLogger("knowledge.sqlite_retriever")





_KB_SCHEMA = """
CREATE TABLE IF NOT EXISTS kb_elements (
    element_id TEXT PRIMARY KEY, doc_id TEXT, type TEXT,
    page_idx INTEGER, text TEXT, meta_json TEXT, tenant_id TEXT);
CREATE TABLE IF NOT EXISTS kb_embeddings (
    element_id TEXT PRIMARY KEY, vector_json TEXT, tenant_id TEXT);
CREATE INDEX IF NOT EXISTS idx_kb_elems_tenant ON kb_elements(tenant_id);
CREATE INDEX IF NOT EXISTS idx_kb_emb_tenant ON kb_embeddings(tenant_id);
"""


def _ensure_kb_schema(conn) -> None:
    """P0-3: create kb_elements/kb_embeddings tables on demand (the class
    previously documented the schema but never created it — the vector KB
    was a half-built shell with no DDL)."""
    conn.executescript(_KB_SCHEMA)
    conn.commit()


class SqliteEmbeddingRetriever(IRetriever):

    """SqliteEmbeddingRetriever。"""
    def __init__(

        self,

        db_path: str = "",

        *,

        tenant_id: str = DomainRouter.default_tenant(),

        collection_id: str = DomainRouter.default_collection(),

        domain_id: str = None,

    ):

        """初始化。

        Args:
            db_path: db_path 参数。
            tenant_id: 租户 ID。
            collection_id: collection 标识。
            domain_id: domain 标识。
        """
        self._tenant_id = tenant_id

        self._collection_id = collection_id

        self._domain_id = domain_id

        if not db_path:

            root = os.path.expanduser(os.getenv("AIPLAT_KB_TENANTS_DIR", "~/.aiplat/kb/tenants"))

            db_path = os.path.join(root, tenant_id, "kb.sqlite3")

        self._db_path = db_path



    def _connect(self) -> sqlite3.Connection | None:

        try:
            os.makedirs(os.path.dirname(self._db_path), exist_ok=True)
            conn = sqlite3.connect(self._db_path)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.row_factory = sqlite3.Row
            _ensure_kb_schema(conn)
            return conn

        except Exception:

            return None



    # ── IRetriever implementation ──



    async def retrieve(self, query: KnowledgeQuery) -> List[KnowledgeResult]:

        """retrieve。

        Args:
            query: 查询。
        """
        if not query.query:

            return []

        conn = self._connect()

        if not conn:

            return []

        try:

            rows = self._load_embeddings(conn, query.query, query.limit)

            if not rows:

                return []

            qvec_norm = self._embed_query(query.query)

            if qvec_norm is None:

                return []

            scored = self._cosine_score(qvec_norm, rows)

            return self._to_results(scored[: query.limit])

        except Exception:

            return []

        finally:

            conn.close()



    async def get_by_id(self, entry_id: str) -> Optional[KnowledgeEntry]:

        """获取 by_id。

        Args:
            entry_id: entry 标识。
        """
        conn = self._connect()

        if not conn:

            return None

        try:

            row = conn.execute(

                "SELECT element_id, doc_id, type, page_idx, text, meta_json FROM kb_elements WHERE tenant_id=? AND element_id=?",

                (self._tenant_id, entry_id),

            ).fetchone()

            if not row:

                return None

            return self._row_to_entry(dict(row))

        except Exception:

            return None

        finally:

            conn.close()



    async def get_similar(self, entry: KnowledgeEntry, limit: int = 10) -> List[KnowledgeResult]:

        """获取 similar。

        Args:
            entry: entry 参数。
            limit: 返回条数上限。
        """
        return await self.retrieve(KnowledgeQuery(query=entry.content, limit=limit))



    async def add(self, entry: KnowledgeEntry) -> None:

        """add。

        Args:
            entry: entry 参数。
        """
        conn = self._connect()

        if not conn:

            return

        try:

            conn.execute(

                "INSERT OR REPLACE INTO kb_elements(element_id, doc_id, type, page_idx, text, meta_json, tenant_id) VALUES(?,?,?,?,?,?,?)",

                (entry.id, "doc-0", entry.type.value, 0, entry.content, "{}", self._tenant_id),

            )

            if entry.embedding:

                conn.execute(

                    "INSERT OR REPLACE INTO kb_embeddings(element_id, vector_json, tenant_id) VALUES(?,?,?)",

                    (entry.id, _json.dumps(entry.embedding), self._tenant_id),

                )

            conn.commit()

        except Exception as e:

            logging.debug(str(e), exc_info=True)

        finally:

            conn.close()



    async def add_batch(self, entries: List[KnowledgeEntry]) -> None:

        """add_batch。

        Args:
            entries: entries 参数。
        """
        for e in entries:

            await self.add(e)



    # ── internal ──



    def _load_embeddings(self, conn: sqlite3.Connection, query: str, limit: int) -> list:

        try:

            query_lower = query.lower()

            keyword_terms = [w for w in query_lower.split() if len(w) >= 2]

            conditions = "WHERE emb.tenant_id = ? AND emb.vector_json IS NOT NULL AND e.text IS NOT NULL AND length(e.text) > 0"

            params: list = [self._tenant_id]

            keyword_clauses: list = []



            # KB domain pre-filter: json_extract on meta_json.domain

            if self._domain_id:

                conditions += (

                    " AND (json_extract(e.meta_json, '$.domain') = ?"

                    "      OR json_extract(e.meta_json, '$.domain') IS NULL)"

                )

                params.append(self._domain_id)



            if keyword_terms:

                keyword_clauses = ["e.text LIKE ?"] * len(keyword_terms)

                conditions += f" AND ({' OR '.join(keyword_clauses)})"

                params += [f"%{t}%" for t in keyword_terms]

            sql = f"""

                SELECT e.element_id, e.doc_id, e.type, e.page_idx, e.text, e.cells_json, e.meta_json, emb.vector_json

                FROM kb_embeddings emb

                JOIN kb_elements e ON e.tenant_id = emb.tenant_id AND e.element_id = emb.element_id

                {conditions}

                LIMIT ?

            """

            params.append(max(limit * 5, 50))

            return conn.execute(sql, params).fetchall()

        except Exception:

            return []



    @staticmethod

    def _embed_query(query: str) -> Optional[Any]:

        try:

            from core.harness.knowledge.embedder import embed_text_semantic, hash_embed

            import numpy as np

            qvec = embed_text_semantic(query)

            if qvec is None:

                qvec = hash_embed(query)

            return np.array(qvec) / (np.linalg.norm(qvec) + 1e-8)

        except Exception:

            return None



    @staticmethod

    def _cosine_score(qvec_norm, rows) -> List[tuple]:

        import numpy as np

        scored = []

        for r in rows:

            try:

                vs = r["vector_json"]

                vec = np.array(_json.loads(vs) if isinstance(vs, str) else vs)

                vec_norm = vec / (np.linalg.norm(vec) + 1e-8)

                sim = float(np.dot(qvec_norm, vec_norm))

                if sim > 0.1:

                    scored.append((sim, dict(r)))

            except Exception:

                continue

        scored.sort(key=lambda x: x[0], reverse=True)

        return scored



    def _to_results(self, scored: List[tuple]) -> List[KnowledgeResult]:

        results: List[KnowledgeResult] = []

        for score, row in scored:

            entry = self._row_to_entry(row)

            results.append(KnowledgeResult(entry=entry, score=score))

        return results



    def _row_to_entry(self, row: dict) -> KnowledgeEntry:

        import json as _json

        content = str(row.get("text") or "")

        cells_raw = row.get("cells_json")

        metadata = KnowledgeMetadata(

            source=KnowledgeSource.FILE,

            tags=[str(row.get("type", "text"))],

        )

        if cells_raw:

            try:

                cells = _json.loads(cells_raw) if isinstance(cells_raw, str) else cells_raw

                if isinstance(cells, list) and cells:

                    metadata.tags.append("has_table")

                    if not content:

                        # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
                        # 原 `_cells_to_markdown` 为死名；公开符号为 cells_to_markdown
                        from core.api.core_facade import cells_to_markdown

                        content = cells_to_markdown(cells)

            except Exception:

                logging.getLogger(__name__).debug('_row_to_entry failed', exc_info=True)
        return KnowledgeEntry(

            id=str(row.get("element_id", uuid.uuid4().hex)),

            type=KnowledgeType.DOCUMENT,

            content=content,

            title=str(row.get("doc_id") or ""),

            metadata=metadata,

        )





def create_sqlite_retriever(

    db_path: str = "",

    *,

    tenant_id: str = DomainRouter.default_tenant(),

    collection_id: str = DomainRouter.default_collection(),

    domain_id: str = None,

    retrieval_strategy: str = "hybrid",

    rerank_enabled: bool = True,

    rerank_method: str = "multi_factor",

    rerank_top_k: int = 5,

    quality_gate_enabled: bool = True,

    quality_threshold: float = 0.3,

    hyde_enabled: bool = True,

) -> Any:

    """Create a KnowledgeRetriever backed by SQLite KB database.

    Args:
        db_path: db_path 参数。
        tenant_id: 租户 ID。
        collection_id: collection 标识。
        domain_id: domain 标识。
        retrieval_strategy: retrieval_strategy 参数。
        rerank_enabled: rerank_enabled 参数。
        rerank_method: rerank_method 参数。
        rerank_top_k: rerank_top_k 参数。
        quality_gate_enabled: quality_gate_enabled 参数。
        quality_threshold: quality_threshold 参数。
        hyde_enabled: hyde_enabled 参数。
    """

    from .retriever import KnowledgeRetriever



    hyde_model = None

    if hyde_enabled:

        try:

            from core.harness.utils.model_injection import best_model_for_purpose, create_selected_adapter

            hyde_model = create_selected_adapter(best_model_for_purpose("doc_llm"))

        except Exception:

            logging.getLogger(__name__).debug('create_sqlite_retriever failed', exc_info=True)


    return KnowledgeRetriever(

        retriever=SqliteEmbeddingRetriever(db_path=db_path, tenant_id=tenant_id, collection_id=collection_id, domain_id=domain_id),

        retrieval_strategy=retrieval_strategy,

        rerank_enabled=rerank_enabled,

        rerank_method=rerank_method,

        rerank_top_k=rerank_top_k,

        quality_gate_enabled=quality_gate_enabled,

        quality_threshold=quality_threshold,

        hyde_enabled=hyde_enabled and hyde_model is not None,

        hyde_model=hyde_model,

    )

