"""
Knowledge Pipeline — LLM-driven document entity extraction (Phase 1, 2026-07-30).

Three-step pipeline:
  1. DocumentIngestor: PDF/Word/text → chunked segments
  2. EntityExtractor: LLM call → entities + relations + confidence
  3. DraftYamlWriter: output to ~/.aiplat/ontologies/drafts/

Confidence routing:
  ≥ 0.85 → auto-write draft YAML
  0.60–0.85 → pending_extractions (FDE workbench review)
  < 0.60 → discarded (logged)
"""
from __future__ import annotations

import json
import logging
import os
import re
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Literal

from core.harness.knowledge.domain_router import DomainRouter
logger = logging.getLogger(__name__)

# Factory extraction: avoid thousands of LLM calls on large decks/PDFs.
# Override with AIPLAT_EXTRACT_MAX_CHUNKS (default 8 ≈ 16k chars).
def _extract_max_chunks() -> int:
    try:
        return max(1, int(os.getenv("AIPLAT_EXTRACT_MAX_CHUNKS", "8")))
    except ValueError:
        return 8


_BINARY_EXTS = {
    ".pdf", ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx",
    ".odt", ".odp", ".ods", ".rtf", ".epub",
}


def file_bytes_to_text(raw: bytes, filename: str = "uploaded_doc") -> Dict[str, Any]:
    """Parse uploaded bytes into plain text for entity extraction.

    Args:
        raw: raw 参数。
        filename: filename 参数。
    """
    name = filename or "uploaded_doc"
    ext = os.path.splitext(name)[1].lower()
    kind_map = {
        ".pdf": "pdf", ".doc": "docx", ".docx": "docx",
        ".ppt": "pptx", ".pptx": "pptx",
        ".xls": "xlsx", ".xlsx": "xlsx",
        ".md": "md", ".markdown": "md",
        ".html": "html", ".htm": "html",
        ".csv": "csv", ".txt": "txt", ".json": "json",
    }
    kind = kind_map.get(ext, ext.lstrip(".") or "txt")

    text = ""
    parser = "utf8"
    tmp_path = ""
    try:
        if ext in _BINARY_EXTS or (raw[:4] == b"%PDF") or (raw[:2] == b"PK"):
            import tempfile
            suffix = ext if ext else ".bin"
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                tmp.write(raw)
                tmp_path = tmp.name
            from core.api.core_facade import kb_parse_document
            elements = kb_parse_document(tmp_path, kind) or []
            parts = []
            for el in elements:
                if not isinstance(el, dict):
                    continue
                t = (el.get("text") or "").strip()
                if t:
                    parts.append(t)
            text = "\n\n".join(parts)
            parser = f"kb_parse:{kind}"
        else:
            text = raw.decode("utf-8", errors="replace")
            parser = "utf8"
    except Exception:
        logger.warning("file_bytes_to_text parse failed for %s", name, exc_info=True)
        # Last resort: only if looks like text
        guess = raw.decode("utf-8", errors="replace")
        printable = sum(1 for c in guess[:4000] if c.isprintable() or c in "\n\r\t")
        if printable / max(len(guess[:4000]), 1) >= 0.85:
            text = guess
            parser = "utf8_fallback"
        else:
            text = ""
            parser = "failed"
    finally:
        if tmp_path:
            try:
                os.unlink(tmp_path)
            except OSError:  # noqa: cleanup-best-effort
                pass

    # Strip NULs / control noise from bad fallbacks
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", text or "")
    text = re.sub(r"[ \t]{3,}", "  ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()

    max_chars = _extract_max_chunks() * 2000
    truncated = False
    if len(text) > max_chars:
        text = text[:max_chars]
        truncated = True

    return {
        "text": text,
        "parser": parser,
        "char_count": len(text),
        "truncated": truncated,
        "max_chars": max_chars,
        "filename": name,
        "kind": kind,
    }


# ═══════════════════════════════════════════════════════════
# Data models
# ═══════════════════════════════════════════════════════════

@dataclass
class ExtractedEntity:
    """ExtractedEntity。"""
    name: str
    class_type: str  # 人物|组织|产品|地点|时间|事件|文档|概念|方法
    attributes: Dict[str, Any] = field(default_factory=dict)
    confidence: float = 0.0
    evidence: str = ""
    source_doc: str = ""
    source_offset: int = 0
    entity_id: str = ""


@dataclass
class ExtractedRelation:
    """ExtractedRelation。"""
    source_entity: str
    relation_type: str  # 属于|参与|负责|包含|依赖|导致|演化为|部署于|开始于|结束于
    target_entity: str
    confidence: float = 0.0
    evidence: str = ""
    source_doc: str = ""


@dataclass
class ExtractionResult:
    """ExtractionResult。"""
    extraction_id: str
    domain_id: str
    source_doc: str
    entities: List[ExtractedEntity] = field(default_factory=list)
    relations: List[ExtractedRelation] = field(default_factory=list)
    overall_confidence: float = 0.0
    status: str = "pending"  # pending | confirmed | rejected | auto_accepted
    created_at: str = ""
    draft_yaml_path: str = ""


# ═══════════════════════════════════════════════════════════
# Prompt template
# ═══════════════════════════════════════════════════════════

EXTRACTION_PROMPT = """你是企业知识抽取专家。从以下文本中抽取实体和关系。

预定义实体类型（只使用这些）:
  {class_list}

预定义关系类型（只使用这些）:
  属于, 参与, 负责, 包含, 依赖, 导致, 演化为, 部署于, 开始于, 结束于

输出严格 JSON（不含 markdown 标记）:
{{
  "entities": [
    {{"name": "实体名", "class_type": "预定义类型", "attributes": {{}}, "evidence": "原文证据"}}
  ],
  "relations": [
    {{"source": "实体A", "type": "关系类型", "target": "实体B", "evidence": "原文证据"}}
  ],
  "overall_confidence": 0.0
}}

待抽取文本:
{chunk_text}"""

# P2-3 闭环（2026-08-25）：EXTRACTION_PROMPT 注册进 prompt_loader（模板治理，§17 内容归属）。
# prompt_loader 约定 ${var} 占位符；模块常量用 .format() 的 {var}——注册时转换占位符。
# 模块级常量保留向后兼容；新路径经 prompt_loader._sync_resolve("knowledge-extraction") 读取。
try:
    from core.harness.utils.prompt_loader import _register as _register_prompt
    _register_prompt(
        "knowledge-extraction",
        EXTRACTION_PROMPT.replace("{chunk_text}", "${chunk_text}").replace("{class_list}", "${class_list}"),
        category="knowledge",
        variables=["chunk_text", "class_list"],
        version="1.1.0",
    )
except Exception:  # noqa: BLE001  # 注册失败不影响导入（prompt_loader 为可选依赖）
    pass


# ═══════════════════════════════════════════════════════════
# Step 1: Document Ingestor
# ═══════════════════════════════════════════════════════════

class DocumentIngestor:
    """Split document text into LLM-friendly chunks (~2000 chars each)."""

    MAX_CHUNK_SIZE = 2000

    def ingest(self, text: str, doc_name: str = "unknown", *, max_chunks: int | None = None) -> List[Dict[str, Any]]:
        """Return list of {offset, text, doc_name} chunks (capped for factory speed).

        Args:
            text: text 参数。
            doc_name: doc_name 参数。
            max_chunks: max_chunks 参数。
        """
        limit = max_chunks if max_chunks is not None else _extract_max_chunks()
        chunks = []
        offset = 0
        while offset < len(text) and len(chunks) < limit:
            chunk = text[offset:offset + self.MAX_CHUNK_SIZE]
            # Try to break at sentence boundary
            if len(chunk) == self.MAX_CHUNK_SIZE and offset + self.MAX_CHUNK_SIZE < len(text):
                last_period = max(chunk.rfind("。"), chunk.rfind(". "), chunk.rfind("\n"), 0)
                if last_period > self.MAX_CHUNK_SIZE // 2:
                    chunk = chunk[:last_period + 1]
            piece = chunk.strip()
            if piece:
                chunks.append({"offset": offset, "text": piece, "doc_name": doc_name})
            offset += len(chunk) if chunk else self.MAX_CHUNK_SIZE
        return chunks


# ═══════════════════════════════════════════════════════════
# Step 2: Entity Extractor (LLM-driven)
# ═══════════════════════════════════════════════════════════

class EntityExtractor:
    """Call LLM to extract entities and relations from a text chunk."""

    # P2-3/Q3 闭环（2026-08-25）：VALID_CLASS_TYPES 从硬编码改为配置驱动——
    # 有 domain_id 时读域本体 YAML 类清单（ontology_loader），无则回退通用默认集。
    # 硬编码默认集保留为兜底（非域上下文抽取仍可用）。
    VALID_CLASS_TYPES = {"人物", "组织", "产品", "地点", "时间", "事件", "文档", "概念", "方法"}
    VALID_RELATION_TYPES = {"属于", "参与", "负责", "包含", "依赖", "导致", "演化为", "部署于", "开始于", "结束于"}

    @staticmethod
    def _domain_class_types(domain_id: str) -> Optional[set]:
        """读域本体 YAML 的类清单（含 synonyms/categories）；无 domain 或加载失败返回 None。"""
        if not domain_id:
            return None
        try:
            import os as _os
            from core.utils.paths import get_aiplat_data_dir
            path = get_aiplat_data_dir(f"ontologies/{domain_id}.yaml")
            if not _os.path.exists(path):
                return None
            from core.harness.knowledge.ontology_loader import load_ontology_from_yaml
            domain = load_ontology_from_yaml(path)
            labels = set()
            for cls in domain.classes:
                labels.add(cls.label)
                labels.update(cls.allowed_categories or [])
                labels.update(cls.synonyms or [])
            return labels if labels else None
        except Exception:  # noqa: BLE001
            return None

    def _effective_class_types(self, domain_id: str) -> set:
        return self._domain_class_types(domain_id) or self.VALID_CLASS_TYPES

    async def extract(self, chunk: Dict[str, Any], domain_id: str = "") -> Dict[str, Any]:
        """Extract entities + relations from one chunk via LLM.

        Args:
            chunk: chunk 参数。
            domain_id: domain 标识。
        """
        # P2-3：提示词经 prompt_loader 解析（模板治理），域类清单注入
        class_types = self._effective_class_types(domain_id)
        class_list = ", ".join(sorted(class_types))
        prompt = self._build_prompt(chunk["text"], class_list)

        try:
            # Use the system LLM call
            result_text = await self._call_llm(prompt)
            parsed = self._parse_response(
                result_text,
                chunk["doc_name"],
                chunk["offset"],
                allowed_class_types=class_types,
            )
            # 域类清单校验：非法类型 remap，不静默丢实体（否则 UI 显示 0 实体）
            entities = parsed.get("entities") or []
            if entities:
                kept = []
                for e in entities:
                    ct = getattr(e, "class_type", None)
                    if ct is None and isinstance(e, dict):
                        ct = e.get("class_type")
                    if ct and ct not in class_types:
                        fallback = "概念" if "概念" in class_types else next(iter(class_types), ct)
                        if hasattr(e, "class_type"):
                            e.class_type = fallback
                        elif isinstance(e, dict):
                            e["class_type"] = fallback
                    kept.append(e)
                parsed["entities"] = kept
            return parsed
        except Exception as e:
            logger.warning("Extraction failed for chunk at offset %d: %s", chunk.get("offset", 0), e, exc_info=True)
            return {"entities": [], "relations": [], "overall_confidence": 0.0}

    @staticmethod
    def _build_prompt(chunk_text: str, class_list: str) -> str:
        """构建抽取提示词：优先 prompt_loader 注册模板，回退模块级 EXTRACTION_PROMPT。"""
        try:
            from core.harness.utils.prompt_loader import _sync_resolve
            return _sync_resolve(
                "knowledge-extraction",
                chunk_text=chunk_text,
                class_list=class_list,
            )
        except Exception:  # noqa: BLE001
            return EXTRACTION_PROMPT.format(chunk_text=chunk_text, class_list=class_list)

    async def _call_llm(self, prompt: str) -> str:
        """Call LLM for extraction via purpose-routed generate_with_fallback.

        Historical bug: called ``sys_llm_generate(messages, purpose=...)`` which
        is not the syscall signature (needs adapter first). That raised TypeError,
        swallowed as empty string → UI showed 「0 实体」with no pending rows.
        """
        messages = [
            {
                "role": "system",
                "content": (
                    "你是企业知识抽取器。只输出合法 JSON 对象，"
                    "不要输出思考过程、标题或 markdown。"
                    "顶层必须含 entities、relations、overall_confidence。"
                ),
            },
            {"role": "user", "content": prompt},
        ]
        try:
            from core.harness.utils.model_injection import generate_with_fallback
            resp, model = await generate_with_fallback("doc_llm", messages, timeout=90)
            content = getattr(resp, "content", None)
            if content is None and isinstance(resp, dict):
                content = resp.get("content")
            text = (content if content is not None else str(resp or "")).strip()
            if text:
                return text
            logger.warning("doc_llm returned empty content (model=%s)", model)
        except Exception:
            logger.warning("generate_with_fallback(doc_llm) failed", exc_info=True)

        try:
            from core.harness.utils.model_injection import (
                best_model_for_purpose,
                create_selected_adapter,
            )
            from core.harness.syscalls.llm import sys_llm_generate
            model_name = best_model_for_purpose("doc_llm")
            adapter = create_selected_adapter(model_name=model_name)
            # 为什么：抽取只需结构化 JSON，跳过 Assembler/ContextBus（minimal-ok: extraction）
            result = await sys_llm_generate(
                adapter,
                messages,
                model_name=model_name,
                gate_mode="minimal",
                purpose="doc_llm",
            )
            if isinstance(result, dict):
                return (result.get("content") or "").strip()
            return (getattr(result, "content", None) or str(result or "")).strip()
        except Exception:
            logger.warning("LLM adapter fallback also unavailable", exc_info=True)
            return ""

    def _parse_response(
        self,
        result_text: str,
        doc_name: str,
        offset: int,
        allowed_class_types: set | None = None,
    ) -> Dict[str, Any]:
        """Parse LLM JSON response, handle noise / chain-of-thought wrappers."""
        allowed = allowed_class_types or self.VALID_CLASS_TYPES
        # Strip markdown code fences
        cleaned = re.sub(r'```(?:json)?\s*', '', result_text or '')
        cleaned = cleaned.replace('```', '').strip()

        data = None
        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError:
            # Prefer the last JSON object — models often put reasoning first.
            candidates = list(re.finditer(r'\{[\s\S]*\}', cleaned))
            for match in reversed(candidates):
                snippet = match.group(0)
                try:
                    data = json.loads(snippet)
                    break
                except json.JSONDecodeError:
                    idx = snippet.rfind('{"entities"')
                    if idx < 0:
                        idx = snippet.rfind('"entities"')
                        if idx > 0:
                            brace = snippet.rfind('{', 0, idx)
                            if brace >= 0:
                                idx = brace
                    if idx >= 0:
                        try:
                            data = json.loads(snippet[idx:])
                            break
                        except json.JSONDecodeError:  # noqa: cleanup-best-effort
                            pass
            if data is None:
                logger.warning(
                    "Could not parse extraction JSON (doc=%s offset=%d, head=%s)",
                    doc_name, offset, (cleaned or "")[:180],
                )
                return {"entities": [], "relations": [], "overall_confidence": 0.0}

        if not isinstance(data, dict):
            return {"entities": [], "relations": [], "overall_confidence": 0.0}

        default_type = "概念" if "概念" in allowed else next(iter(allowed), "概念")
        entities = []
        for e in data.get("entities", []):
            class_type = e.get("class_type", default_type)
            if class_type not in allowed:
                class_type = default_type
            entities.append(ExtractedEntity(
                entity_id=str(uuid.uuid4())[:12],
                name=e.get("name", "unknown"),
                class_type=class_type,
                attributes=e.get("attributes", {}),
                confidence=data.get("overall_confidence", 0.5),
                evidence=e.get("evidence", ""),
                source_doc=doc_name,
                source_offset=offset,
            ))

        relations = []
        for r in data.get("relations", []):
            rel_type = r.get("type", "属于")
            if rel_type not in self.VALID_RELATION_TYPES:
                rel_type = "属于"
            relations.append(ExtractedRelation(
                source_entity=r.get("source", ""),
                relation_type=rel_type,
                target_entity=r.get("target", ""),
                confidence=data.get("overall_confidence", 0.5),
                evidence=r.get("evidence", ""),
                source_doc=doc_name,
            ))

        return {
            "entities": entities,
            "relations": relations,
            "overall_confidence": data.get("overall_confidence", 0.5),
        }


# ═══════════════════════════════════════════════════════════
# Step 3: Draft YAML Writer
# ═══════════════════════════════════════════════════════════

class DraftYamlWriter:
    """Write extracted entities/relations as draft YAML for expert review."""

    def __init__(self, draft_dir: Optional[str] = None):
        """初始化。

        Args:
            draft_dir: draft_dir 参数。
        """
        from core.utils.paths import get_ontologies_dir

        self.DRAFT_DIR = draft_dir or os.path.join(get_ontologies_dir(), "drafts")
        os.makedirs(self.DRAFT_DIR, exist_ok=True)

    def write(self, result: ExtractionResult) -> str:
        """Write the extraction result to a draft YAML file. Returns file path.

        Args:
            result: result 参数。
        """
        import yaml

        safe_name = re.sub(r'[^\w\-]', '_', result.source_doc)[:40]
        path = os.path.join(self.DRAFT_DIR, f"{safe_name}_{result.extraction_id}.yaml")

        classes = {}
        relations = []
        for e in result.entities:
            cls_key = f"extracted_{e.class_type}"
            if cls_key not in classes:
                classes[cls_key] = {
                    "label": e.class_type,
                    "description": f"从文档自动抽取的{e.class_type}",
                    "required_fields": ["name"],
                    "extracted_from": result.source_doc,
                }
            # Track entities as YAML instances
            entities_list = classes[cls_key].setdefault("_entities", [])
            entities_list.append({
                "name": e.name,
                "confidence": e.confidence,
                "evidence": e.evidence[:200],
            })

        for r in result.relations:
            relations.append({
                "source": r.source_entity,
                "type": r.relation_type,
                "target": r.target_entity,
                "confidence": r.confidence,
                "evidence": r.evidence[:200],
            })

        draft_data = {
            "draft": True,
            "extraction_id": result.extraction_id,
            "domain_id": result.domain_id,
            "source_doc": result.source_doc,
            "overall_confidence": result.overall_confidence,
            "created_at": result.created_at,
            "classes": classes,
            "extracted_relations": relations,
        }

        with open(path, "w", encoding="utf-8") as f:
            yaml.dump(draft_data, f, allow_unicode=True, sort_keys=False, default_flow_style=False)

        logger.info("Draft YAML written: %s (%d entities, %d relations)", path,
                     len(result.entities), len(result.relations))
        return path


# ═══════════════════════════════════════════════════════════
# Pipeline orchestrator
# ═══════════════════════════════════════════════════════════

class ExtractionPipeline:
    """Full pipeline: ingest → extract → route → write."""

    def __init__(self):
        """初始化。
        """
        self.ingestor = DocumentIngestor()
        self.extractor = EntityExtractor()
        self.writer = DraftYamlWriter()

    async def run(self, text: str, doc_name: str = "uploaded_doc",
                  domain_id: str = DomainRouter.PLATFORM_DEFAULT_GRAPH_DOMAIN) -> List[ExtractionResult]:
        """Run full extraction pipeline on a document. Returns results by confidence tier.

        Args:
            text: text 参数。
            doc_name: doc_name 参数。
            domain_id: domain 标识。
        """
        max_chunks = _extract_max_chunks()
        chunks = self.ingestor.ingest(text, doc_name, max_chunks=max_chunks)
        truncated_chunks = len(text) > max_chunks * self.ingestor.MAX_CHUNK_SIZE
        logger.info(
            "Document '%s' split into %d chunks (max=%d truncated=%s)",
            doc_name, len(chunks), max_chunks, truncated_chunks,
        )

        all_entities: List[ExtractedEntity] = []
        all_relations: List[ExtractedRelation] = []
        total_confidence = 0.0
        chunk_count = 0

        for chunk in chunks:
            parsed = await self.extractor.extract(chunk, domain_id)
            entities = parsed.get("entities", [])
            relations = parsed.get("relations", [])
            conf = parsed.get("overall_confidence", 0.0)

            all_entities.extend(entities)
            all_relations.extend(relations)
            total_confidence += conf
            chunk_count += 1

        avg_conf = total_confidence / max(chunk_count, 1)
        extraction_id = str(uuid.uuid4())[:12]
        # 工厂页要求「待确认列表逐条确认」：高置信度也进 pending，不静默 auto_accept
        status = self._route_status(avg_conf, entity_count=len(all_entities))

        result = ExtractionResult(
            extraction_id=extraction_id,
            domain_id=domain_id,
            source_doc=doc_name,
            entities=all_entities,
            relations=all_relations,
            overall_confidence=round(avg_conf, 3),
            status=status,
            created_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        )
        # stash truncate flag for API warning (non-persisted attr)
        result._truncated_chunks = truncated_chunks  # type: ignore[attr-defined]
        result._chunk_count = len(chunks)  # type: ignore[attr-defined]

        if result.status in ("auto_accepted", "pending"):
            path = self.writer.write(result)
            result.draft_yaml_path = path
            logger.info("Extraction %s → %s (confidence=%.2f, %d entities, %d relations)",
                        extraction_id, result.status, avg_conf, len(all_entities), len(all_relations))

        # ── P0-3 接线：抽取结果 → kb_graph（文档三元组）+ kb_embeddings（向量库）──
        # Best-effort: 无 LLM/embedding 模型时静默跳过，不阻断抽取主流程。
        # Only wire the (already capped) chunks used for LLM — never the full dump.
        try:
            await self._wire_kb(all_relations, chunks, doc_name, tenant_id=DomainRouter.default_tenant())
        except Exception:
            logger.debug("kb wiring (graph/vector) failed", exc_info=True)
        return [result]

    async def _wire_kb(self, relations, chunks, doc_name, tenant_id) -> None:
        """P0-3: persist extraction output into kb_graph + kb_embeddings.

        - kb_graph: extracted relations as doc-level triples, consumed by
          graph_enhance_query (doc expansion in syscall retrieval).
        - kb_embeddings: chunk embeddings via embed_texts_semantic; skipped
          per-chunk when no embedding is produced (no model / hash backend).
        """
        import uuid as _uuid
        # 1. kb_graph: doc-level triples from extracted relations
        triples = [
            {"source_entity": r.source_entity, "relation": r.relation_type,
             "target_entity": r.target_entity}
            for r in relations
        ]
        if triples:
            from core.harness.knowledge.graph import _store_triples
            _store_triples(tenant_id, doc_name, triples)
            logger.info("kb_graph: %d triples stored for '%s' (tenant=%s)",
                        len(triples), doc_name, tenant_id)
        # 2. kb_embeddings: chunk-level vector entries
        if chunks:
            from core.harness.knowledge.embedder import embed_texts_semantic
            from core.harness.knowledge.sqlite_retriever import SqliteEmbeddingRetriever
            from core.harness.knowledge.types import (
                KnowledgeEntry, KnowledgeMetadata, KnowledgeSource, KnowledgeType)
            embeds = embed_texts_semantic([c["text"] for c in chunks])
            entries = []
            for i, chunk in enumerate(chunks):
                embedding = (embeds[i] if embeds and i < len(embeds) and embeds[i] else None)
                entries.append(KnowledgeEntry(
                    id=str(_uuid.uuid4()), type=KnowledgeType.DOCUMENT,
                    content=chunk["text"], title=doc_name, embedding=embedding,
                    metadata=KnowledgeMetadata(source=KnowledgeSource.SYSTEM,
                                               tags=[tenant_id])))
            retriever = SqliteEmbeddingRetriever(tenant_id=tenant_id)
            await retriever.add_batch(entries)
            with_emb = sum(1 for e in entries if e.embedding)
            logger.info("kb_embeddings: %d/%d chunks stored (tenant=%s)",
                        with_emb, len(entries), tenant_id)

    def _route_status(self, confidence: float, entity_count: int = 0) -> str:
        """Route by confidence. Factory UX always needs human confirm → pending."""
        if entity_count <= 0:
            return "rejected"
        if confidence >= 0.60:
            return "pending"
        return "rejected"


# ═══════════════════════════════════════════════════════════
# Path B helpers — confirm → GraphIndex (ABox receipt)
# ═══════════════════════════════════════════════════════════

def _entity_to_dict(ent: Any) -> Dict[str, Any]:
    if isinstance(ent, dict):
        return ent
    if isinstance(ent, ExtractedEntity):
        return {
            "name": ent.name,
            "class_type": ent.class_type,
            "attributes": ent.attributes or {},
            "confidence": ent.confidence,
            "evidence": ent.evidence,
            "source_doc": ent.source_doc,
            "entity_id": ent.entity_id,
        }
    return {"name": str(ent), "class_type": "概念"}


def _relation_to_dict(rel: Any) -> Dict[str, Any]:
    if isinstance(rel, dict):
        return rel
    if isinstance(rel, ExtractedRelation):
        return {
            "source": rel.source_entity,
            "source_entity": rel.source_entity,
            "type": rel.relation_type,
            "relation_type": rel.relation_type,
            "target": rel.target_entity,
            "target_entity": rel.target_entity,
            "confidence": rel.confidence,
            "evidence": rel.evidence,
        }
    return {}


def _slug_entity_id(name: str, fallback: str = "ENT") -> str:
    raw = (name or "").strip() or fallback
    safe = "".join(ch if (ch.isalnum() or ch in "-_") else "_" for ch in raw)[:80]
    return safe or fallback


def write_extraction_to_graph_index(
    domain_id: str,
    entities: List[Any],
    relations: List[Any],
    *,
    source_doc_id: str = "extract-confirm",
    tenant_id: str = "",
) -> Dict[str, Any]:
    """Path B (doc confirm): write extracted entities/relations into GraphIndex.

    Args:
        domain_id: domain 标识。
        entities: entities 参数。
        relations: relations 参数。
        source_doc_id: source_doc 标识。
        tenant_id: 租户（必填）；写入对应租户 GraphIndex，禁止静默落到 default。
    """
    from core.harness.ontology_engine.graph_index import GraphIndex

    tid = (tenant_id or "").strip()
    # 为什么：N09 K6 — 图写入必须显式租户，避免 ABox 落到 default 库造成跨租户污染
    if not tid:
        return {
            "ok": False,
            "error": "tenant_id_required",
            "domain_id": domain_id,
            "created_entities": [],
            "relations": [],
            "skipped": [{"id": "?", "reason": "tenant_id_required"}],
            "primary_entity_id": "",
            "source_doc_id": source_doc_id,
            "tenant_id": "",
        }

    GraphIndex._loaded_instances.clear()
    did = (domain_id or "").strip() or DomainRouter.default_graph_domain()
    g = GraphIndex.load(did, tenant_id=tid)

    created: List[str] = []
    skipped: List[Dict[str, str]] = []
    relations_ok: List[str] = []
    name_to_id: Dict[str, str] = {}

    for raw in entities or []:
        ent = _entity_to_dict(raw)
        name = str(ent.get("name") or "").strip()
        cls = str(
            ent.get("class_type") or ent.get("type") or ent.get("class") or "概念"
        ).strip() or "概念"
        eid = str(ent.get("entity_id") or "").strip() or _slug_entity_id(name)
        if not name:
            skipped.append({"id": eid or "?", "reason": "missing_name"})
            continue
        if eid not in g._nodes:
            g.add_entity(eid, name, cls, source_doc_id=source_doc_id)
            created.append(eid)
        else:
            created.append(eid)
        name_to_id[name] = eid
        name_to_id[eid] = eid
        attrs = ent.get("attributes") if isinstance(ent.get("attributes"), dict) else {}
        for pk, pv in attrs.items():
            g.add_entity_property(eid, str(pk), str(pv))
        if ent.get("evidence"):
            g.add_entity_property(eid, "evidence", str(ent.get("evidence"))[:500])
        g.add_entity_property(eid, "source", "extract-confirm")

    for raw in relations or []:
        rel = _relation_to_dict(raw)
        src_name = str(rel.get("source_entity") or rel.get("source") or "").strip()
        dst_name = str(rel.get("target_entity") or rel.get("target") or "").strip()
        rtype = str(rel.get("relation_type") or rel.get("type") or rel.get("rel") or "").strip()
        if not src_name or not dst_name or not rtype:
            skipped.append({"id": f"{src_name}->{dst_name}", "reason": "incomplete_relation"})
            continue
        src = name_to_id.get(src_name) or _slug_entity_id(src_name)
        dst = name_to_id.get(dst_name) or _slug_entity_id(dst_name)
        if src not in g._nodes or dst not in g._nodes:
            skipped.append({"id": f"{src}->{dst}", "reason": "endpoint_missing"})
            continue
        # GraphIndex relations prefer English keys when present; Chinese labels OK as rel name
        g.add_relation(src, dst, rtype, relation_label=rtype)
        relations_ok.append(f"{src}-{rtype}->{dst}")

    g.save()
    GraphIndex._loaded_instances.clear()
    primary = created[0] if created else ""
    return {
        "ok": True,
        "domain_id": did,
        "tenant_id": tid,
        "created_entities": sorted(set(created)),
        "relations": relations_ok,
        "skipped": skipped,
        "primary_entity_id": primary,
        "source_doc_id": source_doc_id,
    }


# ═══════════════════════════════════════════════════════════
# Pending extractions store (SQLite, same as execution_store)
# ═══════════════════════════════════════════════════════════

class PendingExtractionStore:
    """Persist pending extractions for FDE workbench review."""

    def __init__(self, db_path: Optional[str] = None):
        # Same resolution as ActionStore — never hardcode cwd ./data under pytest.
        """初始化。

        Args:
            db_path: db_path 参数。
        """
        if db_path is None:
            from core.harness.infrastructure.action_store import default_action_db_path

            db_path = default_action_db_path()
        self.db_path = db_path

    async def initialize(self) -> None:
        """initialize。
        """
        import aiosqlite
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS pending_extractions (
                    extraction_id TEXT PRIMARY KEY,
                    domain_id TEXT,
                    source_doc TEXT,
                    overall_confidence REAL,
                    entity_count INTEGER,
                    relation_count INTEGER,
                    status TEXT DEFAULT 'pending',
                    draft_yaml_path TEXT,
                    entities_json TEXT DEFAULT '[]',
                    relations_json TEXT DEFAULT '[]',
                    created_at TEXT DEFAULT (datetime('now'))
                )
            """)
            # Migration for existing DBs
            for col_sql in (
                "ALTER TABLE pending_extractions ADD COLUMN entities_json TEXT DEFAULT '[]'",
                "ALTER TABLE pending_extractions ADD COLUMN relations_json TEXT DEFAULT '[]'",
            ):
                try:
                    await db.execute(col_sql)
                except Exception as e:  # noqa: BLE001 — column may already exist
                    logger.debug("pending_extractions migration skipped: %s", e)
            await db.commit()

    async def save(self, result: ExtractionResult) -> None:
        """save。

        Args:
            result: result 参数。
        """
        import aiosqlite
        import json as _json
        ents = [_entity_to_dict(e) for e in (result.entities or [])]
        rels = [_relation_to_dict(r) for r in (result.relations or [])]
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT OR REPLACE INTO pending_extractions
                (extraction_id, domain_id, source_doc, overall_confidence,
                 entity_count, relation_count, status, draft_yaml_path,
                 entities_json, relations_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                result.extraction_id,
                result.domain_id,
                result.source_doc,
                result.overall_confidence,
                len(ents),
                len(rels),
                result.status,
                result.draft_yaml_path,
                _json.dumps(ents, ensure_ascii=False),
                _json.dumps(rels, ensure_ascii=False),
            ))
            await db.commit()

    async def get_row(self, extraction_id: str) -> Optional[Dict[str, Any]]:
        """获取 row。

        Args:
            extraction_id: extraction 标识。
        """
        import aiosqlite

        eid = (extraction_id or "").strip()
        if not eid:
            return None
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM pending_extractions WHERE extraction_id=?",
                (eid,),
            ) as cur:
                row = await cur.fetchone()
        return dict(row) if row else None

    async def list_pending(self, domain_id: str = "") -> List[Dict[str, Any]]:
        """列出 pending。

        Args:
            domain_id: domain 标识。
        """
        import aiosqlite
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            if domain_id:
                async with db.execute(
                    "SELECT * FROM pending_extractions WHERE domain_id=? AND status='pending' ORDER BY created_at DESC",
                    (domain_id,),
                ) as cur:
                    return [dict(r) for r in await cur.fetchall()]
            else:
                async with db.execute(
                    "SELECT * FROM pending_extractions WHERE status='pending' ORDER BY created_at DESC"
                ) as cur:
                    return [dict(r) for r in await cur.fetchall()]

    async def confirm(
        self,
        extraction_id: str,
        *,
        enqueue_proposal: bool = True,
        write_graph: bool = True,
    ) -> Dict[str, Any]:
        """Confirm extraction: optional GraphIndex ABox write + ontology proposal enqueue.

        Args:
            extraction_id: extraction 标识。
            enqueue_proposal: enqueue_proposal 参数。
            write_graph: write_graph 参数。
        """
        import aiosqlite
        import json as _json

        row = None
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM pending_extractions WHERE extraction_id=?",
                (extraction_id,),
            ) as cur:
                row = await cur.fetchone()
            if not row:
                return {"ok": False, "extraction_id": extraction_id, "reason": "not_found"}
            cur = await db.execute(
                "UPDATE pending_extractions SET status='confirmed' WHERE extraction_id=?",
                (extraction_id,),
            )
            await db.commit()
            if cur.rowcount <= 0:
                return {"ok": False, "extraction_id": extraction_id, "reason": "update_failed"}

        row_d = dict(row)
        domain_id = str(row_d.get("domain_id") or DomainRouter.default_graph_domain())
        source_doc = str(row_d.get("source_doc") or "extract-confirm")

        def _parse_json_list(raw: Any) -> List[Any]:
            if isinstance(raw, list):
                return raw
            if isinstance(raw, str) and raw.strip():
                try:
                    val = _json.loads(raw)
                    return val if isinstance(val, list) else []
                except Exception:
                    return []
            return []

        entities = _parse_json_list(row_d.get("entities_json"))
        relations = _parse_json_list(row_d.get("relations_json"))

        receipt: Dict[str, Any] = {
            "ok": True,
            "extraction_id": extraction_id,
            "domain_id": domain_id,
            "source_doc": source_doc,
            "proposal_id": None,
            "graph_write": None,
        }

        if write_graph and entities:
            try:
                # 为什么：pending 行可能无 tenant 列；缺省 default 仍显式传入，禁止省略
                write_tenant = str(row_d.get("tenant_id") or DomainRouter.default_tenant()).strip() or DomainRouter.default_tenant()
                receipt["graph_write"] = write_extraction_to_graph_index(
                    domain_id,
                    entities,
                    relations,
                    source_doc_id=f"extract:{extraction_id}",
                    tenant_id=write_tenant,
                )
            except Exception:
                logger.warning(
                    "confirm: GraphIndex write failed for %s",
                    extraction_id,
                    exc_info=True,
                )
                receipt["graph_write"] = {"error": "graph_write_failed", "created_entities": []}

        if enqueue_proposal:
            try:
                receipt["proposal_id"] = await self._enqueue_ontology_proposal(row_d)
            except Exception:
                logger.warning(
                    "confirm: ontology proposal enqueue failed for %s",
                    extraction_id,
                    exc_info=True,
                )
        return receipt

    async def _enqueue_ontology_proposal(self, row: Dict[str, Any]) -> str:
        """Create a draft VersionedOntologyStore proposal from confirmed extraction entities."""
        domain_id = str(row.get("domain_id") or DomainRouter.default_graph_domain())
        entities_raw = row.get("entities_json") or row.get("entities") or "[]"
        if isinstance(entities_raw, str):
            import json as _json
            try:
                entities = _json.loads(entities_raw)
            except Exception:
                entities = []
        else:
            entities = entities_raw
        if not isinstance(entities, list) or not entities:
            # Fallback stub so confirm still creates a reviewable proposal
            entities = [{"name": str(row.get("source_doc") or "ExtractedEntity"), "type": "ExtractedEntity"}]

        # Propose unique class_types from extraction as edge-tier stubs
        class_types: list[str] = []
        labels: dict[str, str] = {}
        for item in entities:
            ent = item if isinstance(item, dict) else {"name": str(item)}
            ct = str(
                ent.get("class_type") or ent.get("type") or ent.get("class") or ""
            ).strip()
            if not ct:
                continue
            if ct not in class_types:
                class_types.append(ct)
                labels[ct] = str(ent.get("name") or ct)
        if not class_types:
            class_types = ["ExtractedEntity"]
            labels["ExtractedEntity"] = str(
                (entities[0].get("name") if isinstance(entities[0], dict) else entities[0])
                if entities else "ExtractedEntity"
            )

        from core.harness.knowledge.versioned_ontology_store import VersionedOntologyStore

        store = VersionedOntologyStore(domain_id)
        # One proposal with first new-looking type (reviewable in ③)
        class_name = class_types[0]
        safe_name = "".join(ch if ch.isalnum() or ch == "_" else "_" for ch in class_name)[:64] or "ExtractedEntity"
        label = labels.get(class_name, class_name)
        proposal_id = await store.create_proposal(
            {
                "add": {
                    "class": {
                        "name": safe_name,
                        "label": label,
                        "tier": "edge",
                        "required_fields": ["name"],
                        "description": (
                            f"Auto-proposed from extraction {row.get('extraction_id')}; "
                            f"types={','.join(class_types[:8])}"
                        ),
                    }
                }
            },
            author=f"extract:{row.get('extraction_id')}",
        )
        logger.info(
            "confirm: enqueued ontology proposal %s for domain %s",
            proposal_id,
            domain_id,
        )
        return proposal_id

    async def reject(self, extraction_id: str) -> bool:
        """reject。

        Args:
            extraction_id: extraction 标识。
        """
        import aiosqlite
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                "UPDATE pending_extractions SET status='rejected' WHERE extraction_id=?",
                (extraction_id,),
            )
            await db.commit()
            return cur.rowcount > 0
