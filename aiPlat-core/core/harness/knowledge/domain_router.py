"""
DomainRouter — 3-tier config-driven domain classifier.

Hot-loadable: write YAML + registry.json = new domain auto-recognized.
Zero hardcoded keywords. All routing info from ontology YAMLs.

Tier 1 (<1ms):  label match — invert class.labels + categories + synonyms
Tier 2 (~50ms): embedding cosine similarity — weighted domain vectors
Tier 3 (~300ms): generative LLM domain-id choice — **last resort only**

Choice principle (2026-11-27): prefer rule/embedding/typed-decision over
generative LLM for fixed-option routing. Do not expand T3; Ollaya shadow /
T3 replace need written sampling Go (harness typed-decision module, default off).

Callers:
  - core/apps/agents/materials_chat.py (primary — classify & config)
  - core/harness/syscalls/retrieval.py (collection_id ↔ domain_id resolution)
  - core/harness/knowledge/ontology_query_mapper.py (domain_id resolution)
"""

from __future__ import annotations
from core.utils.paths import get_aiplat_home, get_aiplat_data_dir
import logging

import json
import os
import threading
import time
from typing import Any, Dict, List, Optional

import numpy as np

# Process-wide route counters (Ollaya Phase 0). Instance-local stats were useless:
# callers do DomainRouter() repeatedly → every snapshot looked empty.
_ROUTE_STATS_LOCK = threading.Lock()
_ROUTE_STATS: Dict[str, int] = {
    "t1_hits": 0,
    "t2_hits": 0,
    "t3_hits": 0,
    "total": 0,
    # Side counters (not in total): for Ollaya Phase 0 conditional-Go evidence
    "t2_boundary_hits": 0,
    "t2_reject_hits": 0,
}
_T3_LATENCIES_MS: List[float] = []
_T3_LATENCY_CAP = 2000
_STATS_STARTED_AT = time.time()

_DEFAULT_ROUTER: Optional["DomainRouter"] = None


def get_domain_router() -> "DomainRouter":
    """Process-local DomainRouter singleton (ontology cache + shared route_stats)."""
    global _DEFAULT_ROUTER
    if _DEFAULT_ROUTER is None:
        _DEFAULT_ROUTER = DomainRouter()
    return _DEFAULT_ROUTER


def _reset_domain_router_for_tests() -> None:
    """Clear singleton + process route stats (unit tests only; not a product API)."""
    global _DEFAULT_ROUTER, _STATS_STARTED_AT
    with _ROUTE_STATS_LOCK:
        for k in _ROUTE_STATS:
            _ROUTE_STATS[k] = 0
        _T3_LATENCIES_MS.clear()
    _STATS_STARTED_AT = time.time()
    _DEFAULT_ROUTER = None


class DomainRouter:
    """3-tier config-driven domain classifier."""

    # D2: platform domain defaults（可用 AIPLAT_*_DOMAIN 覆盖；禁止 if domain_id == 行为分叉）
    PLATFORM_TRACKING_DOMAIN = "fde-delivery"
    PLATFORM_TERMS_DOMAIN = "enterprise-terms"
    PLATFORM_ATOM_DOMAIN = "knowledge-atom"
    PLATFORM_KB_DOMAIN = "ai-knowledge"
    PLATFORM_COMPETITION_DOMAIN = "bell-competition"
    PLATFORM_DEFAULT_GRAPH_DOMAIN = "default"
    PLATFORM_IT_OPS_DOMAIN = "it-ops"
    PLATFORM_DATA_GOV_DOMAIN = "data-gov"
    PLATFORM_SYSTEM_DOMAIN = "aiplat-system"
    # Tenant / collection / profile / session / view / workspace / module fallback SSOT (N09 K49–K68) — not ontology domain ids.
    PLATFORM_DEFAULT_TENANT = "default"
    PLATFORM_DEFAULT_COLLECTION = "default"
    PLATFORM_DEFAULT_PROFILE = "default"
    PLATFORM_DEFAULT_SESSION = "default"
    PLATFORM_DEFAULT_VIEW = "default"
    PLATFORM_DEFAULT_WORKSPACE = "default"
    PLATFORM_DEFAULT_MODULE = "default"
    PLATFORM_DEFAULT_LABEL = "default"

    @staticmethod
    def _home() -> str:
        """AIPLAT_HOME or ~/.aiplat — Phase 5: new customers register without harness edits."""
        return get_aiplat_home()

    @staticmethod
    def _registry_path() -> str:
        return os.path.join(DomainRouter._home(), "ontologies", "registry.json")

    @staticmethod
    def _ontology_yaml_path(domain_id: str) -> str:
        return os.path.join(DomainRouter._home(), "ontologies", f"{domain_id}.yaml")

    def __init__(self):
        """初始化。
        """
        self._label_index: Dict[str, str] = {}           # label_lower → domain_id
        self._domain_vectors: Dict[str, np.ndarray] = {}  # domain_id → embedding
        self._built = False
        self._registry_cache: Optional[dict] = None
        self._llm_model = os.environ.get("AIPLAT_DOMAIN_ROUTER_MODEL", "qwen2.5-coder:7b")
        # Kept for introspect/compat; increments go to process-wide _ROUTE_STATS.
        self._route_stats = _ROUTE_STATS

    # ═══════════════════════════════════════════════════════════════
    # Public API
    # ═══════════════════════════════════════════════════════════════

    # P2-4 闭环（2026-08-25）：T1/T2 匹配逻辑抽取为共享助手，消除 classify/suggest/per_domain_cost 三处重复
    def _t1_label_match(self, q: str, did: Optional[str] = None) -> Optional[str]:
        """Tier 1: label/category/synonym substring match。did=None → 任意域。"""
        for label, label_did in self._label_index.items():
            if len(label) >= 2 and label in q:
                if did is None or label_did == did:
                    return label_did
        return None

    def _t2_embed_score(self, query: str, did: str) -> Optional[float]:
        """Tier 2: 单域 embedding 余弦相似度。embed 不可用时返回 None。"""
        qvec = self._embed(query)
        if qvec is None or did not in self._domain_vectors:
            return None
        dvec = self._domain_vectors[did]
        import numpy as np
        norm = np.linalg.norm(qvec) * np.linalg.norm(dvec)
        return float(np.dot(qvec, dvec) / (norm + 1e-8))

    @staticmethod
    def _record_route_hit(tier: str, *, latency_ms: Optional[float] = None) -> None:
        key = {"t1": "t1_hits", "t2": "t2_hits", "t3": "t3_hits"}.get(tier)
        if not key:
            return
        with _ROUTE_STATS_LOCK:
            _ROUTE_STATS[key] += 1
            _ROUTE_STATS["total"] += 1
            if tier == "t3" and latency_ms is not None:
                _T3_LATENCIES_MS.append(float(latency_ms))
                overflow = len(_T3_LATENCIES_MS) - _T3_LATENCY_CAP
                if overflow > 0:
                    del _T3_LATENCIES_MS[:overflow]

    @staticmethod
    def _record_side_counter(name: str) -> None:
        """Increment a side counter that does not affect total/T1–T3 pct."""
        with _ROUTE_STATS_LOCK:
            if name in _ROUTE_STATS:
                _ROUTE_STATS[name] += 1

    @staticmethod
    def _percentile(sorted_vals: List[float], p: float) -> Optional[float]:
        if not sorted_vals:
            return None
        if len(sorted_vals) == 1:
            return round(sorted_vals[0], 3)
        rank = (len(sorted_vals) - 1) * (p / 100.0)
        lo = int(rank)
        hi = min(lo + 1, len(sorted_vals) - 1)
        frac = rank - lo
        return round(sorted_vals[lo] * (1 - frac) + sorted_vals[hi] * frac, 3)

    def classify(self, query: str) -> Optional[str]:
        """3-tier domain classification. Returns domain_id or None if no match.

        Args:
            query: 查询。
        """
        self._ensure_built()
        domains = self.list_domains()
        if len(domains) <= 1:
            return domains[0] if domains else None

        q = query.lower()

        # ── Tier 1: Label match (<1ms) ──
        hit = self._t1_label_match(q)
        if hit is not None:
            self._record_route_hit("t1")
            return hit

        # ── Tier 2: Embedding cosine similarity (~50ms) ──
        best_did, best_score, runner_up = None, 0.0, 0.0
        for did in domains:
            score = self._t2_embed_score(query, did)
            if score is not None and score > best_score:
                runner_up = best_score
                best_score = score
                best_did = did

        routing_cfg = self._load_registry().get("routing", {}).get("embedding", {})
        min_conf = float(routing_cfg.get("min_confidence", 0.4))
        min_margin = float(routing_cfg.get("min_margin", 0.08))
        score_slack = float(routing_cfg.get("boundary_score_slack", 0.05))
        margin_factor = float(routing_cfg.get("boundary_margin_factor", 2.0))
        margin = (best_score - runner_up) if best_did is not None else 0.0

        if best_did and best_score >= min_conf and margin >= min_margin:
            # Accepted T2 but near threshold → conditional-Go / future shadow band
            if (best_score < min_conf + score_slack) or (
                margin_factor > 0 and margin < min_margin * margin_factor
            ):
                self._record_side_counter("t2_boundary_hits")
            self._record_route_hit("t2")
            return best_did

        if best_did is not None:
            # Had embedding signal but failed gates → going to T3
            self._record_side_counter("t2_reject_hits")

        # ── Tier 3: generative LLM choice (rare last resort; ≠ Ollaya) ──
        # Prefer T1/T2; typed-decision shadow/replace needs sampling Go.
        t0 = time.perf_counter()
        did = self._llm_classify(query)
        self._record_route_hit(
            "t3", latency_ms=(time.perf_counter() - t0) * 1000.0
        )
        snap = self.route_stats()
        if snap["total"] % 10 == 0:  # Log every 10 classifications
            logging.warning(
                "route_stats: T1=%.0f%% T2=%.0f%% T3=%.0f%% (total=%d, LLM calls avoided=%d)",
                snap["t1_label_pct"],
                snap["t2_embedding_pct"],
                snap["t3_llm_pct"],
                snap["total"],
                snap["llm_calls_avoided"],
            )
        return did if did else None

    def suggest(self, query: str, top_k: int = 3) -> List[tuple[str, float]]:
        """返回 top-k 候选领域及相似度分数。即使未达路由阈值也返回，用于用户手动选择。

        Args:
            query: 查询。
            top_k: top_k 参数。
        """
        self._ensure_built()
        scores = []
        for did in self.list_domains():
            score = self._t2_embed_score(query, did)
            if score is not None:
                scores.append((did, score))
        scores.sort(key=lambda x: x[1], reverse=True)
        return scores[:top_k]

    def route_stats(self) -> Dict[str, Any]:
        """Process-wide routing tier hits + T3 latency (Ollaya Phase 0)."""
        with _ROUTE_STATS_LOCK:
            t1 = int(_ROUTE_STATS["t1_hits"])
            t2 = int(_ROUTE_STATS["t2_hits"])
            t3 = int(_ROUTE_STATS["t3_hits"])
            total = int(_ROUTE_STATS["total"])
            t2_boundary = int(_ROUTE_STATS["t2_boundary_hits"])
            t2_reject = int(_ROUTE_STATS["t2_reject_hits"])
            lat = list(_T3_LATENCIES_MS)
            started = float(_STATS_STARTED_AT)
        denom = total if total > 0 else 1
        llm_calls_avoided = t1 + t2
        lat_sorted = sorted(lat)
        return {
            "total": total,
            "t1_hits": t1,
            "t2_hits": t2,
            "t3_hits": t3,
            "t2_boundary_hits": t2_boundary,
            "t2_reject_hits": t2_reject,
            "t1_label_pct": round(100 * t1 / denom, 1) if total else 0.0,
            "t2_embedding_pct": round(100 * t2 / denom, 1) if total else 0.0,
            "t3_llm_pct": round(100 * t3 / denom, 1) if total else 0.0,
            "llm_calls_avoided": llm_calls_avoided,
            "estimated_token_saved": llm_calls_avoided * 100,
            "t3_latency_samples": len(lat_sorted),
            "t3_latency_ms_p50": self._percentile(lat_sorted, 50),
            "t3_latency_ms_p95": self._percentile(lat_sorted, 95),
            "stats_started_at": round(started, 3),
            "stats_uptime_s": round(max(0.0, time.time() - started), 1),
            "scope": "process",
            "honesty": (
                "in-process counters only; restart clears; "
                "t2_boundary/t2_reject are side counters (not in total); "
                "≠ Ollaya shadow latency; ≠ accuracy; ≠ Go Phase 1"
            ),
        }

    def per_domain_cost(self, query: str) -> Dict[str, Any]:
        """Estimate routing cost per domain for the given query.

        Args:
            query: 查询。
        """
        self._ensure_built()
        domains = self.list_domains()
        if len(domains) <= 1:
            return {"domains": 1, "tier": "n/a", "llm_call_needed": False}

        q = query.lower()
        breakdown = {}
        for did in domains:
            # T1 check（复用共享助手）
            if self._t1_label_match(q, did=did) is not None:
                breakdown[did] = {"tier": "T1_label", "tokens": 0}
            else:
                # T2 check（复用共享助手）
                score = self._t2_embed_score(query, did)
                if score is not None:
                    if score >= 0.4:
                        breakdown[did] = {"tier": "T2_embedding", "tokens": 0, "confidence": round(score, 3)}
                    else:
                        breakdown[did] = {"tier": "T3_llm", "tokens": 100, "confidence": round(score, 3)}
                else:
                    breakdown[did] = {"tier": "T3_llm", "tokens": 100, "reason": "no embedding available"}

        # Aggregate
        t3_count = sum(1 for v in breakdown.values() if v["tier"] == "T3_llm")
        llm_tokens_saved = (len(domains) - t3_count) * 100
        return {
            "domains": len(domains),
            "t3_calls_needed": t3_count,
            "estimated_llm_tokens_saved": llm_tokens_saved,
            "per_domain": breakdown,
        }

    def resolve(self, collection_id: str) -> str:
        """collection_id → domain_id via registry.json.

        Args:
            collection_id: collection 标识。
        """
        registry = self._load_registry()
        for did, cfg in registry.get("domains", {}).items():
            if cfg.get("collection_id") == collection_id:
                return did
        return collection_id

    def resolve_collection(self, domain_id: str) -> str:
        """domain_id → collection_id via registry.json.

        Args:
            domain_id: domain 标识。
        """
        return self.domain_config(domain_id).get("collection_id", domain_id)

    def domain_config(self, domain_id: str) -> dict:
        """Get full domain config from registry.

        Args:
            domain_id: domain 标识。
        """
        return self._load_registry().get("domains", {}).get(domain_id, {})

    def list_domains(self) -> List[str]:
        u"""All registered domain IDs."""
        return list(self._load_registry().get("domains", {}).keys())

    @staticmethod
    def _domain_env(env_key: str, default: str) -> str:
        """部署面 env 覆盖平台域默认值（非调用方 if domain_id == 分叉）。

        Args:
            env_key: 环境变量名（如 AIPLAT_TRACKING_DOMAIN）。
            default: 类常量回退值。
        """
        return (os.environ.get(env_key) or "").strip() or default

    def tracking_domain(self) -> str:
        """Return the sole platform tracking domain id.

        默认 ``PLATFORM_TRACKING_DOMAIN``；可用 ``AIPLAT_TRACKING_DOMAIN`` 覆盖
        （部署面配置，避免业务分叉写死在调用方）。

        Prefer this over hardcoding ``\"fde-delivery\"`` in callers.
        """
        return self._domain_env("AIPLAT_TRACKING_DOMAIN", self.PLATFORM_TRACKING_DOMAIN)

    def terms_domain(self) -> str:
        """Return platform enterprise-terms domain id (N09 K39).

        Prefer this over hardcoding the terms domain string in callers.
        可用 ``AIPLAT_TERMS_DOMAIN`` 覆盖。
        """
        return self._domain_env("AIPLAT_TERMS_DOMAIN", self.PLATFORM_TERMS_DOMAIN)

    def knowledge_atom_domain(self) -> str:
        """Return platform knowledge-atom domain id (N09 K39).

        Prefer this over hardcoding the atom domain string in callers.
        可用 ``AIPLAT_ATOM_DOMAIN`` 覆盖。
        """
        return self._domain_env("AIPLAT_ATOM_DOMAIN", self.PLATFORM_ATOM_DOMAIN)

    def default_kb_domain(self) -> str:
        """Return default KB / wiki graph domain id (N09 K39).

        Prefer this over hardcoding the KB domain string in callers.
        可用 ``AIPLAT_KB_DOMAIN`` 覆盖。
        """
        return self._domain_env("AIPLAT_KB_DOMAIN", self.PLATFORM_KB_DOMAIN)

    def competition_domain(self) -> str:
        """Return platform competition-landscape domain id (N09 K41).

        Prefer this over hardcoding the competition domain string in callers
        (e.g. rapid_insight GraphIndex loads).
        可用 ``AIPLAT_COMPETITION_DOMAIN`` 覆盖。
        """
        return self._domain_env("AIPLAT_COMPETITION_DOMAIN", self.PLATFORM_COMPETITION_DOMAIN)

    @classmethod
    def default_graph_domain(cls) -> str:
        """Return catch-all / default ontology graph domain id (N09 K42/K63).

        Distinct from ``default_kb_domain()`` (``ai-knowledge``). Prefer this
        over hardcoding ``\"default\"`` in GraphIndex constructors / runtime
        ``domain_id`` fallbacks (callable as ``DomainRouter.default_graph_domain()``).
        可用 ``AIPLAT_DEFAULT_GRAPH_DOMAIN`` 覆盖。
        """
        return cls._domain_env("AIPLAT_DEFAULT_GRAPH_DOMAIN", cls.PLATFORM_DEFAULT_GRAPH_DOMAIN)

    @classmethod
    def it_ops_domain(cls) -> str:
        """Return platform IT-ops / org pilot domain id (N09 K46).

        Prefer this over hardcoding ``\"it-ops\"`` in org/FDE signature defaults.
        可用 ``AIPLAT_IT_OPS_DOMAIN`` 覆盖。
        """
        return cls._domain_env("AIPLAT_IT_OPS_DOMAIN", cls.PLATFORM_IT_OPS_DOMAIN)

    @classmethod
    def data_gov_domain(cls) -> str:
        """Return platform data-governance domain id (N09 K46).

        Prefer this over hardcoding ``\"data-gov\"`` in governance signature defaults.
        可用 ``AIPLAT_DATA_GOV_DOMAIN`` 覆盖。
        """
        return cls._domain_env("AIPLAT_DATA_GOV_DOMAIN", cls.PLATFORM_DATA_GOV_DOMAIN)

    @classmethod
    def system_domain(cls) -> str:
        """Return platform system / meta ontology domain id (N09 K47).

        Prefer this over hardcoding ``\"aiplat-system\"`` in wiki generate-domain
        signature defaults.
        可用 ``AIPLAT_SYSTEM_DOMAIN`` 覆盖。
        """
        return cls._domain_env("AIPLAT_SYSTEM_DOMAIN", cls.PLATFORM_SYSTEM_DOMAIN)

    @classmethod
    def platform_placeholder_domains(cls) -> frozenset:
        """平台/系统占位域集合（规格选域默认排除）。

        由 DomainRouter 平台域 SSOT + 可选 ``AIPLAT_PLACEHOLDER_DOMAINS``
        （逗号分隔追加）组成，避免各 skill 再抄一份域名列表。
        """
        r = cls()
        base = {
            r.tracking_domain(),
            r.terms_domain(),
            r.knowledge_atom_domain(),
            r.default_kb_domain(),
            r.competition_domain(),
            cls.default_graph_domain(),
            cls.it_ops_domain(),
            cls.data_gov_domain(),
            cls.system_domain(),
            # 解决方案占位域：无独立 PLATFORM_* 常量时可由 env 追加
            cls._domain_env("AIPLAT_SOLUTION_DOMAIN", "ai-solution"),
        }
        extra = (os.environ.get("AIPLAT_PLACEHOLDER_DOMAINS") or "").strip()
        if extra:
            base.update(x.strip() for x in extra.split(",") if x.strip())
        return frozenset(x for x in base if x)

    @classmethod
    def default_tenant(cls) -> str:
        """Return platform default tenant id fallback (N09 K49).

        Prefer this over hardcoding ``\"default\"`` in ``tenant_id`` signature
        defaults / GraphIndex resolve fallbacks.
        """
        return cls.PLATFORM_DEFAULT_TENANT

    @classmethod
    def default_collection(cls) -> str:
        """Return platform default wiki/KB collection id (N09 K52).

        Prefer this over hardcoding ``\"default\"`` in ``collection_id``
        signature defaults / DDL.
        """
        return cls.PLATFORM_DEFAULT_COLLECTION

    @classmethod
    def default_profile(cls) -> str:
        """Return platform default skill/kanban profile id (N09 K52).

        Prefer this over hardcoding ``\"default\"`` in ``profile_id``
        signature defaults / DDL.
        """
        return cls.PLATFORM_DEFAULT_PROFILE

    @classmethod
    def default_session(cls) -> str:
        """Return platform default session id fallback (N09 K53).

        Prefer this over hardcoding ``\"default\"`` in ``session_id``
        signature defaults (kernel / syscall / FDE voice).
        """
        return cls.PLATFORM_DEFAULT_SESSION

    @classmethod
    def default_view_name(cls) -> str:
        """Return platform default cross-domain view name (N09 K64).

        Prefer this over hardcoding ``\"default\"`` in ``view_name``
        runtime fallbacks (CrossDomainResolver / K-wave arbit).
        """
        return cls.PLATFORM_DEFAULT_VIEW

    @classmethod
    def default_workspace_id(cls) -> str:
        """Return platform default named-workspace id (N09 K65).

        Prefer this over hardcoding ``\"default\"`` in named_workspace
        registry / resolve fallbacks (legacy AIPLAT_HOME agents layout).
        """
        return cls.PLATFORM_DEFAULT_WORKSPACE

    @classmethod
    def default_module_id(cls) -> str:
        """Return platform default builder project module id (N09 K68).

        Prefer this over hardcoding ``\"default\"`` in builder ``module_id``
        signature defaults / single-module path branches.
        """
        return cls.PLATFORM_DEFAULT_MODULE

    @classmethod
    def default_label(cls) -> str:
        """Return catch-all string fallback for non-isolation ids (N09 K69).

        Prefer this over hardcoding ``"default"`` in gateway ``channel``,
        memory ``agent_type``, learning ``benchmark_name``, builder
        ``output_style`` and similar label defaults.
        """
        return cls.PLATFORM_DEFAULT_LABEL

    def require_known_domain(self, domain_id: str) -> str:
        """Phase 1 hard acceptance: domain must be registered (or be tracking domain).

        Args:
            domain_id: domain 标识。
        """
        did = (domain_id or "").strip()
        if not did:
            raise ValueError("domain_id is required")
        known = set(self.list_domains())
        track = self.tracking_domain()
        if did == track or did in known:
            return did
        raise ValueError(
            f"unknown domain_id {did!r} — register via DomainRouter or use "
            f"tracking_domain()={track!r}"
        )

    def fallback_domains(self) -> List[str]:
        u"""Supplementary domains for cross-domain fallback."""
        return self._load_registry().get(
            "fallback_domains", [self.PLATFORM_DEFAULT_GRAPH_DOMAIN]
        )

    def register_domain(self, domain_id: str, config: dict, auto_rebuild: bool = True, tenant_id: str = PLATFORM_DEFAULT_TENANT):
        """Hot-register a new domain at runtime (no restart).

        Args:
            domain_id: domain 标识。
            config: config 参数。
            auto_rebuild: auto_rebuild 参数。
            tenant_id: 租户 ID。
        """
        registry_path = self._registry_path()
        registry = self._load_registry()
        config["tenant_id"] = tenant_id
        registry["domains"][domain_id] = config
        os.makedirs(os.path.dirname(registry_path), exist_ok=True)
        with open(registry_path, "w", encoding="utf-8") as f:
            json.dump(registry, f, ensure_ascii=False, indent=2)
        self._registry_cache = registry
        self._built = False  # force rebuild on next classify

        if auto_rebuild:
            try:
                from core.harness.knowledge.knowledge_abox_builder import rebuild_full
                collection_id = config.get("collection_id", domain_id)
                import asyncio
                asyncio.create_task(
                    asyncio.to_thread(rebuild_full, collection_id=collection_id)
                )
            except Exception:
                logging.getLogger(__name__).debug('Background rebuild failure does not block registration', exc_info=True)

    # ── v2.7: Scenario Selection ──

    def rank_domains_by_scenario_fit(
        self,
        industry: str = "",
        pain_points: str = "",
        limit: int = 5,
    ) -> List[Dict[str, Any]]:
        """Rank domains by scenario suitability (data-driven, not LLM).

        Args:
            industry: industry 参数。
            pain_points: pain_points 参数。
            limit: 返回条数上限。
        """
        try:
            # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
            from core.api.core_facade import recommend_order
            return recommend_order(industry=industry, pain_points=pain_points, limit=limit)
        except Exception:
            logging.getLogger(__name__).debug('rank_domains_by_scenario_fit failed', exc_info=True)

        # Fallback: pure maturity ranking
        try:
            # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
            from core.api.core_facade import compare_domains
            domains = compare_domains()
            result = []
            for d in domains[:limit]:
                result.append({
                    "domain_id": d["domain_id"],
                    "maturity_score": d["maturity_score"],
                    "level": d["level"],
                    "recommendation": "build_first" if d["maturity_score"] >= 60 else "defer",
                })
            return result
        except Exception:
            return []

    def list_domains_with_metadata(self) -> List[Dict[str, Any]]:
        u"""List all domains with maturity metadata for comparison UI."""
        try:
            # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
            from core.api.core_facade import compare_domains
            return compare_domains()
        except Exception:
            return [
                {"domain_id": d, "name": d, "maturity_score": 0, "level": "unknown"}
                for d in self.list_domains()
            ]

    def refresh_domain_maturity(
        self, domain_id: str = "", *, tenant_id: str = PLATFORM_DEFAULT_TENANT
    ) -> Dict[str, Any]:
        """Refresh maturity scores for one or all domains, writing back to registry.

        Args:
            domain_id: domain 标识。
            tenant_id: 租户；透传 compute_domain_maturity（N09 K19）。
        """
        import json as _json
        registry = self._load_registry()
        tid = (tenant_id or "").strip() or DomainRouter.default_tenant()

        # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
        from core.api.core_facade import compute_domain_maturity
        if domain_id:
            # 为什么：N09 K19 — registry 成熟度刷新须按租户 GraphIndex
            maturity = compute_domain_maturity(domain_id, tenant_id=tid)
            if domain_id in registry.get("domains", {}):
                registry["domains"][domain_id]["maturity"] = maturity["level"]
                registry["domains"][domain_id]["maturity_score"] = maturity["maturity_score"]
                registry["domains"][domain_id]["last_assessed_at"] = \
                    __import__('time').strftime("%Y-%m-%dT%H:%M:%SZ", __import__('time').gmtime())
        else:
            for did in list(registry.get("domains", {}).keys()):
                maturity = compute_domain_maturity(did, tenant_id=tid)
                registry["domains"].setdefault(did, {})
                registry["domains"][did]["maturity"] = maturity["level"]
                registry["domains"][did]["maturity_score"] = maturity["maturity_score"]
                registry["domains"][did]["last_assessed_at"] = \
                    __import__('time').strftime("%Y-%m-%dT%H:%M:%SZ", __import__('time').gmtime())

        reg_path = self._registry_path()
        with open(reg_path, "w", encoding="utf-8") as f:
            _json.dump(registry, f, ensure_ascii=False, indent=2)
        self._registry_cache = registry

        return {"refreshed": domain_id or "all", "domains_updated": len(registry.get("domains", {}))}

    # ═══════════════════════════════════════════════════════════════
    # Internal
    # ═══════════════════════════════════════════════════════════════

    def _ensure_built(self):
        u"""Lazy-build T1 label index + T2 weighted domain vectors from all YAMLs."""
        if self._built:
            return

        from core.harness.knowledge.ontology_loader import load_ontology_from_yaml

        self._label_index.clear()
        self._domain_vectors.clear()

        for did in self.list_domains():
            path = self._ontology_yaml_path(did)
            if not os.path.exists(path):
                continue
            domain = load_ontology_from_yaml(path)

            # Tier 1: invert class labels + categories + synonyms → index
            for cls in domain.classes:
                names = [cls.label] + list(cls.allowed_categories or [])
                names += list(cls.synonyms or [])
                for name in names:
                    if isinstance(name, str):
                        self._label_index[name.lower()] = did

            # Tier 2: weighted domain embedding
            text = (f"{domain.name} {domain.description} " * 3)
            text += " ".join(c.label for c in domain.classes)
            vec = self._embed(text)
            if vec is not None:
                self._domain_vectors[did] = vec

        self._built = True

    def _embed(self, text: str) -> Optional[np.ndarray]:
        u"""Embed text via InfraEmbeddingAdapter (reuses loaded model)."""
        try:
            from core.harness.knowledge.embedder import embed_text_semantic
            vec = embed_text_semantic(text)
            if vec is None:
                return None
            arr = np.array(vec, dtype=np.float32)
            return arr / (np.linalg.norm(arr) + 1e-8)
        except Exception:
            return None

    def _llm_classify(self, query: str) -> str:
        u"""LLM binary classification across registered domains."""
        domains = self.list_domains()
        if len(domains) <= 1:
            return domains[0] if domains else self.PLATFORM_KB_DOMAIN


        domain_names = ", ".join(
            f"{did}({self.domain_config(did).get('name', did)})"
            for did in domains
        )
        prompt = (
            f"可用领域: {domain_names}。\n"
            f"判断以下问题属于哪个领域，只输出领域ID名称：\n{query[:500]}"
        )

        fallback = self._load_registry().get(
            "fallback_domain", self.PLATFORM_KB_DOMAIN
        )
        try:
            import asyncio
            from core.harness.syscalls.llm import sys_llm_generate

            async def _call():
                return await sys_llm_generate(
                    prompt=prompt,
                    model=self._llm_model,
                    max_tokens=16,
                    temperature=0.0,
                )

            try:
                asyncio.get_running_loop()
            except RuntimeError:
                # Sync / worker-thread context — safe to spin a private loop.
                result = asyncio.run(_call())
            else:
                # Already on an event loop: waiting on run_coroutine_threadsafe
                # against *this* loop deadlocks (pre-LLM hang: step_1, Ollama idle).
                # Fail open; callers that need T3 should use an async path or
                # invoke classify() via asyncio.to_thread (no running loop there).
                logging.warning(
                    "DomainRouter._llm_classify: skip T3 on running event loop "
                    "(deadlock risk); fallback=%s",
                    fallback,
                )
                return fallback

            answer = str(result.get("content", "")).strip().lower()
            for did in domains:
                if did in answer:
                    return did
        except Exception as e:
            logging.debug(str(e), exc_info=True)

        return fallback

    def _load_registry(self) -> dict:
        u"""Lazy-load registry.json (cached per instance)."""
        if self._registry_cache is not None:
            return self._registry_cache

        path = self._registry_path()
        try:
            with open(path, "r", encoding="utf-8") as f:
                self._registry_cache = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            self._registry_cache = self._build_default_registry()
        return self._registry_cache

    def _build_default_registry(self) -> dict:
        u"""Auto-generate registry from existing ontology YAMLs."""
        from core.harness.knowledge.ontology_loader import load_all_domains

        domains = {}
        for did, dom in load_all_domains().items():
            domains[did] = {
                "name": dom.name,
                "description": dom.description,
                "ontology_file": f"{did}.yaml",
                "collection_id": (
                    "default" if did == self.PLATFORM_KB_DOMAIN else did
                ),

                "namespace": dom.namespace,
                "min_wiki_score": 0.25,
                "expand_subclasses": True,
                "system_prompt_id": f"domain-prompt-{did}",
                "min_cross_results": 3,
                "ontology_mapping": "best_effort",   # safe default; set "mandatory" for target domains
                "domain_skill_enabled": False,       # opt-in per domain
            }
        return {
            "version": "1.0.0",
            "domains": domains,
            "fallback_domain": self.PLATFORM_KB_DOMAIN,
            "fallback_domains": [self.PLATFORM_DEFAULT_GRAPH_DOMAIN],
            "routing": {
                "tiers": ["label_match", "embedding", "llm"],
                "embedding": {"min_confidence": 0.4, "min_margin": 0.08},
            },
        }
