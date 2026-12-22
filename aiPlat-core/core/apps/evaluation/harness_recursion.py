"""Contrastive harness step and improvement library.

Public surface used by stage reflection, team brain, and the duty board.
Library entries stay empty until a contrast step commits evidence.
"""

from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

logger = logging.getLogger(__name__)

COMPONENT_KINDS = frozenset({
    "guardrail",
    "system_prompt",
    "plugin",
    "script",
    "tool_guidance",
    "memory",
    "skill",
    "subagent",
})

CONTRAST_STATE_KEYS = (
    "_tool_receipts",
    "_pseudo_tool",
    "_output_empty",
    "_output_files",
    "_reopened_outputs",
    "_no_reopen",
)

_FILE_BLOCK = re.compile(r"(?m)^##\s*FILE:\s*(\S+)")


def recursion_budget() -> int:
    """Task-level probe budget. Default 1; clamp 1..5."""
    try:
        n = int(os.environ.get("AIPLAT_HARNESS_RECURSION_BUDGET", "1"))
    except ValueError:
        n = 1
    return max(1, min(5, n))


def library_path() -> Path:
    """library_path。
    """
    from core.utils.paths import get_aiplat_data_dir

    return Path(get_aiplat_data_dir("eval/harness_improvement_library.json"))


def _load() -> List[Dict[str, Any]]:
    path = library_path()
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return data if isinstance(data, list) else []


def _save(rows: List[Dict[str, Any]]) -> None:
    """Persist improvement library JSON（原子写）。

    Args:
        rows: 库条目列表。
    """
    path = library_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def append_library_entry(entry: Dict[str, Any], *, max_entries: int = 200) -> None:
    """追加一条可回放经验；截断保序。

    Args:
        entry: 须含 experience / task_id 等字段。
        max_entries: 库最大条数。
    """
    rows = _load()
    rows.append(dict(entry))
    if len(rows) > max(1, int(max_entries)):
        rows = rows[-int(max_entries) :]
    _save(rows)

def recall_library(query: str = "", limit: int = 5) -> List[Dict[str, Any]]:
    """Return reusable components plus when/why text. Never a whole-harness inherit.

    Args:
        query: 查询文本。
        limit: 返回条数上限。
    """
    rows = _load()
    q = (query or "").strip().lower()
    if q:
        rows = [
            r for r in rows
            if q in str(r.get("experience") or "").lower()
            or q in str(r.get("task_id") or "").lower()
        ]
    return rows[: max(0, int(limit))]


def summarize_library(recent: int = 5) -> Dict[str, Any]:
    """Duty-board slice. Counts only; does not invent a success rate.

    Args:
        recent: recent 参数。
    """
    rows = _load()
    return {
        "available": bool(rows),
        "library_entries": len(rows),
        "pending_traces": 0,
        "inherit_whole": False,
        "recent": rows[: max(0, int(recent))],
    }


def format_library_overlay(rows: Sequence[Dict[str, Any]], max_components: int = 6) -> Optional[str]:
    """Next-task overlay. The public harness stays; components are optional.

    Args:
        rows: rows 参数。
        max_components: max_components 参数。
    """
    lines: List[str] = []
    for row in list(rows)[: max_components]:
        exp = str(row.get("experience") or "").strip()
        if exp:
            lines.append(exp)
    return "\n".join(lines) if lines else None


def file_paths_from_text(text: str) -> List[str]:
    """Paths declared as ``## FILE:`` blocks in stage or skill text.

    Args:
        text: 文本内容。
    """
    return [m.group(1).strip() for m in _FILE_BLOCK.finditer(text or "")]


def events_from_state(state: Dict[str, Any]) -> List[Dict[str, str]]:
    """events_from_state。

    Args:
        state: state 参数。
    """
    if not isinstance(state, dict):
        return []
    out: List[Dict[str, str]] = []
    if state.get("_output_empty"):
        out.append({"type": "empty_output", "key": "output"})
    if state.get("_pseudo_tool"):
        out.append({"type": "pseudo_tool", "key": "tool"})
    return out


def step_from_state(
    state: Dict[str, Any],
    commit: bool = False,
    stage_id: str = "",
) -> Optional[Dict[str, Any]]:
    """Pair this run's contrast events. Does not write the library unless commit is set.

    Args:
        state: state 参数。
        commit: commit 参数。
        stage_id: stage 标识。
    """
    events = events_from_state(state if isinstance(state, dict) else {})
    if not events:
        return None
    step: Dict[str, Any] = {"stage_id": stage_id, "events": events, "committed": False}
    if commit:
        # 最小组件：把对比事件写成可召回 experience（非整 harness 继承）
        kinds = sorted({str(e.get("type") or "") for e in events if e.get("type")})
        experience = (
            f"stage={stage_id or '-'} contrast events: "
            + ", ".join(kinds or ["unknown"])
        )
        entry = {
            "task_id": str((state or {}).get("_run_id") or (state or {}).get("run_id") or ""),
            "stage_id": stage_id,
            "experience": experience,
            "components": [{"kind": "guardrail", "name": k} for k in kinds if k in COMPONENT_KINDS]
            or [{"kind": "script", "name": "contrast_event"}],
            "events": events,
        }
        try:
            append_library_entry(entry)
            step["committed"] = True
        except Exception:
            logger.debug("harness recursion library commit failed", exc_info=True)
    return step


def run_contrastive_step(payload: Dict[str, Any], commit: bool = False) -> Dict[str, Any]:
    """Compose probes for one task. Without gold or probes, return an empty step.

    Args:
        payload: 载荷 dict。
        commit: 为 True 且有 probes 时写入 improvement library。
    """
    probes = payload.get("probes") if isinstance(payload, dict) else None
    items = probes if isinstance(probes, list) else []
    budget = recursion_budget()
    used = min(len(items), budget)
    components: List[Dict[str, Any]] = []
    for item in items[:used]:
        if isinstance(item, dict):
            kind = str(item.get("kind") or item.get("type") or "script")
            if kind not in COMPONENT_KINDS:
                kind = "script"
            components.append(
                {
                    "kind": kind,
                    "name": str(item.get("name") or item.get("id") or kind),
                }
            )
    committed = False
    if commit and components:
        experience = str(
            (payload or {}).get("experience")
            or (payload or {}).get("summary")
            or f"contrast probes={used}"
        )
        try:
            append_library_entry(
                {
                    "task_id": str((payload or {}).get("task_id") or ""),
                    "experience": experience,
                    "components": components,
                    "probes": used,
                }
            )
            committed = True
        except Exception:
            logger.debug("harness recursion probe commit failed", exc_info=True)
    return {
        "probes": used,
        "budget": budget,
        "committed": committed,
        "components": components,
    }
