"""
Async action store — aiosqlite-backed audit + pending-approval persistence.

Tables:
  - action_audit: immutable execution records with entity snapshots
  - pending_approvals: persistent stake locks for approval workflows
"""
from __future__ import annotations

import json
import logging
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Literal

logger = logging.getLogger(__name__)

# FDE usage-signal success set (Registry maps executed→success; historical rows may keep executed)
USAGE_SUCCESS_STATUSES = frozenset({"success", "executed", "done", "completed", "ok"})


def default_action_db_path() -> str:
    """Resolve ActionStore path (must not escape pytest AIPLAT_HOME).

    Order: ``AIPLAT_ACTION_DB_PATH`` → ``AIPLAT_EXECUTION_DB_PATH`` →
    ``$AIPLAT_HOME/data/action_store.sqlite3`` → ``./data/execution_store.db``.
    """
    for key in ("AIPLAT_ACTION_DB_PATH", "AIPLAT_EXECUTION_DB_PATH"):
        env = os.environ.get(key)
        if env:
            return env
    home = os.environ.get("AIPLAT_HOME")
    if home:
        return str(Path(home) / "data" / "action_store.sqlite3")
    return "./data/execution_store.db"


class ActionStore:
    """Async persistence for action audit trail and pending approvals."""

    def __init__(self, db_path: Optional[str] = None):
        """初始化。

        Args:
            db_path: db_path 参数。
        """
        self.db_path = db_path or default_action_db_path()

    async def initialize(self) -> None:
        """Create tables (idempotent)."""
        import aiosqlite
        import os
        parent = os.path.dirname(os.path.abspath(self.db_path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS action_audit (
                    audit_id TEXT PRIMARY KEY,
                    action_id TEXT NOT NULL,
                    entity_id TEXT NOT NULL,
                    domain_id TEXT NOT NULL,
                    tenant_id TEXT DEFAULT '',
                    from_state TEXT,
                    to_state TEXT,
                    actor TEXT,
                    role TEXT,
                    params TEXT,
                    result_status TEXT,
                    constraint_type TEXT,
                    effect_summary TEXT,
                    compensation TEXT,
                    entity_snapshot TEXT,
                    created_at TEXT DEFAULT (datetime('now'))
                )
            """)
            # 为什么：N24 J8 — 存量库补物理 tenant_id 列（召回前过滤；非改写历史 payload）
            async with db.execute("PRAGMA table_info(action_audit)") as cur:
                cols = {str(r[1]) for r in await cur.fetchall()}
            if "tenant_id" not in cols:
                await db.execute(
                    "ALTER TABLE action_audit ADD COLUMN tenant_id TEXT DEFAULT ''"
                )
            await db.execute("""
                CREATE TABLE IF NOT EXISTS pending_approvals (
                    lock_id TEXT PRIMARY KEY,
                    action_id TEXT NOT NULL,
                    entity_ref TEXT NOT NULL,
                    params TEXT,
                    actor TEXT,
                    status TEXT DEFAULT 'pending',
                    locked_until TEXT,
                    resolved_at TEXT,
                    resolver TEXT,
                    resolve_reason TEXT,
                    requested_at TEXT DEFAULT (datetime('now'))
                )
            """)
            await db.execute(
                "CREATE INDEX IF NOT EXISTS idx_audit_entity ON action_audit(entity_id, domain_id)"
            )
            await db.execute(
                "CREATE INDEX IF NOT EXISTS idx_audit_action ON action_audit(action_id)"
            )
            await db.execute(
                "CREATE INDEX IF NOT EXISTS idx_action_audit_domain_time "
                "ON action_audit(domain_id, created_at)"
            )
            await db.execute(
                "CREATE INDEX IF NOT EXISTS idx_action_audit_domain_actor "
                "ON action_audit(domain_id, actor, created_at)"
            )
            await db.execute(
                "CREATE INDEX IF NOT EXISTS idx_action_audit_tenant "
                "ON action_audit(tenant_id, created_at)"
            )
            await db.execute(
                "CREATE INDEX IF NOT EXISTS idx_pending_status ON pending_approvals(status)"
            )
            # Phase 3: ontology proposals table
            await db.execute("""
                CREATE TABLE IF NOT EXISTS ontology_proposals (
                    proposal_id TEXT PRIMARY KEY,
                    domain_id TEXT NOT NULL,
                    version_from TEXT,
                    version_to TEXT,
                    changes TEXT,
                    status TEXT DEFAULT 'draft',
                    author TEXT,
                    impact_analysis TEXT,
                    created_at TEXT DEFAULT (datetime('now'))
                )
            """)
            await db.execute("""
                CREATE TABLE IF NOT EXISTS usage_signal_baseline (
                    domain_id TEXT PRIMARY KEY,
                    baseline_calls_median REAL,
                    baseline_success_rate REAL,
                    baseline_active_days INTEGER,
                    captured_at TEXT NOT NULL,
                    captured_by TEXT
                )
            """)
            await db.commit()
        # 为什么：N24 J9 — initialize 后幂等回填物理 tenant_id（生产 caller）
        await self.backfill_tenant_id()

    async def backfill_tenant_id(self, *, batch_limit: int = 5000) -> Dict[str, Any]:
        """将空物理 ``tenant_id`` 从 ``params.tenant_id`` 回填（幂等；不改写 params）。

        Args:
            batch_limit: 单次最多更新行数（防巨型库一次锁太久）。

        Returns:
            ``updated`` / ``remaining_empty`` / ``batch_limit`` 统计；无 params 租户的行保持空列。
        """
        import aiosqlite

        lim = max(1, min(int(batch_limit or 5000), 100_000))
        updated = 0
        remaining_empty = 0
        async with aiosqlite.connect(self.db_path) as db:
            # 为什么：仅回填「物理列空且 params 有非空 tenant_id」；不猜测默认租户
            cur = await db.execute(
                """
                UPDATE action_audit
                SET tenant_id = trim(json_extract(params, '$.tenant_id'))
                WHERE audit_id IN (
                    SELECT audit_id FROM action_audit
                    WHERE COALESCE(tenant_id, '') = ''
                      AND json_extract(params, '$.tenant_id') IS NOT NULL
                      AND trim(COALESCE(json_extract(params, '$.tenant_id'), '')) != ''
                    LIMIT ?
                )
                """,
                (lim,),
            )
            updated = int(cur.rowcount or 0)
            await db.commit()
            async with db.execute(
                """
                SELECT COUNT(*) FROM action_audit
                WHERE COALESCE(tenant_id, '') = ''
                """
            ) as c2:
                row = await c2.fetchone()
                remaining_empty = int((row[0] if row else 0) or 0)
        return {
            "updated": updated,
            "remaining_empty": remaining_empty,
            "batch_limit": lim,
        }

    # ═══════════════════════════════════════════════════════
    # Audit
    # ═══════════════════════════════════════════════════════

    async def insert_audit(self, record: Dict[str, Any]) -> str:
        """Write an audit entry. Returns audit_id.

        Args:
            record: record 参数。
        """
        import aiosqlite
        audit_id = record.get("audit_id") or f"aud_{uuid.uuid4().hex[:16]}"
        snapshot = record.get("entity_snapshot")
        snapshot_json = json.dumps(snapshot, ensure_ascii=False) if snapshot else None

        # Auto-tag: if result is not_found and both states empty, flag it
        effect = record.get("effect_summary", "")
        if record.get("result_status") == "not_found" and not effect.strip():
            effect = "[ENTITY_MISSING]"

        params_obj = record.get("params", {})
        if not isinstance(params_obj, dict):
            try:
                params_obj = json.loads(params_obj or "{}")
            except (TypeError, ValueError, json.JSONDecodeError):
                params_obj = {}
        tid = str(record.get("tenant_id") or params_obj.get("tenant_id") or "").strip()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT INTO action_audit (
                    audit_id, action_id, entity_id, domain_id, tenant_id,
                    from_state, to_state, actor, role, params,
                    result_status, constraint_type, effect_summary,
                    compensation, entity_snapshot
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                audit_id,
                record.get("action_id", ""),
                record.get("entity_id", ""),
                record.get("domain_id", ""),
                tid,
                record.get("from_state", ""),
                record.get("to_state", ""),
                record.get("actor", "system"),
                record.get("role", ""),
                json.dumps(params_obj, ensure_ascii=False),
                record.get("result_status", "executed"),
                record.get("constraint_type", ""),
                effect,
                record.get("compensation", ""),
                snapshot_json,
            ))
            await db.commit()
        # 为什么：N24 J7 — ActionStore.action_audit 热路径 best-effort 写入统一审计总线
        if tid:
            try:
                # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
                from core.api.core_facade import (
                    append_unified_audit_event,
                )

                append_unified_audit_event(
                    tenant_id=tid,
                    event_id=str(audit_id),
                    stream="action_store",
                    event_type=str(record.get("result_status") or "executed"),
                    occurred_at=time.time(),
                    actor=str(record.get("actor") or "system"),
                    subject=str(record.get("action_id") or ""),
                    refs={
                        "entity_id": record.get("entity_id") or "",
                        "domain_id": record.get("domain_id") or "",
                    },
                    payload={
                        "audit_id": audit_id,
                        "action_id": record.get("action_id", ""),
                        "entity_id": record.get("entity_id", ""),
                        "domain_id": record.get("domain_id", ""),
                        "result_status": record.get("result_status", "executed"),
                        "params": params_obj,
                    },
                )
            except Exception:
                logger.warning(
                    "unified_audit_bus append failed for action_store %s",
                    audit_id,
                    exc_info=True,
                )
        return audit_id

    async def list_audit(
        self,
        entity_id: str = "",
        domain_id: str = "",
        tenant_id: str = "",
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Query audit entries by tenant/entity/domain（tenant 优先物理列）。

        Args:
            entity_id: entity 标识。
            domain_id: domain 标识。
            tenant_id: 租户（物理列；空则不按租户过滤）。
            limit: 返回条数上限。
        """
        import aiosqlite
        results: List[Dict[str, Any]] = []
        clauses: List[str] = []
        params: List[Any] = []
        tid = (tenant_id or "").strip()
        eid = (entity_id or "").strip()
        did = (domain_id or "").strip()
        if tid:
            # 为什么：J8 物理列优先；存量空列回退 params JSON 抽取
            clauses.append(
                "(COALESCE(tenant_id,'')=? OR "
                "(COALESCE(tenant_id,'')='' AND "
                "json_extract(params,'$.tenant_id')=?))"
            )
            params.extend([tid, tid])
        if eid:
            clauses.append("entity_id=?")
            params.append(eid)
        if did:
            clauses.append("domain_id=?")
            params.append(did)
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        lim = max(1, min(int(limit or 50), 500))
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                f"SELECT * FROM action_audit{where} "
                "ORDER BY created_at DESC LIMIT ?",
                (*params, lim),
            ) as cur:
                results = [dict(r) for r in await cur.fetchall()]
        return results

    # ═══════════════════════════════════════════════════════
    # Usage signals (FDE Tab⑧ — S1–S4; see FDE_USAGE_SIGNAL_MINIMAL_SET.md)
    # ═══════════════════════════════════════════════════════

    async def query_usage_signal(self, domain_id: str) -> Dict[str, Any]:
        """Aggregate S1–S4 for one domain from action_audit.

        Args:
            domain_id: domain 标识。
        """
        import aiosqlite

        domain = (domain_id or "").strip()
        if not domain:
            return {
                "domain_id": "",
                "dau_today": 0,
                "calls_today": 0,
                "success_rate_today": None,
                "active_days_30d": 0,
                "status": "unavailable",
            }

        success_list = sorted(USAGE_SUCCESS_STATUSES)
        placeholders = ",".join("?" * len(success_list))
        sql = f"""
        WITH today AS (
            SELECT actor, result_status
            FROM action_audit
            WHERE domain_id = ?
              AND created_at >= date('now', 'start of day')
        ),
        last30 AS (
            SELECT created_at
            FROM action_audit
            WHERE domain_id = ?
              AND created_at >= date('now', '-30 days')
        )
        SELECT
          (SELECT COUNT(DISTINCT actor) FROM today) AS dau_today,
          (SELECT COUNT(*) FROM today) AS calls_today,
          (SELECT
             CASE WHEN COUNT(*) = 0 THEN NULL
             ELSE SUM(CASE WHEN result_status IN ({placeholders})
                           THEN 1 ELSE 0 END) * 1.0 / COUNT(*)
             END FROM today) AS success_rate_today,
          (SELECT COUNT(DISTINCT date(created_at)) FROM last30) AS active_days_30d
        """
        params = (domain, domain, *success_list)
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(sql, params) as cur:
                row = await cur.fetchone()
        if not row:
            return {
                "domain_id": domain,
                "dau_today": 0,
                "calls_today": 0,
                "success_rate_today": None,
                "active_days_30d": 0,
                "status": "ok",
            }
        rate = row["success_rate_today"]
        return {
            "domain_id": domain,
            "dau_today": int(row["dau_today"] or 0),
            "calls_today": int(row["calls_today"] or 0),
            "success_rate_today": float(rate) if rate is not None else None,
            "active_days_30d": int(row["active_days_30d"] or 0),
            "status": "ok",
        }

    async def query_usage_trend(
        self, domain_id: str, days: int = 30
    ) -> List[Dict[str, Any]]:
        """Per-day DAU / calls / success_rate for the last ``days`` days.

        Args:
            domain_id: domain 标识。
            days: days 参数。
        """
        import aiosqlite

        domain = (domain_id or "").strip()
        if not domain:
            return []
        if days <= 0 or days > 365:
            raise ValueError(f"days out of range: {days}")

        success_list = sorted(USAGE_SUCCESS_STATUSES)
        placeholders = ",".join("?" * len(success_list))
        sql = f"""
        SELECT
          date(created_at) AS day,
          COUNT(DISTINCT actor) AS dau,
          COUNT(*) AS calls,
          SUM(CASE WHEN result_status IN ({placeholders})
                   THEN 1 ELSE 0 END) * 1.0 / NULLIF(COUNT(*), 0) AS success_rate
        FROM action_audit
        WHERE domain_id = ?
          AND created_at >= date('now', ?)
        GROUP BY date(created_at)
        ORDER BY day
        """
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                sql, (*success_list, domain, f"-{int(days)} days")
            ) as cur:
                rows = await cur.fetchall()
        return [
            {
                "day": r["day"],
                "dau": int(r["dau"] or 0),
                "calls": int(r["calls"] or 0),
                "success_rate": float(r["success_rate"]) if r["success_rate"] is not None else None,
            }
            for r in rows
        ]

    async def upsert_usage_baseline(
        self,
        domain_id: str,
        *,
        baseline_calls_median: float,
        baseline_success_rate: float,
        baseline_active_days: int,
        captured_by: str = "fde",
    ) -> Dict[str, Any]:
        """upsert_usage_baseline。

        Args:
            domain_id: domain 标识。
            baseline_calls_median: baseline_calls_median 参数。
            baseline_success_rate: baseline_success_rate 参数。
            baseline_active_days: baseline_active_days 参数。
            captured_by: captured_by 参数。
        """
        import aiosqlite

        domain = (domain_id or "").strip()
        if not domain:
            raise ValueError("domain_id required")
        captured_at = datetime.now(timezone.utc).isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                INSERT INTO usage_signal_baseline (
                    domain_id, baseline_calls_median, baseline_success_rate,
                    baseline_active_days, captured_at, captured_by
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(domain_id) DO UPDATE SET
                    baseline_calls_median = excluded.baseline_calls_median,
                    baseline_success_rate = excluded.baseline_success_rate,
                    baseline_active_days = excluded.baseline_active_days,
                    captured_at = excluded.captured_at,
                    captured_by = excluded.captured_by
                """,
                (
                    domain,
                    float(baseline_calls_median),
                    float(baseline_success_rate),
                    int(baseline_active_days),
                    captured_at,
                    captured_by,
                ),
            )
            await db.commit()
        return {
            "domain_id": domain,
            "baseline_calls_median": float(baseline_calls_median),
            "baseline_success_rate": float(baseline_success_rate),
            "baseline_active_days": int(baseline_active_days),
            "captured_at": captured_at,
            "captured_by": captured_by,
        }

    async def get_usage_baseline(self, domain_id: str) -> Optional[Dict[str, Any]]:
        """获取 usage_baseline。

        Args:
            domain_id: domain 标识。
        """
        import aiosqlite

        domain = (domain_id or "").strip()
        if not domain:
            return None
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM usage_signal_baseline WHERE domain_id = ?",
                (domain,),
            ) as cur:
                row = await cur.fetchone()
        return dict(row) if row else None

    async def capture_usage_baseline_from_trend(
        self, domain_id: str, *, days: int = 30, captured_by: str = "fde"
    ) -> Dict[str, Any]:
        """Median calls / mean success / active days from trend window.

        Args:
            domain_id: domain 标识。
            days: days 参数。
            captured_by: captured_by 参数。
        """
        import statistics

        trend = await self.query_usage_trend(domain_id, days=days)
        if not trend:
            raise RuntimeError(f"no usage data for {domain_id}; baseline not captured")
        calls = [int(r["calls"]) for r in trend]
        rates = [float(r["success_rate"]) for r in trend if r.get("success_rate") is not None]
        return await self.upsert_usage_baseline(
            domain_id,
            baseline_calls_median=float(statistics.median(calls)),
            baseline_success_rate=float(statistics.mean(rates)) if rates else 0.0,
            baseline_active_days=len(trend),
            captured_by=captured_by,
        )

    async def list_audit_domains(self, limit: int = 50) -> List[str]:
        """Distinct domain_id values present in action_audit (peer discovery).

        Args:
            limit: 返回条数上限。
        """
        import aiosqlite

        lim = max(1, min(int(limit), 200))
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                """
                SELECT DISTINCT domain_id FROM action_audit
                WHERE domain_id IS NOT NULL AND TRIM(domain_id) != ''
                ORDER BY domain_id
                LIMIT ?
                """,
                (lim,),
            ) as cur:
                rows = await cur.fetchall()
        return [str(r[0]) for r in rows if r and r[0]]

    async def query_independence_stats(
        self, domain_id: str, *, days: int = 90
    ) -> Dict[str, Any]:
        """Stats for escort A-group: non-platform actors / actions / failures.

        Args:
            domain_id: domain 标识。
            days: days 参数。
        """
        import aiosqlite

        domain = (domain_id or "").strip()
        if not domain:
            return {
                "domain_id": "",
                "non_platform_actors": 0,
                "non_platform_actions": 0,
                "non_platform_failures": 0,
                "actors": [],
            }
        days = max(1, min(int(days), 365))
        # SQLite: exclude platform-ish actors in SQL + python filter
        sql = """
        SELECT actor, result_status, COUNT(*) AS n
        FROM action_audit
        WHERE domain_id = ?
          AND created_at >= date('now', ?)
          AND actor IS NOT NULL AND TRIM(actor) != ''
        GROUP BY actor, result_status
        """
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(sql, (domain, f"-{days} days")) as cur:
                rows = await cur.fetchall()

        def _platform(actor: str) -> bool:
            a = (actor or "").strip().lower()
            if not a or a in {"system", "ops", "ops_sync", "fde", "platform"}:
                return True
            if a.startswith("fde_") or a.startswith("ops_") or a.startswith("aiplat"):
                return True
            return False

        by_actor: Dict[str, Dict[str, int]] = {}
        for r in rows:
            actor = str(r["actor"] or "")
            if _platform(actor):
                continue
            slot = by_actor.setdefault(actor, {"actions": 0, "failures": 0})
            n = int(r["n"] or 0)
            slot["actions"] += n
            st = str(r["result_status"] or "").lower()
            if st in {"failed", "failure", "error", "blocked"}:
                slot["failures"] += n

        actors = [
            {"actor": a, "actions": v["actions"], "failures": v["failures"]}
            for a, v in sorted(by_actor.items(), key=lambda x: -x[1]["actions"])
        ]
        return {
            "domain_id": domain,
            "days": days,
            "non_platform_actors": len(actors),
            "non_platform_actions": sum(a["actions"] for a in actors),
            "non_platform_failures": sum(a["failures"] for a in actors),
            "actors": actors[:20],
        }

    # ═══════════════════════════════════════════════════════
    # Pending Approvals
    # ═══════════════════════════════════════════════════════

    async def insert_pending(self, approval: Dict[str, Any]) -> str:
        """Create a pending-approval record. Returns lock_id.

        Args:
            approval: approval 参数。
        """
        import aiosqlite
        lock_id = approval.get("lock_id") or f"stake_{uuid.uuid4().hex[:16]}"
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT INTO pending_approvals (
                    lock_id, action_id, entity_ref, params, actor, locked_until, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                lock_id,
                approval.get("action_id", ""),
                approval.get("entity_ref", ""),
                json.dumps(approval.get("params", {}), ensure_ascii=False),
                approval.get("actor", "system"),
                approval.get("locked_until"),
                "pending",
            ))
            await db.commit()
        return lock_id

    async def get_pending(self, lock_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a pending approval by lock_id.

        Args:
            lock_id: lock 标识。
        """
        import aiosqlite
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM pending_approvals WHERE lock_id = ?", (lock_id,)
            ) as cur:
                row = await cur.fetchone()
                if not row:
                    return None
                d = dict(row)
                if d.get("params"):
                    try:
                        d["params"] = json.loads(d["params"])
                    except (json.JSONDecodeError, TypeError):
                        pass  # noqa: cleanup-best-effort — params may be malformed JSON
                return d

    async def resolve_pending(
        self,
        lock_id: str,
        status: Literal["approved", "rejected", "expired"],
        resolver: str = "system",
        reason: str = "",
    ) -> bool:
        """Mark a pending approval as resolved. Returns True if updated.

        Args:
            lock_id: lock 标识。
            status: status 参数。
            resolver: resolver 参数。
            reason: reason 参数。
        """
        import aiosqlite
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                """UPDATE pending_approvals
                   SET status=?, resolved_at=datetime('now'), resolver=?, resolve_reason=?
                   WHERE lock_id=? AND status='pending'""",
                (status, resolver, reason, lock_id),
            )
            await db.commit()
            return cur.rowcount > 0

    async def list_pending_by_entity(self, entity_ref: str) -> List[Dict[str, Any]]:
        """List all pending approvals for an entity.

        Args:
            entity_ref: entity_ref 参数。
        """
        import aiosqlite
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM pending_approvals WHERE entity_ref=? AND status='pending' ORDER BY requested_at DESC",
                (entity_ref,),
            ) as cur:
                return [dict(r) for r in await cur.fetchall()]

    async def expire_stale_approvals(self, now_ts: Optional[float] = None) -> int:
        """Auto-expire approvals past their locked_until timestamp. Returns count.

        Args:
            now_ts: now_ts 参数。
        """
        import aiosqlite
        ts = now_ts or time.time()
        deadline = datetime.fromtimestamp(ts).isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                """UPDATE pending_approvals
                   SET status='expired', resolved_at=datetime('now'), resolve_reason='auto-expired'
                   WHERE status='pending' AND locked_until IS NOT NULL AND locked_until < ?""",
                (deadline,),
            )
            await db.commit()
            return cur.rowcount

    # ═══════════════════════════════════════════════════════
    # Ontology proposals (Phase 3)
    # ═══════════════════════════════════════════════════════

    async def insert_ontology_proposal(
        self, proposal_id: str, domain_id: str, version_from: str, version_to: str,
        changes: str, status: str, author: str, impact: str,
    ) -> str:
        """insert_ontology_proposal。

        Args:
            proposal_id: proposal 标识。
            domain_id: domain 标识。
            version_from: version_from 参数。
            version_to: version_to 参数。
            changes: changes 参数。
            status: status 参数。
            author: author 参数。
            impact: impact 参数。
        """
        import aiosqlite
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS ontology_proposals (
                    proposal_id TEXT PRIMARY KEY,
                    domain_id TEXT NOT NULL,
                    version_from TEXT,
                    version_to TEXT,
                    changes TEXT,
                    status TEXT DEFAULT 'draft',
                    author TEXT,
                    impact_analysis TEXT,
                    created_at TEXT DEFAULT (datetime('now'))
                )
            """)
            await db.execute("""
                INSERT INTO ontology_proposals
                (proposal_id, domain_id, version_from, version_to, changes, status, author, impact_analysis)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (proposal_id, domain_id, version_from, version_to, changes, status, author, impact))
            await db.commit()
        return proposal_id

    async def get_ontology_proposal(self, proposal_id: str) -> Optional[Dict[str, Any]]:
        """获取 ontology_proposal。

        Args:
            proposal_id: proposal 标识。
        """
        import aiosqlite
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM ontology_proposals WHERE proposal_id = ?", (proposal_id,)
            ) as cur:
                row = await cur.fetchone()
                return dict(row) if row else None

    async def update_ontology_proposal_status(self, proposal_id: str, status: str) -> bool:
        """更新 ontology_proposal_status。

        Args:
            proposal_id: proposal 标识。
            status: status 参数。
        """
        import aiosqlite
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                "UPDATE ontology_proposals SET status = ? WHERE proposal_id = ?",
                (status, proposal_id),
            )
            await db.commit()
            return cur.rowcount > 0

    async def update_ontology_proposal_impact(self, proposal_id: str, impact: str) -> bool:
        """Persist updated impact_analysis (P2-L1: records tier approval evidence).

        Args:
            proposal_id: proposal 标识。
            impact: impact 参数。
        """
        import aiosqlite
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                "UPDATE ontology_proposals SET impact_analysis = ? WHERE proposal_id = ?",
                (impact, proposal_id),
            )
            await db.commit()
            return cur.rowcount > 0

    async def list_ontology_proposals(self, domain_id: str) -> List[Dict[str, Any]]:
        """列出 ontology_proposals。

        Args:
            domain_id: domain 标识。
        """
        import aiosqlite
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM ontology_proposals WHERE domain_id = ? ORDER BY created_at DESC LIMIT 50",
                (domain_id,),
            ) as cur:
                return [dict(r) for r in await cur.fetchall()]
