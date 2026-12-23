"""P0-G：审批豁免台账（具名审批人 + 到期收回）。

职责：加载/规范化豁免条目；按 tool 模式匹配；过期自动失效；YAML 持久化
（upsert / revoke，供 HTTP 经 CoreFacade 调用）。
非目标：不替代 PolicyGate / ApprovalGate；不做管理端 UI。

读序：``docs/architecture/plans/p0g-a3-approval-trust-design.md`` §2.3。
"""
from __future__ import annotations

import logging
import os
import tempfile
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


@dataclass
class ApprovalExemption:
    """一条具名、有到期日的审批豁免。

    Attributes:
        exemption_id: 稳定 ID。
        tool_pattern: fnmatch 工具名（如 ``email`` / ``notifier*``）。
        approved_by: 具名审批人（禁止空 / admin 占位）。
        expires_at: ISO-8601 截止；到期后失效。
        rationale: 豁免理由。
        tenant_id: 可选租户范围（空=不限）。
        actor_id: 可选执行者范围（空=不限）。
        revoked: 显式收回。
    """

    exemption_id: str
    tool_pattern: str
    approved_by: str
    expires_at: str
    rationale: str = ""
    tenant_id: str = ""
    actor_id: str = ""
    revoked: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """to_dict。"""
        return asdict(self)


def _parse_expires(raw: str) -> Optional[datetime]:
    s = str(raw or "").strip()
    if not s:
        return None
    try:
        text = s.replace("Z", "+00:00")
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def _actor_ok(name: str) -> bool:
    a = str(name or "").strip()
    if not a:
        return False
    return a.lower() not in ("admin", "anonymous", "dev-anonymous", "unknown", "none")


def normalize_exemption(raw: Any) -> Optional[ApprovalExemption]:
    """规范化单条豁免；缺必填或审批人非法 → None。

    Args:
        raw: dict 条目。
    """
    if not isinstance(raw, dict):
        return None
    eid = str(raw.get("exemption_id") or raw.get("id") or "").strip()
    pattern = str(raw.get("tool_pattern") or raw.get("tool") or "").strip()
    approved_by = str(raw.get("approved_by") or "").strip()
    expires_at = str(raw.get("expires_at") or "").strip()
    if not eid or not pattern or not expires_at:
        return None
    if not _actor_ok(approved_by):
        logger.warning("approval_exemption: reject id=%s bad approved_by=%r", eid, approved_by)
        return None
    if _parse_expires(expires_at) is None:
        logger.warning("approval_exemption: reject id=%s bad expires_at=%r", eid, expires_at)
        return None
    return ApprovalExemption(
        exemption_id=eid,
        tool_pattern=pattern,
        approved_by=approved_by,
        expires_at=expires_at,
        rationale=str(raw.get("rationale") or "")[:500],
        tenant_id=str(raw.get("tenant_id") or "").strip(),
        actor_id=str(raw.get("actor_id") or "").strip(),
        revoked=bool(raw.get("revoked")),
    )


def exemption_is_active(
    item: ApprovalExemption,
    *,
    now: Optional[datetime] = None,
) -> bool:
    """未撤销且未过期。

    Args:
        item: 豁免条目。
        now: 可选当前时间（UTC）。
    """
    if item.revoked:
        return False
    exp = _parse_expires(item.expires_at)
    if exp is None:
        return False
    t = now or datetime.now(timezone.utc)
    return t < exp


def match_tool(pattern: str, tool_name: str) -> bool:
    """fnmatch 工具名。

    Args:
        pattern: 模式。
        tool_name: 工具名。
    """
    import fnmatch

    return fnmatch.fnmatch(str(tool_name or ""), str(pattern or ""))


def find_active_exemption(
    exemptions: List[ApprovalExemption],
    *,
    tool_name: str,
    tenant_id: str = "",
    actor_id: str = "",
    now: Optional[datetime] = None,
) -> Optional[ApprovalExemption]:
    """查找当前有效豁免（首条命中）。

    Args:
        exemptions: 台账列表。
        tool_name: 工具名。
        tenant_id: 租户。
        actor_id: 执行者。
        now: 可选当前时间。
    """
    tid = str(tenant_id or "").strip()
    aid = str(actor_id or "").strip()
    for ex in exemptions:
        if not exemption_is_active(ex, now=now):
            continue
        if not match_tool(ex.tool_pattern, tool_name):
            continue
        if ex.tenant_id and tid and ex.tenant_id != tid:
            continue
        if ex.actor_id and aid and ex.actor_id != aid:
            continue
        return ex
    return None


def default_exemptions_path() -> Path:
    """默认台账路径：``$AIPLAT_HOME/approvals/exemptions.yaml``。"""
    home = os.getenv("AIPLAT_HOME", "").strip() or str(Path.home() / ".aiplat")
    override = os.getenv("AIPLAT_APPROVAL_EXEMPTIONS_PATH", "").strip()
    if override:
        return Path(override)
    return Path(home) / "approvals" / "exemptions.yaml"


def load_exemptions(path: Optional[Path] = None) -> List[ApprovalExemption]:
    """从 YAML 加载豁免台账（文件缺失 → 空列表）。

    Args:
        path: 可选路径；默认 ``default_exemptions_path()``。
    """
    p = path or default_exemptions_path()
    if not p.is_file():
        return []
    try:
        import yaml

        raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except Exception as e:
        logger.warning("approval_exemption: load failed %s: %s", p, e)
        return []
    items = raw.get("exemptions") if isinstance(raw, dict) else None
    if not isinstance(items, list):
        return []
    out: List[ApprovalExemption] = []
    for row in items:
        ex = normalize_exemption(row)
        if ex is not None:
            out.append(ex)
    return out


def save_exemptions(
    items: List[ApprovalExemption],
    path: Optional[Path] = None,
) -> Path:
    """原子写回 YAML 台账。

    Args:
        items: 完整台账列表。
        path: 可选路径；默认 ``default_exemptions_path()``。

    Returns:
        写入路径。
    """
    import yaml

    p = path or default_exemptions_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "exemptions": [ex.to_dict() for ex in items],
    }
    text = yaml.safe_dump(payload, allow_unicode=True, sort_keys=False)
    fd, tmp_name = tempfile.mkstemp(
        prefix="exemptions.",
        suffix=".yaml.tmp",
        dir=str(p.parent),
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, p)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:  # noqa: cleanup best-effort; primary error re-raised below
            logger.debug("approval_exemption: tmp cleanup failed path=%s", tmp_name, exc_info=True)
        raise
    return p


def list_exemptions(
    *,
    path: Optional[Path] = None,
    active_only: bool = False,
    now: Optional[datetime] = None,
) -> List[ApprovalExemption]:
    """列出台账条目。

    Args:
        path: 可选路径。
        active_only: True 时仅返回未撤销且未过期。
        now: 可选当前时间。
    """
    items = load_exemptions(path)
    if not active_only:
        return items
    return [ex for ex in items if exemption_is_active(ex, now=now)]


def upsert_exemption(
    raw: Dict[str, Any],
    *,
    path: Optional[Path] = None,
    approved_by: str,
) -> Tuple[Optional[ApprovalExemption], Optional[str]]:
    """新增或覆盖同 ``exemption_id`` 的豁免；``approved_by`` 强制为可信签批人。

    Args:
        raw: 请求体字段（tool_pattern / expires_at / rationale 等）。
        path: 可选路径。
        approved_by: 可信身份解析出的签批人（覆盖 body）。

    Returns:
        ``(exemption, error_code)``；成功时 error_code 为 None。
    """
    body = dict(raw) if isinstance(raw, dict) else {}
    eid = str(body.get("exemption_id") or body.get("id") or "").strip()
    if not eid:
        eid = f"ex-{uuid.uuid4().hex[:12]}"
    body["exemption_id"] = eid
    body["approved_by"] = str(approved_by or "").strip()
    body["revoked"] = False
    ex = normalize_exemption(body)
    if ex is None:
        return None, "exemption_invalid"
    p = path or default_exemptions_path()
    items = load_exemptions(p)
    out: List[ApprovalExemption] = [x for x in items if x.exemption_id != eid]
    out.append(ex)
    save_exemptions(out, p)
    return ex, None


def revoke_exemption(
    exemption_id: str,
    *,
    path: Optional[Path] = None,
    revoked_by: str = "",
) -> Tuple[Optional[ApprovalExemption], Optional[str]]:
    """将指定豁免标为 revoked 并写回。

    Args:
        exemption_id: 豁免 ID。
        path: 可选路径。
        revoked_by: 操作人（仅审计日志）。

    Returns:
        ``(exemption, error_code)``；未找到时 error_code=``exemption_not_found``。
    """
    eid = str(exemption_id or "").strip()
    if not eid:
        return None, "exemption_id_required"
    p = path or default_exemptions_path()
    items = load_exemptions(p)
    found: Optional[ApprovalExemption] = None
    out: List[ApprovalExemption] = []
    for ex in items:
        if ex.exemption_id == eid:
            found = ApprovalExemption(
                exemption_id=ex.exemption_id,
                tool_pattern=ex.tool_pattern,
                approved_by=ex.approved_by,
                expires_at=ex.expires_at,
                rationale=ex.rationale,
                tenant_id=ex.tenant_id,
                actor_id=ex.actor_id,
                revoked=True,
            )
            out.append(found)
        else:
            out.append(ex)
    if found is None:
        return None, "exemption_not_found"
    save_exemptions(out, p)
    logger.info(
        "approval_exemption: revoked id=%s by=%s",
        eid,
        str(revoked_by or "").strip() or "unknown",
    )
    return found, None


@dataclass
class ExemptionLedger:
    """内存台账（可热加载路径）。"""

    path: Path = field(default_factory=default_exemptions_path)
    _items: List[ApprovalExemption] = field(default_factory=list)

    def reload(self) -> int:
        """重新加载；返回条数。"""
        self._items = load_exemptions(self.path)
        return len(self._items)

    def lookup(
        self,
        tool_name: str,
        *,
        tenant_id: str = "",
        actor_id: str = "",
        now: Optional[datetime] = None,
    ) -> Optional[ApprovalExemption]:
        """查找有效豁免。

        Args:
            tool_name: 工具名。
            tenant_id: 租户。
            actor_id: 执行者。
            now: 可选当前时间。
        """
        if not self._items:
            self.reload()
        return find_active_exemption(
            self._items,
            tool_name=tool_name,
            tenant_id=tenant_id,
            actor_id=actor_id,
            now=now,
        )

    def list_items(self, *, active_only: bool = False) -> List[ApprovalExemption]:
        """列出条目（先 reload）。

        Args:
            active_only: 仅有效条目。
        """
        self.reload()
        if not active_only:
            return list(self._items)
        return [ex for ex in self._items if exemption_is_active(ex)]

    def upsert(
        self,
        raw: Dict[str, Any],
        *,
        approved_by: str,
    ) -> Tuple[Optional[ApprovalExemption], Optional[str]]:
        """upsert 并刷新内存。

        Args:
            raw: 请求体。
            approved_by: 可信签批人。
        """
        ex, err = upsert_exemption(raw, path=self.path, approved_by=approved_by)
        self.reload()
        return ex, err

    def revoke(
        self,
        exemption_id: str,
        *,
        revoked_by: str = "",
    ) -> Tuple[Optional[ApprovalExemption], Optional[str]]:
        """撤销并刷新内存。

        Args:
            exemption_id: 豁免 ID。
            revoked_by: 操作人。
        """
        ex, err = revoke_exemption(
            exemption_id, path=self.path, revoked_by=revoked_by
        )
        self.reload()
        return ex, err


_ledger: Optional[ExemptionLedger] = None


def get_exemption_ledger() -> ExemptionLedger:
    """进程内单例台账。"""
    global _ledger
    if _ledger is None:
        _ledger = ExemptionLedger()
        _ledger.reload()
    return _ledger


def _reset_exemption_ledger_for_tests() -> None:
    """测试用：清空单例（非生产 API）。"""
    global _ledger
    _ledger = None
