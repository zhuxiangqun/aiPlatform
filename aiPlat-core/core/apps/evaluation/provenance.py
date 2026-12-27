"""
Canonical: ``core.apps.evaluation.provenance`` （F2-169；harness shim 已退役）。
Provenance Engine — 声明级溯源 + 自动过期扫描

功能:
  1. Claim-Level Citation: 答案中每句话绑定来源 (Wiki offset / KB chunk)
  2. ProvenanceScanner: 源文档更新 → 自动标记已生成的答案过期
"""

from __future__ import annotations

import re, time, hashlib
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


from core.harness.knowledge.domain_router import DomainRouter
@dataclass
class Citation:
    """Citation。"""
    claim: str
    source_type: str = "wiki"
    source_page: str = ""
    source_section: str = ""
    source_offset: int = 0
    source_text: str = ""
    source_version: str = ""
    confidence: float = 0.0
    status: str = "current"


@dataclass
# disposition: internal data type — used within provenance module
class AnswerProvenance:
    """AnswerProvenance。"""
    run_id: str
    answer: str
    citations: List[Citation] = field(default_factory=list)
    dataset_version: str = ""
    generated_at: str = ""
    stale_count: int = 0


class ProvenanceTracker:

    """ProvenanceTracker。"""
    def __init__(self):
        """初始化。
        """
        self._store: Dict[str, AnswerProvenance] = {}
        self._stale_source_ids: set[str] = set()

    def extract_citations(self, answer: str, retrieved_context: List[Dict[str, Any]], *, domain_id: str = DomainRouter.PLATFORM_DEFAULT_GRAPH_DOMAIN) -> List[Citation]:
        """extract_citations。

        Args:
            answer: answer 参数。
            retrieved_context: retrieved_context 参数。
            domain_id: domain 标识。
        """
        citations = []
        sentences = re.split(r'(?<=[。！？\n])\s*', answer)
        for sentence in sentences:
            if len(sentence) < 10:
                continue
            best, best_score = None, 0.0
            for ctx in retrieved_context:
                score = self._similarity(sentence, ctx.get("text", ""))
                if score > best_score and score > 0.3:
                    best_score, best = score, ctx
            if best:
                citations.append(Citation(
                    claim=sentence[:200], source_type=best.get("type", "wiki"),
                    source_page=best.get("page", ""), source_section=best.get("section", ""),
                    source_offset=best.get("offset", 0), source_text=best.get("text", "")[:300],
                    source_version=best.get("version", ""), confidence=round(best_score, 2)))
        return citations

    def link_answer_to_sources(self, run_id: str, answer: str, citations: List[Citation], *, dataset_version: str = ""):
        """link_answer_to_sources。

        Args:
            run_id: 运行 ID。
            answer: answer 参数。
            citations: citations 参数。
            dataset_version: dataset_version 参数。
        """
        self._store[run_id] = AnswerProvenance(
            run_id=run_id, answer=answer, citations=citations,
            dataset_version=dataset_version,
            generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))

    def get_provenance(self, run_id: str) -> Optional[AnswerProvenance]:
        """获取 provenance。

        Args:
            run_id: 运行 ID。
        """
        return self._store.get(run_id)

    def get_stale_answers(self) -> List[AnswerProvenance]:
        """获取 stale_answers。
        """
        return [p for p in self._store.values() if p.stale_count > 0]

    def get_stale_source_ids(self) -> set[str]:
        """Return the set of source page IDs known to have newer versions."""
        return self._stale_source_ids

    def is_source_stale(self, source_page_id: str) -> bool:
        """Check if a given source page/document ID is known stale.

        Args:
            source_page_id: source_page 标识。
        """
        return source_page_id in self._stale_source_ids

    def _similarity(self, a: str, b: str) -> float:
        ta = set(re.findall(r'[\u4e00-\u9fff]+|[a-zA-Z]+', a.lower()))
        tb = set(re.findall(r'[\u4e00-\u9fff]+|[a-zA-Z]+', b.lower()))
        if not ta or not tb: return 0.0
        return len(ta & tb) / max(len(ta | tb), 1)


class ProvenanceScanner:

    """ProvenanceScanner。"""
    def __init__(self, tracker: Optional[ProvenanceTracker] = None):
        """初始化。

        Args:
            tracker: tracker 参数。
        """
        self._tracker = tracker or ProvenanceTracker()

    async def on_source_updated(self, page_id: str, new_version: str):
        """on_source_updated。

        Args:
            page_id: page 标识。
            new_version: new_version 参数。
        """
        self._tracker._stale_source_ids.add(page_id)
        count = 0
        for run_id, prov in list(self._tracker._store.items()):
            for c in prov.citations:
                if c.source_page == page_id and c.source_version != new_version:
                    c.status = "stale"
                    prov.stale_count = sum(1 for x in prov.citations if x.status == "stale")
                    count += 1
                    break
        if count:
            import logging
            logging.getLogger("aiplat.provenance").info(f"Source '{page_id}' updated: {count} answers stale")

    async def scan_stale_answers(self) -> List[Dict[str, Any]]:
        """scan_stale_answers。
        """
        return [{"run_id": p.run_id, "generated_at": p.generated_at, "stale_count": p.stale_count,
                 "total_citations": len(p.citations)} for p in self._tracker.get_stale_answers()[:50]]

    def get_frontend_badge(self, run_id: str) -> Dict[str, Any]:
        """获取 frontend_badge。

        Args:
            run_id: 运行 ID。
        """
        prov = self._tracker.get_provenance(run_id)
        if not prov: return {"status": "unknown"}
        if prov.stale_count == 0: badge = "current ✅"
        elif prov.stale_count < len(prov.citations) * 0.3: badge = "partial ⚠️"
        else: badge = "stale 🔄"
        return {"badge": badge, "citations": len(prov.citations), "stale": prov.stale_count,
                "dataset_version": prov.dataset_version, "generated_at": prov.generated_at}


# ── Global ──────────────────────────────────────────────────────────────────

_provenance_tracker: Optional[ProvenanceTracker] = None

def get_provenance_tracker() -> ProvenanceTracker:
    """获取 provenance_tracker。
    """
    global _provenance_tracker
    if _provenance_tracker is None: _provenance_tracker = ProvenanceTracker()
    return _provenance_tracker
