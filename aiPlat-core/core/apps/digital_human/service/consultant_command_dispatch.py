"""小朱命令薄 dispatch：解析 command_id → 鉴权/租户/频控 → handler → 审计回执。

核心禁止业务分支与 import 具体 bridge/genome 模块；只依赖 registry 与 handler 入口字符串。
"""

from __future__ import annotations

import importlib
import json
import logging
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("aiplat.digital_human.consultant_command_dispatch")

_ELEVATED_PERMS = frozenset(
    {
        "evolution:propose_elevated",
        "evolution:decide",
        "evolution:apply",
        "evolution:rollback",
    }
)
_DECIDE_LIKE = frozenset(
    {"evolution:decide", "evolution:apply", "evolution:rollback", "evolution:propose_elevated"}
)


@dataclass
class DispatchContext:
    """单次 dispatch 身份与载荷。"""

    actor_id: str = ""
    # 空串：由 dispatch 入口归一为 DomainRouter.default_tenant()（禁止字面量 "default"）
    tenant_id: str = ""
    scopes: List[str] = field(default_factory=list)
    session_id: str = ""
    text: str = ""
    params: Dict[str, Any] = field(default_factory=dict)
    idempotency_key: str = ""


def _registry_paths() -> List[Path]:
    """命令表候选路径：home 覆盖 → core/workspace_seeds。

    本文件在 core/apps/digital_human/service/；parents[3]=core。
    """
    try:
        from core.utils.paths import get_aiplat_home

        home = Path(get_aiplat_home()) / "digital_human" / "consultant_commands.yaml"
    except Exception:
        home = Path.home() / ".aiplat" / "digital_human" / "consultant_commands.yaml"
    here = Path(__file__).resolve()
    # core/apps/digital_human/service → parents[3]=core
    seed = (
        here.parents[3]
        / "workspace_seeds"
        / "digital_human"
        / "consultant_commands.yaml"
    )
    # parents[4]=aiPlat-core
    seed2 = (
        here.parents[4]
        / "core"
        / "workspace_seeds"
        / "digital_human"
        / "consultant_commands.yaml"
    )
    return [home, seed, seed2]


_cached_cmds: Optional[List[Dict[str, Any]]] = None


def load_commands(*, force: bool = False) -> List[Dict[str, Any]]:
    """加载命令注册表（home 覆盖种子）。

    Args:
        force: 强制重读磁盘。
    """
    global _cached_cmds
    if _cached_cmds is not None and not force:
        return _cached_cmds
    data: Dict[str, Any] = {}
    for p in _registry_paths():
        if not p.is_file():
            continue
        try:
            import yaml

            raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
            if isinstance(raw, dict) and raw.get("commands"):
                data = raw
                break
        except Exception:
            logger.debug("load consultant_commands failed path=%s", p, exc_info=True)
    cmds = list(data.get("commands") or []) if isinstance(data, dict) else []
    _cached_cmds = cmds
    return cmds


def normalize_utterance(text: str) -> str:
    """去空白标点便于口令匹配。

    Args:
        text: 原话。
    """
    return re.sub(r"[\s\u3000、，,。.!！？?\-—–]+", "", (text or "").strip())


def resolve_command_id(text: str) -> Optional[str]:
    """口令 → command_id；命中关键字或口述批准解析。

    Args:
        text: 用户原话。
    """
    t = (text or "").strip()
    if not t:
        return None
    t_cmd = normalize_utterance(t)
    for cmd in load_commands():
        if not cmd.get("enabled", True):
            continue
        cid = str(cmd.get("id") or "")
        if str(cmd.get("match_utterance") or "") == "evolution_decide":
            if re.match(r"^(批准|同意|通过|拒绝|驳回)", t):
                return cid
            continue
        keys = cmd.get("match_keywords") or []
        for k in keys:
            ks = str(k)
            if ks and (ks in t or ks in t_cmd):
                return cid
    return None


def _has_permission(ctx: DispatchContext, permission: str) -> bool:
    if not (ctx.actor_id or "").strip():
        return False
    perm = (permission or "").strip()
    scopes = {str(s).strip() for s in (ctx.scopes or []) if str(s).strip()}
    # 显式 scope 优先
    if perm in scopes or "admin" in scopes or "approver" in scopes:
        return True
    if perm == "evolution:read" or perm == "evolution:propose":
        return True  # 有 actor 即可普通 propose/read
    if perm in _DECIDE_LIKE:
        # v2（默认）：须显式 elevated/decide/apply/rollback scope（或 admin/approver）
        if any(
            s in scopes
            for s in (
                "evolution:decide",
                "evolution:apply",
                "evolution:rollback",
                "evolution:propose_elevated",
            )
        ):
            return True
        import os

        # 仅显式回滚到 v1 时保留「有 actor、scopes 空」双跑软信任（观察期委托壳）
        rev = str(os.environ.get("AIPLAT_XIAOZHU_AGENT_REV") or "v2").strip().lower()
        if rev == "v1" and not scopes:
            return True
        return False
    return False


def _load_handler(spec: str) -> Callable[..., Dict[str, Any]]:
    mod_name, _, attr = (spec or "").partition(":")
    if not mod_name or not attr:
        raise ValueError(f"bad handler spec: {spec}")
    mod = importlib.import_module(mod_name)
    fn = getattr(mod, attr)
    if not callable(fn):
        raise TypeError(f"handler not callable: {spec}")
    return fn


def _audit_append(row: Dict[str, Any]) -> None:
    try:
        from core.utils.paths import get_aiplat_home

        path = Path(get_aiplat_home()) / "digital_human" / "command_audit.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception:
        logger.debug("command audit append failed", exc_info=True)


def _envelope(
    *,
    result_code: str,
    command_id: str,
    ctx: DispatchContext,
    reply: str = "",
    ok: bool = False,
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    out: Dict[str, Any] = {
        "ok": ok,
        "result_code": result_code,
        "command_id": command_id,
        "tenant_id": ctx.tenant_id,
        "actor_id": ctx.actor_id,
        "reply": reply,
        "e5_claimed": False,
        "production_model_changed": False,
        "as_of": now,
        "handled": True,
    }
    if extra:
        out.update(extra)
    return out


def dispatch(
    command_id: str,
    ctx: DispatchContext,
) -> Dict[str, Any]:
    """执行已解析的 command_id（薄壳）。

    Args:
        command_id: 注册表中的命令 id。
        ctx: 身份与参数。
    """
    cid = (command_id or "").strip()
    # K50：签名默认空；运行时才落到 DomainRouter SSOT，避免字面量 "default"
    from core.harness.knowledge.domain_router import DomainRouter

    if not (ctx.tenant_id or "").strip():
        ctx.tenant_id = DomainRouter.default_tenant()

    cmds = {str(c.get("id")): c for c in load_commands()}
    spec = cmds.get(cid)
    if not spec:
        return _envelope(result_code="not_found", command_id=cid, ctx=ctx, reply="未知命令。")
    if not spec.get("enabled", True):
        return _envelope(result_code="disabled", command_id=cid, ctx=ctx, reply="该命令已停用。")

    perm = str(spec.get("permission") or "")
    if not (ctx.actor_id or "").strip():
        return _envelope(
            result_code="denied",
            command_id=cid,
            ctx=ctx,
            reply="未登录，无法执行进化相关命令。",
        )
    if not _has_permission(ctx, perm):
        return _envelope(
            result_code="denied",
            command_id=cid,
            ctx=ctx,
            reply="当前身份无权执行该命令。",
        )

    limit = int(spec.get("rate_limit_per_hour") or 0)
    if limit > 0:
        from core.apps.digital_human.service.consultant_command_rate_limit import (
            check_and_record,
        )

        rl = check_and_record(
            tenant_id=ctx.tenant_id,
            command_id=cid,
            limit_per_hour=limit,
            idempotency_key=ctx.idempotency_key,
        )
        if not rl.get("allowed"):
            return _envelope(
                result_code="denied",
                command_id=cid,
                ctx=ctx,
                reply="操作过于频繁，请稍后再试。",
                extra={"rate_limit": rl},
            )

    handler_spec = str(spec.get("handler") or "")
    try:
        handler = _load_handler(handler_spec)
    except Exception as e:
        logger.exception("load handler failed %s", handler_spec)
        return _envelope(
            result_code="error",
            command_id=cid,
            ctx=ctx,
            reply=f"命令处理器不可用：{e}",
        )

    try:
        raw = handler(ctx) or {}
    except Exception as e:
        logger.exception("handler failed command_id=%s", cid)
        _audit_append(
            {
                "ts": time.time(),
                "command_id": cid,
                "tenant_id": ctx.tenant_id,
                "actor_id": ctx.actor_id,
                "result_code": "error",
                "error": str(e)[:200],
            }
        )
        return _envelope(
            result_code="error",
            command_id=cid,
            ctx=ctx,
            reply=f"命令执行失败：{e}",
        )

    result_code = str(raw.get("result_code") or ("ok" if raw.get("ok") else "error"))
    out = _envelope(
        result_code=result_code,
        command_id=cid,
        ctx=ctx,
        reply=str(raw.get("reply") or ""),
        ok=bool(raw.get("ok")),
        extra={k: v for k, v in raw.items() if k not in ("reply",)},
    )
    # 诚实锁强制
    out["e5_claimed"] = False
    out["production_model_changed"] = False
    _audit_append(
        {
            "ts": time.time(),
            "command_id": cid,
            "tenant_id": ctx.tenant_id,
            "actor_id": ctx.actor_id,
            "proposal_id": out.get("proposal_id") or "",
            "result_code": result_code,
            "reason": (ctx.params or {}).get("reason") or "",
        }
    )
    return out


def try_dispatch_utterance(text: str, ctx: DispatchContext) -> Optional[Dict[str, Any]]:
    """口令命中则 dispatch，否则 None（交给 Agent / 其它路径）。

    Args:
        text: 用户原话。
        ctx: 身份上下文（text 会写入 ctx）。
    """
    ctx.text = text or ctx.text
    cid = resolve_command_id(text)
    if not cid:
        return None
    return dispatch(cid, ctx)
