"""Fact Ledger 评测门槛门（自 knowledge_pipeline/fact_ledger 剥离）。

职责：对各 ``run_*_suite`` 回执做诚实锁门槛聚合（certified 恒 false）。
非目标：不持有 FactLedger 存储核；不执行 suite I/O；不宣称 N* certified。

Canonical：apps/evaluation；harness fact_ledger 再导出以兼容。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional


def evaluate_raw_integrity_gate(
    results: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """N01 Raw 完整性门槛门：汇总 verify 回执；certified 恒 false。

    Args:
        results: ``verify_raw_integrity`` 回执列表（可含 ok=False 的探测结果）。

    Returns:
        gate 字典：passed/total/ok；``certified`` / ``n01_full_conformance`` 永远为 False。
    """
    items = list(results or [])
    total = len(items)
    passed = sum(1 for r in items if isinstance(r, dict) and r.get("ok") is True)
    issues: List[str] = []
    if total == 0:
        issues.append("no_verify_results")
    elif passed != total:
        issues.append("integrity_failures")
    # 为什么：调用方误标 certified 仍不得冒充 N01 全量认证
    for r in items:
        if isinstance(r, dict) and (
            r.get("certified") is True or r.get("n01_full_conformance") is True
        ):
            issues.append("honesty_certified_flag_forbidden")
            break
    ok = total > 0 and passed == total and not issues
    return {
        "gate": "raw_integrity",
        "ok": ok,
        "passed": passed,
        "total": total,
        "required": True,
        "issues": issues,
        # 诚实锁：单测/试点加深 ≠ 附录 N N01 certified
        "certified": False,
        "n01_full_conformance": False,
        "note": "FactLedger verify-on-read; DataSourceConfig path via ingest_datasource_raw (Batch G)",
    }

def evaluate_datasource_raw_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """N01 DataSource Raw 门槛门；certified 恒 false。

    Args:
        suite: ``run_datasource_raw_suite`` 回执。
    """
    s = dict(suite or {})
    issues: List[str] = []
    if not s:
        issues.append("suite_required")
    if s.get("ok") is not True:
        issues.append("suite_not_ok")
    if s.get("missing_required"):
        issues.append("missing_required_cases")
    if s.get("certified") is True or s.get("n01_full_conformance") is True:
        issues.append("honesty_certified_flag_forbidden")
    return {
        "gate": "datasource_raw_integrity",
        "ok": not issues,
        "passed": int(s.get("passed") or 0),
        "total": int(s.get("total") or 0),
        "required": True,
        "issues": issues,
        "certified": False,
        "n01_full_conformance": False,
        "note": "DataSourceConfig hash path; not all connectors / N01 certified",
    }

def evaluate_datasource_connector_matrix_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """N01 连接器矩阵门槛门；certified 恒 false。

    Args:
        suite: ``run_datasource_connector_matrix_suite`` 回执。
    """
    s = dict(suite or {})
    issues: List[str] = []
    if not s:
        issues.append("suite_required")
    if s.get("ok") is not True:
        issues.append("suite_not_ok")
    if s.get("missing_required"):
        issues.append("missing_required_cases")
    if s.get("certified") is True or s.get("n01_full_conformance") is True:
        issues.append("honesty_certified_flag_forbidden")
    return {
        "gate": "datasource_connector_matrix",
        "ok": not issues,
        "passed": int(s.get("passed") or 0),
        "total": int(s.get("total") or 0),
        "required": True,
        "issues": issues,
        "certified": False,
        "n01_full_conformance": False,
        "note": "Core source_type matrix; not vendor / N01 certified",
    }

def evaluate_datasource_vendor_matrix_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """N01 vendor 驱动矩阵门槛门；certified 恒 false。

    Args:
        suite: ``run_datasource_vendor_matrix_suite`` 回执。
    """
    s = dict(suite or {})
    issues: List[str] = []
    if not s:
        issues.append("suite_required")
    if s.get("ok") is not True:
        issues.append("suite_not_ok")
    if s.get("missing_required"):
        issues.append("missing_required_cases")
    if s.get("certified") is True or s.get("n01_full_conformance") is True:
        issues.append("honesty_certified_flag_forbidden")
    return {
        "gate": "datasource_vendor_matrix",
        "ok": not issues,
        "passed": int(s.get("passed") or 0),
        "total": int(s.get("total") or 0),
        "required": True,
        "issues": issues,
        "certified": False,
        "n01_full_conformance": False,
        "note": "vendor soft-probe matrix; not production / N01 certified",
    }

def evaluate_cross_tenant_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """N09 跨租户门槛门；certified 恒 false。

    Args:
        suite: ``run_cross_tenant_isolation_suite`` 回执。

    Returns:
        gate 字典。
    """
    s = dict(suite or {})
    issues: List[str] = []
    if not s:
        issues.append("suite_required")
    if s.get("ok") is not True:
        issues.append("suite_not_ok")
    if s.get("missing_required"):
        issues.append("missing_required_cases")
    if s.get("certified") is True or s.get("n09_full_conformance") is True:
        # 为什么：套件误标认证仍拒绝
        issues.append("honesty_certified_flag_forbidden")
    return {
        "gate": "cross_tenant_isolation",
        "ok": not issues,
        "passed": int(s.get("passed") or 0),
        "total": int(s.get("total") or 0),
        "required": True,
        "issues": issues,
        "certified": False,
        "n09_full_conformance": False,
        "note": (
            "FactLedger+ObjectSet+UnifiedAudit+Wiki/KB+GraphRAG+caller+"
            "GraphIndex+graph_write+cross_domain/snapshot deepen; "
            "not platform-wide zero-leak certified"
        ),
    }

def evaluate_claim_evidence_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """N03 Claim 证据门槛门；certified 恒 false。

    Args:
        suite: ``run_claim_evidence_suite`` 回执。

    Returns:
        gate 字典。
    """
    s = dict(suite or {})
    issues: List[str] = []
    if not s:
        issues.append("suite_required")
    if s.get("ok") is not True:
        issues.append("suite_not_ok")
    if s.get("missing_required"):
        issues.append("missing_required_cases")
    if s.get("certified") is True or s.get("n03_full_conformance") is True:
        # 为什么：套件误标认证仍拒绝
        issues.append("honesty_certified_flag_forbidden")
    return {
        "gate": "claim_evidence",
        "ok": not issues,
        "passed": int(s.get("passed") or 0),
        "total": int(s.get("total") or 0),
        "required": True,
        "issues": issues,
        "certified": False,
        "n03_full_conformance": False,
        "note": "Claim evidence harden; not N03/N24 certified",
    }

def evaluate_fact_revision_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """N24 Fact Revision 门槛门；certified 恒 false。

    Args:
        suite: ``run_fact_revision_suite`` 回执。

    Returns:
        gate 字典。
    """
    s = dict(suite or {})
    issues: List[str] = []
    if not s:
        issues.append("suite_required")
    if s.get("ok") is not True:
        issues.append("suite_not_ok")
    if s.get("missing_required"):
        issues.append("missing_required_cases")
    if s.get("certified") is True or s.get("n24_full_conformance") is True:
        # 为什么：套件误标认证仍拒绝
        issues.append("honesty_certified_flag_forbidden")
    return {
        "gate": "fact_revision",
        "ok": not issues,
        "passed": int(s.get("passed") or 0),
        "total": int(s.get("total") or 0),
        "required": True,
        "issues": issues,
        "certified": False,
        "n24_full_conformance": False,
        "note": "Fact revision harden; not N24 certified",
    }

def evaluate_claim_revision_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """N24 Claim Revision 门槛门；certified 恒 false。

    Args:
        suite: ``run_claim_revision_suite`` 回执。

    Returns:
        gate 字典。
    """
    s = dict(suite or {})
    issues: List[str] = []
    if not s:
        issues.append("suite_required")
    if s.get("ok") is not True:
        issues.append("suite_not_ok")
    if s.get("missing_required"):
        issues.append("missing_required_cases")
    if s.get("certified") is True or s.get("n24_full_conformance") is True:
        # 为什么：套件误标认证仍拒绝
        issues.append("honesty_certified_flag_forbidden")
    return {
        "gate": "claim_revision",
        "ok": not issues,
        "passed": int(s.get("passed") or 0),
        "total": int(s.get("total") or 0),
        "required": True,
        "issues": issues,
        "certified": False,
        "n24_full_conformance": False,
        "note": "Claim revision harden; not N24 certified",
    }

def evaluate_source_revision_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """N24 Source Revision 门槛门；certified 恒 false。

    Args:
        suite: ``run_source_revision_suite`` 回执。

    Returns:
        gate 字典。
    """
    s = dict(suite or {})
    issues: List[str] = []
    if not s:
        issues.append("suite_required")
    if s.get("ok") is not True:
        issues.append("suite_not_ok")
    if s.get("missing_required"):
        issues.append("missing_required_cases")
    if s.get("certified") is True or s.get("n24_full_conformance") is True:
        # 为什么：套件误标认证仍拒绝
        issues.append("honesty_certified_flag_forbidden")
    return {
        "gate": "source_revision",
        "ok": not issues,
        "passed": int(s.get("passed") or 0),
        "total": int(s.get("total") or 0),
        "required": True,
        "issues": issues,
        "certified": False,
        "n24_full_conformance": False,
        "note": "Source revision harden; not N24 certified",
    }

def evaluate_revision_restore_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """N24 Revision Restore 门槛门；certified 恒 false。

    Args:
        suite: ``run_revision_restore_suite`` 回执。

    Returns:
        gate 字典。
    """
    s = dict(suite or {})
    issues: List[str] = []
    if not s:
        issues.append("suite_required")
    if s.get("ok") is not True:
        issues.append("suite_not_ok")
    if s.get("missing_required"):
        issues.append("missing_required_cases")
    if s.get("certified") is True or s.get("n24_full_conformance") is True:
        # 为什么：套件误标认证仍拒绝
        issues.append("honesty_certified_flag_forbidden")
    return {
        "gate": "revision_restore",
        "ok": not issues,
        "passed": int(s.get("passed") or 0),
        "total": int(s.get("total") or 0),
        "required": True,
        "issues": issues,
        "certified": False,
        "n24_full_conformance": False,
        "note": "Revision restore harden; not N24 certified",
    }

def evaluate_revision_audit_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """N24 Revision Audit 门槛门；certified 恒 false。

    Args:
        suite: ``run_revision_audit_suite`` 回执。

    Returns:
        gate 字典。
    """
    s = dict(suite or {})
    issues: List[str] = []
    if not s:
        issues.append("suite_required")
    if s.get("ok") is not True:
        issues.append("suite_not_ok")
    if s.get("missing_required"):
        issues.append("missing_required_cases")
    if s.get("certified") is True or s.get("n24_full_conformance") is True:
        # 为什么：套件误标认证仍拒绝
        issues.append("honesty_certified_flag_forbidden")
    return {
        "gate": "revision_audit",
        "ok": not issues,
        "passed": int(s.get("passed") or 0),
        "total": int(s.get("total") or 0),
        "required": True,
        "issues": issues,
        "certified": False,
        "n24_full_conformance": False,
        "note": "Revision audit harden; not N24 certified",
    }

def evaluate_restore_approval_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """N24 审批式 Restore 门槛门；certified 恒 false。

    Args:
        suite: ``run_restore_approval_suite`` 回执。

    Returns:
        gate 字典。
    """
    s = dict(suite or {})
    issues: List[str] = []
    if not s:
        issues.append("suite_required")
    if s.get("ok") is not True:
        issues.append("suite_not_ok")
    if s.get("missing_required"):
        issues.append("missing_required_cases")
    if s.get("certified") is True or s.get("n24_full_conformance") is True:
        # 为什么：套件误标认证仍拒绝
        issues.append("honesty_certified_flag_forbidden")
    return {
        "gate": "restore_approval",
        "ok": not issues,
        "passed": int(s.get("passed") or 0),
        "total": int(s.get("total") or 0),
        "required": True,
        "issues": issues,
        "certified": False,
        "n24_full_conformance": False,
        "note": "Restore approval harden; not N24 certified",
    }

def evaluate_revision_action_bridge_gate(
    suite: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """N24 Revision→Action 桥接门槛门；certified 恒 false。

    Args:
        suite: ``run_revision_action_bridge_suite`` 回执。

    Returns:
        gate 字典。
    """
    s = dict(suite or {})
    issues: List[str] = []
    if not s:
        issues.append("suite_required")
    if s.get("ok") is not True:
        issues.append("suite_not_ok")
    if s.get("missing_required"):
        issues.append("missing_required_cases")
    if s.get("certified") is True or s.get("n24_full_conformance") is True:
        # 为什么：套件误标认证仍拒绝
        issues.append("honesty_certified_flag_forbidden")
    return {
        "gate": "revision_action_bridge",
        "ok": not issues,
        "passed": int(s.get("passed") or 0),
        "total": int(s.get("total") or 0),
        "required": True,
        "issues": issues,
        "certified": False,
        "n24_full_conformance": False,
        "note": "Revision action bridge harden; not N24 certified",
    }

