"""ToolEvolutionEngine — 工具用量度量与候选淘汰（诚实化 + 正确性标注基建）。

职责：
- 记录 transport 成败与可选 task_correctness；
- 滑动窗口 + Wilson 下界产出淘汰/改进**候选**。

非目标：
- 默认不写运行时消费的 deprecated；
- 不自动 bootstrap 写 handler；
- 不把回归分数回喂进化（Phase 3 产品化另议）。

状态机：
- ``AIPLAT_TOOL_EVOLUTION_ENABLED`` 默认 False
- ``AIPLAT_TOOL_EVOLUTION_DRY_RUN`` 默认 True
- ``AIPLAT_TOOL_EVOLUTION_WINDOW_DAYS`` 默认 30
- ``AIPLAT_TOOL_EVOLUTION_MIN_SAMPLES`` 默认 30
"""

from __future__ import annotations

import logging
import math
import os
import sqlite3
import sys
import threading
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

logger = logging.getLogger(__name__)

# 为什么：status 无注册表/syscall 消费方；对外计数必须标历史未消费，避免「已淘汰」观感。
_DEPRECATED_STATS_LABEL = "historical_unconsumed"


def _env_flag(name: str, default: bool) -> bool:
    """解析布尔环境变量。

    Args:
        name: 环境变量名。
        default: 未设置时的默认值。

    Returns:
        解析后的布尔值。
    """
    raw = os.getenv(name)
    if raw is None or str(raw).strip() == "":
        return default
    return str(raw).strip().lower() in ("1", "true", "yes", "y", "on")


def _env_int(name: str, default: int) -> int:
    """解析整数环境变量。

    Args:
        name: 环境变量名。
        default: 默认值。

    Returns:
        正整数（非法时回退 default）。
    """
    raw = os.getenv(name)
    if raw is None or str(raw).strip() == "":
        return default
    try:
        return max(1, int(str(raw).strip()))
    except ValueError:
        return default


def tool_evolution_enabled() -> bool:
    """cron/任务是否跑工具进化判定。

    Returns:
        True 时才执行判定；默认 False。
    """
    return _env_flag("AIPLAT_TOOL_EVOLUTION_ENABLED", False)


def tool_evolution_dry_run() -> bool:
    """判定时是否禁止写库（只产候选）。

    Returns:
        True 时不调用 ``mark_deprecated``；默认 True。
    """
    return _env_flag("AIPLAT_TOOL_EVOLUTION_DRY_RUN", True)


def tool_evolution_window_days() -> int:
    """候选判定使用的滑动窗口天数。

    Returns:
        窗口天数，默认 30。
    """
    return _env_int("AIPLAT_TOOL_EVOLUTION_WINDOW_DAYS", 30)


def tool_evolution_min_samples() -> int:
    """窗口内进入候选所需的最小样本量。

    Returns:
        最小样本，默认 30（高于噪声区的 10）。
    """
    return _env_int("AIPLAT_TOOL_EVOLUTION_MIN_SAMPLES", 30)


def wilson_lower_bound(
    successes: int,
    n: int,
    *,
    z: float = 1.96,
) -> float:
    """Wilson 得分区间下界（点估计在小样本下不可靠）。

    Args:
        successes: 成功次数。
        n: 总次数。
        z: 正态分位数，默认 1.96≈95%。

    Returns:
        [0,1] 下界；n<=0 时返回 0.0。
    """
    if n <= 0:
        return 0.0
    successes = max(0, min(int(successes), int(n)))
    n = int(n)
    p = successes / n
    z2 = z * z
    denom = 1.0 + z2 / n
    centre = p + z2 / (2.0 * n)
    spread = z * math.sqrt((p * (1.0 - p) + z2 / (4.0 * n)) / n)
    return max(0.0, min(1.0, (centre - spread) / denom))


class ToolEvolutionEngine:
    """工具用量度量与 status 标记（status 当前无运行时消费方）。"""

    def __init__(
        self,
        db_path: str = "~/.aiplat/tool_metrics.db",
        success_threshold: float = 0.3,
        deprecation_threshold: float = 0.1,
    ):
        """初始化度量库。

        Args:
            db_path: SQLite 路径。
            success_threshold: Wilson 下界低于此 → needs_improvement。
            deprecation_threshold: Wilson 下界低于此 → deprecate 候选。
        """
        self.db_path = os.path.expanduser(db_path)
        self.success_threshold = success_threshold
        self.deprecation_threshold = deprecation_threshold
        self._lock = threading.Lock()
        self._init_db()

    def _init_db(self) -> None:
        with self._lock:
            parent = os.path.dirname(self.db_path)
            if parent:
                os.makedirs(parent, exist_ok=True)
            conn = sqlite3.connect(self.db_path)
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS tool_metrics (
                    tool_name TEXT PRIMARY KEY,
                    total_calls INTEGER DEFAULT 0,
                    success_calls INTEGER DEFAULT 0,
                    failure_calls INTEGER DEFAULT 0,
                    avg_latency_ms REAL DEFAULT 0,
                    last_used TEXT,
                    last_error TEXT,
                    status TEXT DEFAULT 'active',
                    improvement_count INTEGER DEFAULT 0,
                    quality_score REAL DEFAULT 0.5
                );
                CREATE TABLE IF NOT EXISTS tool_errors (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tool_name TEXT NOT NULL,
                    error_type TEXT,
                    error_message TEXT,
                    timestamp TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS gap_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    gap_type TEXT NOT NULL,
                    context TEXT,
                    frequency INTEGER DEFAULT 1,
                    last_seen TEXT NOT NULL,
                    resolved BOOLEAN DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS call_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tool_name TEXT NOT NULL,
                    ts TEXT NOT NULL,
                    transport_success INTEGER,
                    task_correctness INTEGER,
                    tool_version TEXT,
                    task_id TEXT,
                    latency_ms REAL DEFAULT 0,
                    error_type TEXT,
                    error_message TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_call_events_tool_ts
                    ON call_events(tool_name, ts);
                """
            )
            conn.commit()
            conn.close()

    def record_call(
        self,
        tool_name: str,
        success: Optional[bool] = None,
        latency_ms: float = 0,
        error_type: str = "",
        error_message: str = "",
        *,
        transport_success: Optional[bool] = None,
        task_correctness: Optional[bool] = None,
        tool_version: str = "",
        task_id: str = "",
    ) -> None:
        """记录一次工具调用事件（区分 transport 与 task 正确性）。

        Args:
            tool_name: 工具名。
            success: 兼容旧参；仅当 ``transport_success`` 未传时作为 transport 成败。
            latency_ms: 延迟毫秒。
            error_type: 错误类型。
            error_message: 错误摘要。
            transport_success: 调用是否成功返回；``None``=未知，**不得**当成 True。
            task_correctness: 任务是否做对；``None``=无正确性标注。
            tool_version: 可选工具版本。
            task_id: 可选任务/run id。
        """
        if transport_success is None and success is not None:
            transport_success = bool(success)

        # 为什么：ON CONFLICT 不更新 status，避免把 deprecated「复活」为 active。
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            now = datetime.now(timezone.utc).isoformat()
            ts_int = (
                None
                if transport_success is None
                else (1 if transport_success else 0)
            )
            tc_int = (
                None
                if task_correctness is None
                else (1 if task_correctness else 0)
            )
            conn.execute(
                """
                INSERT INTO call_events(
                    tool_name, ts, transport_success, task_correctness,
                    tool_version, task_id, latency_ms, error_type, error_message
                ) VALUES (?,?,?,?,?,?,?,?,?)
                """,
                (
                    tool_name,
                    now,
                    ts_int,
                    tc_int,
                    tool_version or "",
                    task_id or "",
                    float(latency_ms or 0),
                    error_type or "",
                    (error_message or "")[:500],
                ),
            )

            # 聚合表仅在 transport 已知时更新，避免把「未知」记成成功。
            if transport_success is not None:
                ok = bool(transport_success)
                conn.execute(
                    """
                    INSERT INTO tool_metrics(
                        tool_name, total_calls, success_calls, failure_calls,
                        avg_latency_ms, last_used, last_error, status
                    )
                    VALUES(?, 1, ?, ?, ?, ?, ?, 'active')
                    ON CONFLICT(tool_name) DO UPDATE SET
                        total_calls = total_calls + 1,
                        success_calls = success_calls + ?,
                        failure_calls = failure_calls + ?,
                        avg_latency_ms = (avg_latency_ms * total_calls + ?) / (total_calls + 1),
                        last_used = ?,
                        last_error = CASE WHEN ? != '' THEN ? ELSE last_error END
                    """,
                    (
                        tool_name,
                        1 if ok else 0,
                        0 if ok else 1,
                        latency_ms,
                        now,
                        error_type,
                        1 if ok else 0,
                        0 if ok else 1,
                        latency_ms,
                        now,
                        error_type,
                        error_type,
                    ),
                )
                if not ok:
                    conn.execute(
                        "INSERT INTO tool_errors(tool_name, error_type, error_message, timestamp) "
                        "VALUES(?,?,?,?)",
                        (
                            tool_name,
                            error_type or "unknown",
                            (error_message or "")[:500],
                            now,
                        ),
                    )
            else:
                # 未知 transport：确保工具行存在但不污染成功率。
                conn.execute(
                    """
                    INSERT INTO tool_metrics(tool_name, last_used, status)
                    VALUES(?, ?, 'active')
                    ON CONFLICT(tool_name) DO UPDATE SET last_used = excluded.last_used
                    """,
                    (tool_name, now),
                )

            conn.commit()
            conn.close()

    def record_gap(self, gap_type: str, context: str = "") -> None:
        """记录能力缺口。

        Args:
            gap_type: 缺口类型。
            context: 上下文摘要。
        """
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            now = datetime.now(timezone.utc).isoformat()
            existing = conn.execute(
                "SELECT id, frequency FROM gap_log "
                "WHERE gap_type=? AND context=? AND resolved=0",
                (gap_type, context),
            ).fetchone()
            if existing:
                conn.execute(
                    "UPDATE gap_log SET frequency=frequency+1, last_seen=? WHERE id=?",
                    (now, existing[0]),
                )
            else:
                conn.execute(
                    "INSERT INTO gap_log(gap_type, context, last_seen) VALUES(?,?,?)",
                    (gap_type, context, now),
                )
            conn.commit()
            conn.close()

    def get_underperforming_tools(
        self,
        *,
        window_days: Optional[int] = None,
        min_samples: Optional[int] = None,
    ) -> list[dict]:
        """按滑动窗口 + Wilson 下界返回低表现工具。

        优先使用窗口内已标注的 ``task_correctness``；样本不足则回退
        ``transport_success``（并在结果中标明 ``metric_kind``）。

        Args:
            window_days: 覆盖默认窗口天数。
            min_samples: 覆盖默认最小样本。

        Returns:
            含 wilson_lb / sample_n / metric_kind 等字段的列表。
        """
        days = int(window_days or tool_evolution_window_days())
        min_n = int(min_samples or tool_evolution_min_samples())
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()

        with self._lock:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                SELECT tool_name,
                       transport_success,
                       task_correctness
                FROM call_events
                WHERE ts >= ?
                """,
                (cutoff,),
            ).fetchall()
            conn.close()

        by_tool: dict[str, dict[str, list[int]]] = {}
        for r in rows:
            name = r["tool_name"]
            bucket = by_tool.setdefault(
                name, {"correctness": [], "transport": []}
            )
            if r["task_correctness"] is not None:
                bucket["correctness"].append(int(r["task_correctness"]))
            if r["transport_success"] is not None:
                bucket["transport"].append(int(r["transport_success"]))

        out: list[dict] = []
        for name, bucket in by_tool.items():
            if len(bucket["correctness"]) >= min_n:
                series = bucket["correctness"]
                metric_kind = "task_correctness"
            elif len(bucket["transport"]) >= min_n:
                series = bucket["transport"]
                metric_kind = "transport_success"
            else:
                continue

            n = len(series)
            successes = sum(series)
            rate = successes / n
            lb = wilson_lower_bound(successes, n)
            if lb >= self.success_threshold:
                continue
            out.append(
                {
                    "tool_name": name,
                    "success_rate": rate,
                    "wilson_lb": lb,
                    "sample_n": n,
                    "successes": successes,
                    "metric_kind": metric_kind,
                    "window_days": days,
                    "total_calls": n,
                }
            )

        out.sort(key=lambda x: (x["wilson_lb"], x["success_rate"]))
        return out

    def get_frequent_gaps(self, min_frequency: int = 3) -> list[dict]:
        """返回高频未解决缺口。

        Args:
            min_frequency: 最小出现次数。

        Returns:
            gap_log 行字典列表。
        """
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM gap_log WHERE frequency >= ? AND resolved = 0 "
                "ORDER BY frequency DESC",
                (min_frequency,),
            ).fetchall()
            conn.close()
            return [dict(r) for r in rows]

    def mark_deprecated(self, tool_name: str) -> None:
        """将 tool_metrics.status 标为 deprecated（无运行时消费方）。

        Args:
            tool_name: 工具名。
        """
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            conn.execute(
                "UPDATE tool_metrics SET status='deprecated' WHERE tool_name=?",
                (tool_name,),
            )
            conn.commit()
            conn.close()

    def get_tool_status(self, tool_name: str) -> Optional[str]:
        """读取单个工具的 status 字段。

        Args:
            tool_name: 工具名。

        Returns:
            status 字符串，或 None。
        """
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            row = conn.execute(
                "SELECT status FROM tool_metrics WHERE tool_name=?",
                (tool_name,),
            ).fetchone()
            conn.close()
            return row[0] if row else None

    def mark_gap_resolved(self, gap_id: int) -> None:
        """标记缺口已解决。

        Args:
            gap_id: gap 行 id。
        """
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            conn.execute("UPDATE gap_log SET resolved=1 WHERE id=?", (gap_id,))
            conn.commit()
            conn.close()

    def get_tool_stats(self) -> dict[str, Any]:
        """汇总工具度量计数（deprecated 标为历史未消费）。

        Returns:
            含 active/deprecated 计数与诚实标签的字典。
        """
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            active = conn.execute(
                "SELECT COUNT(*) as c FROM tool_metrics WHERE status='active'"
            ).fetchone()["c"]
            deprecated = conn.execute(
                "SELECT COUNT(*) as c FROM tool_metrics WHERE status='deprecated'"
            ).fetchone()["c"]
            gaps = conn.execute(
                "SELECT COUNT(*) as c FROM gap_log WHERE resolved=0"
            ).fetchone()["c"]
            events = conn.execute(
                "SELECT COUNT(*) as c FROM call_events"
            ).fetchone()["c"]
            conn.close()
            return {
                "active_tools": active,
                "deprecated_tools": deprecated,
                "deprecated_tools_label": _DEPRECATED_STATS_LABEL,
                "consumed_by_runtime": False,
                "unresolved_gaps": gaps,
                "call_events": events,
                "window_days": tool_evolution_window_days(),
                "min_samples": tool_evolution_min_samples(),
            }


def _park_phase3_candidate(payload: dict[str, Any]) -> None:
    """Phase 3 轻量落盘：写 deprecated 时追加 JSONL（非完整审批箱）。

    Args:
        payload: 候选摘要字段。
    """
    try:
        import json
        from datetime import datetime, timezone

        path = os.path.expanduser(
            os.getenv(
                "AIPLAT_TOOL_EVOLUTION_PARK",
                "~/.aiplat/tool_evolution_candidates.jsonl",
            )
        )
        parent = os.path.dirname(path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        row = dict(payload)
        row["parked_at"] = datetime.now(timezone.utc).isoformat()
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError:
        logger.debug("phase3 park write failed", exc_info=True)


class AutoToolRegenerator:
    """根据度量产出淘汰/改进候选；默认 dry-run 不写库。"""

    def __init__(self, evolution: ToolEvolutionEngine):
        """初始化。

        Args:
            evolution: ToolEvolutionEngine 实例。
        """
        self.evolution = evolution

    async def regenerate_underperforming(
        self,
        *,
        dry_run: Optional[bool] = None,
    ) -> list[dict[str, Any]]:
        """扫描低表现工具并产出候选；dry_run 时不写 status。

        Args:
            dry_run: 覆盖环境默认；True 只产候选，False 才调用 mark_deprecated。
                写库前必过脏数据门；写 deprecated 时轻量 park 到 JSONL（Phase 3）。

        Returns:
            候选字典列表（含 wilson_lb / metric_kind / window）。
        """
        if dry_run is None:
            dry_run = tool_evolution_dry_run()

        # Phase 3 写库前置：脏度量库禁止 mark_deprecated（除非 DIRTY_ACK）。
        if not dry_run:
            from core.harness.optimization.tool_evolution_dirty import (
                assert_tool_evolution_write_clean,
            )

            assert_tool_evolution_write_clean(self.evolution.db_path)

        under = self.evolution.get_underperforming_tools()
        candidates: list[dict[str, Any]] = []

        for tool in under:
            lb = float(tool.get("wilson_lb") or 0)
            rate = float(tool.get("success_rate") or 0)
            name = tool["tool_name"]
            sample_n = int(tool.get("sample_n") or tool.get("total_calls") or 0)
            metric_kind = str(tool.get("metric_kind") or "transport_success")
            window_days = int(tool.get("window_days") or tool_evolution_window_days())

            if lb < self.evolution.deprecation_threshold:
                written = False
                if not dry_run:
                    self.evolution.mark_deprecated(name)
                    written = True
                    _park_phase3_candidate(
                        {
                            "tool": name,
                            "action": "deprecate",
                            "wilson_lb": lb,
                            "sample_n": sample_n,
                            "metric_kind": metric_kind,
                        }
                    )
                candidates.append(
                    {
                        "tool": name,
                        "action": "deprecate",
                        "rate": rate,
                        "wilson_lb": lb,
                        "sample_n": sample_n,
                        "metric_kind": metric_kind,
                        "window_days": window_days,
                        "reason": f"{metric_kind}_wilson_lb_below_deprecation_threshold",
                        "written": written,
                        "dry_run": bool(dry_run),
                    }
                )
            elif lb < self.evolution.success_threshold:
                candidates.append(
                    {
                        "tool": name,
                        "action": "needs_improvement",
                        "rate": rate,
                        "wilson_lb": lb,
                        "sample_n": sample_n,
                        "metric_kind": metric_kind,
                        "window_days": window_days,
                        "reason": f"{metric_kind}_wilson_lb_below_success_threshold",
                        "written": False,
                        "dry_run": bool(dry_run),
                    }
                )

        return candidates

    async def auto_bootstrap_gaps(self) -> list[str]:
        """预留：为高频缺口 bootstrap 工具（dead_path，全仓无生产 cron 调用）。

        Returns:
            成功 bootstrap 的描述字符串列表。
        """
        gaps = self.evolution.get_frequent_gaps(min_frequency=3)
        bootstrapped: list[str] = []
        for gap in gaps:
            try:
                repo_root = os.path.dirname(
                    os.path.dirname(
                        os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
                    )
                )
                core_path = os.path.join(repo_root, "aiPlat-core")
                if core_path not in sys.path:
                    sys.path.insert(0, core_path)
                from core.harness.optimization.tool_bootstrap import ToolBootstrapEngine

                engine = ToolBootstrapEngine()
                result = await engine.bootstrap_for_gap(
                    gap["gap_type"], gap.get("context", "")
                )
                if result:
                    self.evolution.mark_gap_resolved(gap["id"])
                    bootstrapped.append(
                        f"bootstrapped:{gap['gap_type']} (freq={gap['frequency']})"
                    )
            except Exception:
                logger.debug("auto_bootstrap_gaps failed", exc_info=True)
        return bootstrapped


_evolution: Optional[ToolEvolutionEngine] = None
_regenerator: Optional[AutoToolRegenerator] = None


def get_tool_evolution() -> ToolEvolutionEngine:
    """获取进程内 ToolEvolutionEngine 单例。

    Returns:
        共享引擎实例。
    """
    global _evolution
    if _evolution is None:
        _evolution = ToolEvolutionEngine()
    return _evolution


def get_regenerator() -> AutoToolRegenerator:
    """获取进程内 AutoToolRegenerator 单例。

    Returns:
        共享 regenerator 实例。
    """
    global _regenerator
    if _regenerator is None:
        _regenerator = AutoToolRegenerator(get_tool_evolution())
    return _regenerator


def _reset_tool_evolution_singletons_for_tests() -> None:
    """测试用：清空单例。"""
    global _evolution, _regenerator
    _evolution = None
    _regenerator = None
