"""工厂绿锁：测真 APPROVED 后锁定产物，默认重建不得静默 LLM 覆盖。

非目标：不替代 HITL；不替代 quality_gate 契约硬闸。
入口：write_factory_lock / read_factory_lock / clear_factory_lock /
should_reuse_locked_rebuild。
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import time
from typing import Any, Dict, List, Optional

_log = logging.getLogger("aiplat.factory_green_lock")

LOCK_FILENAME = "factory_lock.json"
_DEFAULT_ARTIFACTS = (
    "agent_app",
    "frontend_pages",
    "architecture",
    "prd",
    "test_cases",
    "test_report",
)


def _lock_path(output_dir: str) -> str:
    return os.path.join(str(output_dir or "").rstrip(os.sep), LOCK_FILENAME)


def _file_sha256(path: str) -> Optional[str]:
    if not path or not os.path.isfile(path):
        return None
    h = hashlib.sha256()
    try:
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


def hash_factory_artifacts(
    output_dir: str,
    *,
    artifacts: Optional[List[str]] = None,
) -> Dict[str, str]:
    """对 output_dir 下产物文件算 sha256。

    Args:
        output_dir: 工厂项目输出目录。
        artifacts: 产物基名列表（无后缀）；默认核心六件套。

    Returns:
        ``{artifact: sha256}``；缺失文件省略。
    """
    names = list(artifacts or _DEFAULT_ARTIFACTS)
    out: Dict[str, str] = {}
    root = str(output_dir or "").strip()
    if not root:
        return out
    for name in names:
        for ext in (".json", ".md", ".yaml", ".yml"):
            p = os.path.join(root, f"{name}{ext}")
            digest = _file_sha256(p)
            if digest:
                out[name] = digest
                break
    return out


def write_factory_lock(
    output_dir: str,
    *,
    recommendation: str = "APPROVED",
    pass_rate: float = 1.0,
    project_id: str = "",
    reason: str = "true_test_approved",
    artifacts: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """测真通过后写入绿锁。

    Args:
        output_dir: 输出目录。
        recommendation: 测真结论（通常 APPROVED）。
        pass_rate: 0..1 或 0..100。
        project_id: 项目 id（审计）。
        reason: 加锁原因。
        artifacts: 纳入哈希的产物名。

    Returns:
        写入的 lock 对象；目录不可写时返回 ``{"ok": False, ...}``。
    """
    root = str(output_dir or "").strip()
    if not root:
        return {"ok": False, "error": "empty_output_dir"}
    try:
        os.makedirs(root, exist_ok=True)
    except OSError as e:
        return {"ok": False, "error": str(e)[:200]}
    rate = float(pass_rate or 0.0)
    if rate > 1.0:
        rate = rate / 100.0
    lock: Dict[str, Any] = {
        "ok": True,
        "version": 1,
        "project_id": str(project_id or ""),
        "recommendation": str(recommendation or "APPROVED").upper(),
        "pass_rate": max(0.0, min(1.0, rate)),
        "lock_reason": str(reason or "true_test_approved"),
        "locked_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "artifacts": hash_factory_artifacts(root, artifacts=artifacts),
    }
    path = _lock_path(root)
    try:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(lock, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        lock["path"] = path
        return lock
    except OSError as e:
        _log.warning("write_factory_lock failed: %s", e)
        return {"ok": False, "error": str(e)[:200]}


def read_factory_lock(output_dir: str) -> Optional[Dict[str, Any]]:
    """读取绿锁；不存在或坏 JSON 返回 None。

    Args:
        output_dir: 输出目录。
    """
    path = _lock_path(output_dir)
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as fh:
            obj = json.load(fh)
        return obj if isinstance(obj, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def clear_factory_lock(output_dir: str) -> bool:
    """删除绿锁文件。

    Args:
        output_dir: 输出目录。

    Returns:
        是否删除成功（本就不存在视为成功）。
    """
    path = _lock_path(output_dir)
    if not os.path.isfile(path):
        return True
    try:
        os.remove(path)
        return True
    except OSError:
        return False


def is_factory_lock_active(output_dir: str) -> bool:
    """绿锁存在且 recommendation 为通过类。

    Args:
        output_dir: 输出目录。
    """
    lock = read_factory_lock(output_dir)
    if not lock or not lock.get("ok", True):
        return False
    rec = str(lock.get("recommendation") or "").upper()
    return rec in {"APPROVED", "PASS", "CONDITIONAL", "CONDITIONAL_APPROVAL"}


def should_reuse_locked_rebuild(
    output_dir: str,
    *,
    force_regenerate: bool = False,
) -> bool:
    """默认重建是否应拒绝 LLM 全量覆盖（复用锁内产物）。

    Args:
        output_dir: 输出目录。
        force_regenerate: 用户显式强制重生成时返回 False。
    """
    if force_regenerate:
        return False
    return is_factory_lock_active(output_dir)


def maybe_write_lock_from_test_report(
    output_dir: str,
    test_report: Any,
    *,
    project_id: str = "",
) -> Optional[Dict[str, Any]]:
    """若报告 APPROVED 则写绿锁。

    Args:
        output_dir: 输出目录。
        test_report: 报告 dict / raw JSON 字符串。
        project_id: 项目 id。

    Returns:
        写入的 lock；未通过或不写时 None。
    """
    report: Dict[str, Any] = {}
    if isinstance(test_report, dict):
        raw = test_report.get("raw_output")
        if isinstance(raw, str) and raw.strip().startswith("{"):
            try:
                parsed = json.loads(raw)
                report = parsed if isinstance(parsed, dict) else test_report
            except json.JSONDecodeError:
                report = test_report
        else:
            report = test_report
    elif isinstance(test_report, str) and test_report.strip().startswith("{"):
        try:
            parsed = json.loads(test_report)
            report = parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return None
    rec = str(report.get("recommendation") or "").upper()
    if rec not in {"APPROVED", "PASS", "CONDITIONAL", "CONDITIONAL_APPROVAL"}:
        return None
    meta = report.get("meta") if isinstance(report.get("meta"), dict) else {}
    rate = meta.get("pass_rate")
    if rate is None:
        rate = report.get("pass_rate")
    try:
        rate_f = float(rate) if rate is not None else 1.0
    except (TypeError, ValueError):
        rate_f = 1.0
    return write_factory_lock(
        output_dir,
        recommendation=rec,
        pass_rate=rate_f,
        project_id=project_id,
        reason="true_test_approved",
    )
