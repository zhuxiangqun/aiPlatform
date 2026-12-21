"""tool_evolution 脏数据复核（Phase 3 写库前置门）。

职责：在允许 ``dry_run=False`` / 写 ``deprecated`` 前，检查度量库是否仍含
「无 call_events 却有聚合 success」等不可信历史脏数据。
非目标：自动清洗库；实现工具运行时淘汰；替代审批箱。
"""

from __future__ import annotations

import os
import sqlite3
from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional


@dataclass
class ToolEvolutionDirtyReport:
    """脏数据审计结果。

    Attributes:
        clean: 是否允许写库（无阻断级发现，或已显式 ACK）。
        db_path: 审计的库路径。
        findings: 人类可读发现列表。
        legacy_metrics_without_events: 有聚合调用但无 call_events 的工具数。
        call_events: call_events 行数（表不存在则为 -1）。
        ack: 是否设置了 ``AIPLAT_TOOL_EVOLUTION_DIRTY_ACK``。
    """

    clean: bool
    db_path: str
    findings: List[str]
    legacy_metrics_without_events: int
    call_events: int
    ack: bool

    def as_dict(self) -> Dict[str, Any]:
        """序列化为普通 dict。

        Returns:
            可 JSON 化的报告。
        """
        return asdict(self)


def tool_evolution_dirty_ack() -> bool:
    """运维是否显式确认可在脏库上写 deprecated。

    Returns:
        环境变量 ``AIPLAT_TOOL_EVOLUTION_DIRTY_ACK`` 为 1/true/yes/on 时 True。
    """
    raw = os.getenv("AIPLAT_TOOL_EVOLUTION_DIRTY_ACK", "0")
    return str(raw).strip().lower() in ("1", "true", "yes", "on")


def audit_tool_evolution_dirtiness(
    db_path: str,
    *,
    honor_ack: bool = True,
) -> ToolEvolutionDirtyReport:
    """审计 tool_metrics.db 是否含阻断写库的脏信号。

    Args:
        db_path: SQLite 路径（可含 ``~``）。
        honor_ack: True 时若已 ACK 则 ``clean=True``（仍保留 findings）。

    Returns:
        ``ToolEvolutionDirtyReport``。
    """
    path = os.path.expanduser(db_path)
    findings: List[str] = []
    legacy = 0
    events = -1
    ack = tool_evolution_dirty_ack()

    if not os.path.isfile(path):
        # 无库 = 新部署，视为干净
        return ToolEvolutionDirtyReport(
            clean=True,
            db_path=path,
            findings=[],
            legacy_metrics_without_events=0,
            call_events=0,
            ack=ack,
        )

    try:
        conn = sqlite3.connect(path)
        try:
            tables = {
                r[0]
                for r in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            if "call_events" not in tables:
                findings.append("missing_table:call_events")
                events = -1
            else:
                events = int(
                    conn.execute("SELECT COUNT(*) FROM call_events").fetchone()[0]
                )

            if "tool_metrics" in tables:
                rows = conn.execute(
                    "SELECT tool_name, total_calls, success_calls FROM tool_metrics "
                    "WHERE COALESCE(total_calls, 0) > 0"
                ).fetchall()
                for name, total, succ in rows:
                    n_ev = 0
                    if "call_events" in tables:
                        n_ev = int(
                            conn.execute(
                                "SELECT COUNT(*) FROM call_events WHERE tool_name=?",
                                (name,),
                            ).fetchone()[0]
                        )
                    # 为什么：L0 前可能只有聚合表；无事件却记 success → 不可作淘汰依据。
                    if n_ev == 0 and int(succ or 0) > 0:
                        legacy += 1
                        findings.append(
                            f"legacy_metric_without_events:{name}"
                            f"(total={total},success={succ})"
                        )
        finally:
            conn.close()
    except sqlite3.Error as e:
        findings.append(f"sqlite_error:{type(e).__name__}:{e}")

    blocking = bool(findings)
    clean = (not blocking) or (honor_ack and ack)
    return ToolEvolutionDirtyReport(
        clean=clean,
        db_path=path,
        findings=findings,
        legacy_metrics_without_events=legacy,
        call_events=events if events >= 0 else 0,
        ack=ack,
    )


def assert_tool_evolution_write_clean(
    db_path: str,
    *,
    honor_ack: bool = True,
) -> ToolEvolutionDirtyReport:
    """写库前硬门：脏则 raise。

    Args:
        db_path: SQLite 路径。
        honor_ack: 是否承认 ``AIPLAT_TOOL_EVOLUTION_DIRTY_ACK``。

    Returns:
        通过的审计报告。

    Raises:
        RuntimeError: 存在阻断级脏数据且未 ACK。
    """
    report = audit_tool_evolution_dirtiness(db_path, honor_ack=honor_ack)
    if not report.clean:
        raise RuntimeError(
            "tool_evolution_dirty_gate: "
            + "; ".join(report.findings[:8])
            + (" …" if len(report.findings) > 8 else "")
            + " — set AIPLAT_TOOL_EVOLUTION_DIRTY_ACK=1 only after review, "
            "or rebuild ~/.aiplat/tool_metrics.db"
        )
    return report
