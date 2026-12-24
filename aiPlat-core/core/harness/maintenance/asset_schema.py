"""资产 schema_ok 核心（P2）：create 与工厂 conformance 共用同一实现。

职责：按 ``asset_schema_contract.yaml`` 校验 AGENT.md / SKILL.md 文本。
非目标：不替代 COMPAT tier；manifest/multi_agent 门禁仍在 platform generated_conformance。
"""
from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

logger = logging.getLogger(__name__)

_CONTRACT_PATH = Path(__file__).resolve().parent / "asset_schema_contract.yaml"
_KINDS = frozenset({"skill", "agent"})

FAIL_SCHEMA = "schema_fail"

_KNOWN_ARCHITECTURE_PROFILES = frozenset(
    {"oneshot", "react_tools", "plan_execute", "reflect_loop"}
)
_AGENT_TYPE_ALLOWED_PROFILES: Dict[str, frozenset] = {
    "conversational": frozenset({"oneshot"}),
    "react": frozenset({"react_tools", "plan_execute", "reflect_loop"}),
    "rag": frozenset({"react_tools", "oneshot"}),
    "plan": frozenset({"plan_execute"}),
    "reflection": frozenset({"reflect_loop"}),
    "tool": frozenset({"react_tools"}),
    "tool-using": frozenset({"react_tools"}),
}


@lru_cache(maxsize=4)
def load_asset_schema_contract(path: Optional[str] = None) -> Dict[str, Any]:
    """加载 schema 契约 YAML（默认同目录 asset_schema_contract.yaml）。

    Args:
        path: 可选覆盖路径。
    """
    p = Path(path) if path else _CONTRACT_PATH
    try:
        import yaml

        data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except Exception:
        logger.warning("load_asset_schema_contract failed path=%s", p, exc_info=True)
        return {"error": "load_failed", "path": str(p)}
    if not isinstance(data, dict):
        return {"error": "not_mapping", "path": str(p)}
    data = dict(data)
    data["_path"] = str(p)
    return data


def _body_line_count(text: str) -> int:
    if not text.startswith("---"):
        return len(text.split("\n"))
    parts = text.split("---", 2)
    if len(parts) < 3:
        return 0
    body = parts[2].strip("\n")
    return len(body.split("\n")) if body else 0


def _parse_frontmatter(text: str) -> Dict[str, Any]:
    if not text.startswith("---"):
        return {}
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}
    try:
        import yaml

        data = yaml.safe_load(parts[1])
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _check_architecture_profile_intent(fm: Dict[str, Any]) -> List[str]:
    raw = fm.get("architecture_profile")
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return []
    profile = str(raw).strip().lower()
    out: List[str] = []
    if profile not in _KNOWN_ARCHITECTURE_PROFILES:
        out.append(
            f"architecture_profile: 未知值 {raw!r}，"
            f"允许 {sorted(_KNOWN_ARCHITECTURE_PROFILES)}"
        )
        return out
    agent_type = str(fm.get("agent_type") or "").strip().lower()
    if not agent_type:
        return out
    allowed = _AGENT_TYPE_ALLOWED_PROFILES.get(agent_type)
    if allowed is None:
        return out
    if profile not in allowed:
        out.append(
            f"architecture_profile: {profile!r} 与 agent_type={agent_type!r} 不匹配"
            f"（该类型允许 {sorted(allowed)}）"
        )
    return out


def validate_asset_text(
    text: str,
    kind: str,
    *,
    contract: Optional[Dict[str, Any]] = None,
) -> List[str]:
    """校验 AGENT.md / SKILL.md 文本，返回违规列表（空 = schema_ok）。

    Args:
        text: 文件全文。
        kind: ``skill`` | ``agent``。
        contract: 可选契约覆盖；默认 ``asset_schema_contract.yaml``。
    """
    k = str(kind or "").strip().lower()
    if k not in _KINDS:
        return [f"unknown_kind: {kind!r} (expected skill|agent)"]
    c = contract if isinstance(contract, dict) else load_asset_schema_contract()
    if c.get("error"):
        return [f"contract_load_failed: {c.get('error')}"]
    rules = c.get(k) or {}
    if not isinstance(rules, dict):
        return [f"contract[{k!r}] not a mapping"]

    violations: List[str] = []
    text = text or ""
    first_line = text.split("\n", 1)[0]

    expected_first = rules.get("first_line_must_be")
    if expected_first is not None and first_line != expected_first:
        violations.append(
            f"first_line_must_be: 期望首行为 {expected_first!r}，实际 {first_line!r}"
            "（```markdown/```yaml/空行 残留会导致 frontmatter 解析失败）"
        )

    for ordered in rules.get("must_contain_in_order") or []:
        pos = 0
        for token in ordered:
            idx = text.find(token, pos)
            if idx < 0:
                violations.append(f"must_contain_in_order: 找不到 {token!r}（在 {ordered!r} 顺序中）")
                break
            pos = idx + len(token)

    for token in rules.get("must_contain") or []:
        if token not in text:
            violations.append(f"must_contain: 缺少 {token!r}（生成物未声明必要治理字段）")

    for token in rules.get("must_not_contain") or []:
        if token in text:
            violations.append(f"must_not_contain: 含禁止内容 {token!r}")

    fm = _parse_frontmatter(text)
    for field, reqs in (rules.get("per_field_must_contain") or {}).items():
        val = fm.get(field)
        reqs_list = [reqs] if isinstance(reqs, str) else list(reqs or [])
        if val is None:
            violations.append(f"per_field_must_contain[{field}]: frontmatter 缺字段 {field!r}")
        else:
            val_str = str(val)
            for req in reqs_list:
                if req not in val_str:
                    violations.append(f"per_field_must_contain[{field}]: 值缺少 {req!r}")

    max_body = rules.get("body_max_lines")
    if max_body is not None:
        body_lines = _body_line_count(text)
        if body_lines > int(max_body):
            violations.append(
                f"body_max_lines: 正文 {body_lines} 行超过预算 {max_body} 行"
                "（上下文预算——知识应拆分到独立文件，而非堆进单个 SKILL.md）"
            )

    if rules.get("triggers_in_description"):
        _desc = fm.get("description")
        _triggers = fm.get("triggers")
        if not isinstance(_desc, str) or not _desc.strip():
            violations.append("triggers_in_description: frontmatter 缺 description（字符串）")
        elif not isinstance(_triggers, list) or not _triggers:
            violations.append("triggers_in_description: frontmatter 缺 triggers（列表）")
        else:
            for _t in _triggers:
                if not isinstance(_t, str) or _t not in _desc:
                    violations.append(
                        f"triggers_in_description: 触发短语 {_t!r} 未出现在 description 中"
                        "（路由命中一致性——用户说触发短语应能命中 description）"
                    )

    if k == "agent":
        violations.extend(_check_architecture_profile_intent(fm))

    return violations


def validate_asset_file(
    path: Union[str, Path],
    kind: str,
    *,
    contract: Optional[Dict[str, Any]] = None,
) -> List[str]:
    """校验磁盘上的 AGENT.md / SKILL.md。

    Args:
        path: 文件路径。
        kind: skill|agent。
        contract: 可选契约。
    """
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8")
    except OSError as e:
        return [f"file unreadable: {e}"]
    return validate_asset_text(text, kind, contract=contract)


def schema_ok(
    kind: str,
    *,
    text: Optional[str] = None,
    path: Optional[Union[str, Path]] = None,
    contract: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """统一 schema_ok 入口（create / conformance / admit 共用）。

    Args:
        kind: skill|agent（其它 kind 视为不适用，ok=True）。
        text: 文件全文；与 path 二选一。
        path: 文件或资产目录（自动找 SKILL.md / AGENT.md）。
        contract: 可选契约覆盖。

    Returns:
        ``{ok, kind, violations, fail_code, schema_ok}``。
    """
    k = str(kind or "").strip().lower()
    if k not in _KINDS:
        return {
            "ok": True,
            "kind": k,
            "violations": [],
            "fail_code": None,
            "schema_ok": True,
            "skipped": True,
            "reason": "kind_not_schema_gated",
        }
    body = text
    if body is None and path is not None:
        p = Path(path)
        if p.is_dir():
            cand = p / ("SKILL.md" if k == "skill" else "AGENT.md")
            p = cand if cand.is_file() else p
        # 生产路径：磁盘校验走 validate_asset_file（接线 + 与 text 路径一致）
        violations = validate_asset_file(p, k, contract=contract)
        ok = not violations
        return {
            "ok": ok,
            "kind": k,
            "violations": violations,
            "fail_code": FAIL_SCHEMA if violations else None,
            "schema_ok": ok,
        }
    if body is None:
        return {
            "ok": False,
            "kind": k,
            "violations": ["schema_ok requires text or path"],
            "fail_code": FAIL_SCHEMA,
            "schema_ok": False,
        }
    violations = validate_asset_text(body, k, contract=contract)
    ok = len(violations) == 0
    return {
        "ok": ok,
        "kind": k,
        "violations": violations,
        "fail_code": None if ok else FAIL_SCHEMA,
        "schema_ok": ok,
    }
