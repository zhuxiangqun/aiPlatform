"""读取 asset_boundary_rules.yaml（P0 最小集；P1 三处消费：Hint / BOM / admit）。"""
from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

_RULES_PATH = Path(__file__).resolve().parent / "asset_boundary_rules.yaml"

_KIND_TITLES = {
    "agent": "Agent = 数字员工（编排层）",
    "skill": "Skill = 可复用流程/能力模块",
    "tool": "Tool = 原子外部能力",
    "mcp": "MCP = 外部服务协议接入",
    "team": "Team = Agent 流水线组装",
}


@lru_cache(maxsize=1)
def load_asset_boundary_rules(*, path: str | None = None) -> Dict[str, Any]:
    """加载边界规则 YAML。

    Args:
        path: 可选覆盖路径；默认同目录 asset_boundary_rules.yaml。
    """
    p = Path(path) if path else _RULES_PATH
    try:
        import yaml

        raw = yaml.safe_load(p.read_text(encoding="utf-8"))
    except Exception:
        logger.warning("load_asset_boundary_rules failed path=%s", p, exc_info=True)
        return {"version": 0, "rules": [], "error": "load_failed", "path": str(p)}
    if not isinstance(raw, dict):
        return {"version": 0, "rules": [], "error": "not_mapping", "path": str(p)}
    rules = raw.get("rules") if isinstance(raw.get("rules"), list) else []
    cleaned: List[Dict[str, Any]] = []
    for r in rules:
        if isinstance(r, dict) and r.get("id") and r.get("expect_kind") and r.get("fail_code"):
            cleaned.append(dict(r))
    out: Dict[str, Any] = {
        "version": raw.get("version", 1),
        "rules": cleaned,
        "path": str(p),
    }
    # 开 BOM 基数策略（非 signals 规则）；供 validate_bom_agent_cardinality 读取
    card = raw.get("cardinality")
    if isinstance(card, dict):
        out["cardinality"] = dict(card)
    # 工厂 Skill 策略（invent lifecycle / role remap）；sanitize 只读此处 + Path0 roles
    fsp = raw.get("factory_skill_policy")
    if isinstance(fsp, dict):
        out["factory_skill_policy"] = dict(fsp)
    # 测真 role 推断信号（英文字段/modalities；禁止题干产品中文）
    ttrs = raw.get("true_test_role_signals")
    if isinstance(ttrs, dict):
        out["true_test_role_signals"] = dict(ttrs)
    teg = raw.get("true_test_enrich_gates")
    if isinstance(teg, dict):
        out["true_test_enrich_gates"] = dict(teg)
    mfp = raw.get("media_pack_field_policy")
    if isinstance(mfp, dict):
        out["media_pack_field_policy"] = dict(mfp)
    # 媒体测真口语针 / fixture（pack 开时由 get_true_test_enrich_gates 并入）
    mtt = raw.get("media_pack_true_test")
    if isinstance(mtt, dict):
        out["media_pack_true_test"] = dict(mtt)
    return out


def _clean_role_signal_table(raw: Any) -> Dict[str, Dict[str, List[str]]]:
    """规范化 role → 信号字段表。

    Args:
        raw: YAML 映射；非 dict 时返回空。
    """
    if not isinstance(raw, dict):
        return {}
    out: Dict[str, Dict[str, List[str]]] = {}
    for role, spec in raw.items():
        r = str(role or "").strip().lower()
        if not r or not isinstance(spec, dict):
            continue
        cleaned: Dict[str, List[str]] = {}
        for key in (
            "modalities",
            "assert_needles",
            "assert_fields",
            "actions",
            "status_values",
            "blob_tokens",
        ):
            val = spec.get(key)
            if not isinstance(val, list):
                continue
            cleaned[key] = [str(x).strip().lower() for x in val if str(x).strip()]
        if cleaned:
            out[r] = cleaned
    return out


def get_true_test_role_signals() -> Dict[str, Dict[str, List[str]]]:
    """测真用例 → Path0 role 的结构化信号表（配置驱动）。

    媒体 Path0 role（vision/speech/…）仅在 ``media_pack_enabled`` 时从
    ``media_pack_true_test.role_signals`` 并入。

    Returns:
        ``{role: {modalities|assert_needles|assert_fields|actions|status_values|blob_tokens: [...]}}``。
    """
    packed = load_asset_boundary_rules()
    out = _clean_role_signal_table(
        packed.get("true_test_role_signals") if isinstance(packed, dict) else None
    )
    try:
        from core.apps.multimodal.media_pack_api import media_pack_enabled

        if media_pack_enabled():
            mtt = packed.get("media_pack_true_test") if isinstance(packed, dict) else None
            if isinstance(mtt, dict):
                out.update(_clean_role_signal_table(mtt.get("role_signals")))
    except Exception:
        pass  # noqa: cleanup-best-effort
    return out


def get_true_test_enrich_gates() -> Dict[str, Any]:
    """测真 enrich 平台门信号 + 通用 fixture 别名（配置驱动）。

    Returns:
        ``{ssrf_tokens|file_ext_tokens|…: [...], fixture_aliases, ac_ref_by_role, …}``。
    """
    packed = load_asset_boundary_rules()
    raw = packed.get("true_test_enrich_gates") if isinstance(packed, dict) else None
    if not isinstance(raw, dict):
        return {}
    out: Dict[str, Any] = {}
    for key in (
        "ssrf_tokens",
        "file_ext_tokens",
        "file_size_tokens",
        "page_smoke_tokens",
        "skip_tokens",
        "security_sla_tokens",
    ):
        val = raw.get(key)
        if isinstance(val, list):
            out[key] = [str(x).strip().lower() for x in val if str(x).strip()]
    aliases = raw.get("fixture_aliases")
    if isinstance(aliases, dict):
        out["fixture_aliases"] = {
            str(k).strip().lower(): str(v).strip()
            for k, v in aliases.items()
            if str(k).strip() and str(v).strip()
        }
    acr = raw.get("ac_ref_by_role")
    if isinstance(acr, dict):
        out["ac_ref_by_role"] = {
            str(k).strip().lower(): str(v).strip()
            for k, v in acr.items()
            if str(k).strip() and str(v).strip()
        }
    rew = raw.get("assert_text_rewrites")
    if isinstance(rew, dict):
        out["assert_text_rewrites"] = {
            str(k): str(v)
            for k, v in rew.items()
            if str(k).strip() and str(v).strip()
        }
    # 媒体垂直表：仅 pack 开启时并入（role ac_ref / skip / 口语针 / fixture / interval）
    try:
        from core.apps.multimodal.media_pack_api import media_pack_enabled

        if media_pack_enabled():
            mtt = packed.get("media_pack_true_test") if isinstance(packed, dict) else None
            if isinstance(mtt, dict):
                mrew = mtt.get("assert_text_rewrites")
                if isinstance(mrew, dict):
                    base = dict(out.get("assert_text_rewrites") or {})
                    base.update(
                        {
                            str(k): str(v)
                            for k, v in mrew.items()
                            if str(k).strip() and str(v).strip()
                        }
                    )
                    out["assert_text_rewrites"] = base
                maliases = mtt.get("fixture_aliases")
                if isinstance(maliases, dict):
                    base_a = dict(out.get("fixture_aliases") or {})
                    base_a.update(
                        {
                            str(k).strip().lower(): str(v).strip()
                            for k, v in maliases.items()
                            if str(k).strip() and str(v).strip()
                        }
                    )
                    out["fixture_aliases"] = base_a
                macr = mtt.get("ac_ref_by_role")
                if isinstance(macr, dict):
                    base_ac = dict(out.get("ac_ref_by_role") or {})
                    base_ac.update(
                        {
                            str(k).strip().lower(): str(v).strip()
                            for k, v in macr.items()
                            if str(k).strip() and str(v).strip()
                        }
                    )
                    out["ac_ref_by_role"] = base_ac
                mskip = mtt.get("skip_tokens")
                if isinstance(mskip, list):
                    base_sk = list(out.get("skip_tokens") or [])
                    for tok in mskip:
                        t = str(tok).strip().lower()
                        if t and t not in base_sk:
                            base_sk.append(t)
                    out["skip_tokens"] = base_sk
                mext = mtt.get("file_ext_tokens")
                if isinstance(mext, list):
                    base_ex = list(out.get("file_ext_tokens") or [])
                    for tok in mext:
                        t = str(tok).strip().lower()
                        if t and t not in base_ex:
                            base_ex.append(t)
                    out["file_ext_tokens"] = base_ex
                # vision 抽帧 interval：仅 pack 表；禁平台 enrich 硬兜底
                mit = mtt.get("interval_tokens")
                if isinstance(mit, list):
                    out["interval_tokens"] = [
                        str(x).strip().lower() for x in mit if str(x).strip()
                    ]
                mdis = mtt.get("default_interval_sec")
                if isinstance(mdis, (int, float, str)):
                    try:
                        out["default_interval_sec"] = int(mdis)
                    except (TypeError, ValueError):
                        pass  # noqa: cleanup-best-effort
    except Exception:
        pass  # noqa: cleanup-best-effort
    return out


def get_media_pack_field_policy() -> Dict[str, Any]:
    """媒体 pack 字段别名 / 归属 role（YAML ``media_pack_field_policy``）。

    Returns:
        ``{agent_field_aliases, sop_input_key_aliases, field_owner_roles}``；
        ``field_owner_roles`` 值为 role 名元组列表的 dict。
        pack 关闭时返回空表（禁止垂直别名泄漏到通用工厂路径）。
    """
    empty = {
        "agent_field_aliases": {},
        "sop_input_key_aliases": {},
        "field_owner_roles": {},
    }
    try:
        from core.apps.multimodal.media_pack_api import media_pack_enabled

        if not media_pack_enabled():
            return empty
    except Exception:
        return empty
    packed = load_asset_boundary_rules()
    raw = packed.get("media_pack_field_policy") if isinstance(packed, dict) else None
    if not isinstance(raw, dict):
        return empty

    def _str_map(key: str) -> Dict[str, str]:
        val = raw.get(key)
        if not isinstance(val, dict):
            return {}
        return {
            str(k).strip(): str(v).strip()
            for k, v in val.items()
            if str(k).strip() and str(v).strip()
        }

    owners_raw = raw.get("field_owner_roles")
    owners: Dict[str, List[str]] = {}
    if isinstance(owners_raw, dict):
        for k, v in owners_raw.items():
            fk = str(k).strip()
            if not fk:
                continue
            if isinstance(v, (list, tuple)):
                roles = [str(x).strip() for x in v if str(x).strip()]
            else:
                roles = [str(v).strip()] if str(v).strip() else []
            if roles:
                owners[fk] = roles
    return {
        "agent_field_aliases": _str_map("agent_field_aliases"),
        "sop_input_key_aliases": _str_map("sop_input_key_aliases"),
        "field_owner_roles": owners,
    }


def get_factory_skill_policy() -> Dict[str, Any]:
    """返回 ``factory_skill_policy``（缺省安全空结构）。

    Returns:
        含 invent_lifecycle_drop / prefixes / role 键的 dict（list 已规范化）。
    """
    packed = load_asset_boundary_rules()
    raw = packed.get("factory_skill_policy") if isinstance(packed, dict) else None
    if not isinstance(raw, dict):
        raw = {}

    def _str_list(key: str) -> List[str]:
        val = raw.get(key)
        if not isinstance(val, list):
            return []
        return [str(x).strip() for x in val if str(x).strip()]

    return {
        "invent_lifecycle_drop": _str_list("invent_lifecycle_drop"),
        "invent_lifecycle_name_prefixes": [
            str(x).strip().lower()
            for x in _str_list("invent_lifecycle_name_prefixes")
        ],
        "drop_invent_prefix_when_role_present": str(
            raw.get("drop_invent_prefix_when_role_present") or "aggregator"
        ).strip(),
        "remap_invent_lifecycle_to_role": str(
            raw.get("remap_invent_lifecycle_to_role") or "aggregator"
        ).strip(),
        "skill_as_agent_role_preferred": _str_list("skill_as_agent_role_preferred"),
        # 为什么：名单在 media_pack_true_test；pack 关则空，禁垂直实名泄漏
        "path0_internal_tool_creates": _path0_internal_tool_creates(packed),
    }


def _media_pack_on() -> bool:
    """媒体垂直 pack 是否开启（缺模块时 False）。

    Returns:
        ``media_pack_enabled()``；导入失败则 False。
    """
    try:
        from core.apps.multimodal.media_pack_api import media_pack_enabled

        return bool(media_pack_enabled())
    except Exception:
        return False


def _path0_internal_tool_creates(packed: Dict[str, Any]) -> List[str]:
    """从 ``media_pack_true_test`` 读取 Path0 内部 helper 名（pack 关则空）。

    Args:
        packed: ``load_asset_boundary_rules()`` 结果。

    Returns:
        小写 skill/tool 名列表。
    """
    if not _media_pack_on():
        return []
    mtt = packed.get("media_pack_true_test") if isinstance(packed, dict) else None
    if not isinstance(mtt, dict):
        return []
    val = mtt.get("path0_internal_tool_creates")
    if not isinstance(val, list):
        return []
    return [str(x).strip().lower() for x in val if str(x).strip()]


def platform_media_skills_for_role(role: str) -> set:
    """Path0 catalog 中带指定 role 的 canonical + 指向它们的 alias 名集合。

    Args:
        role: 如 ``aggregator`` / ``ingress``；空则返回空集。
    """
    r = str(role or "").strip().lower()
    if not r:
        return set()
    try:
        from core.apps.multimodal.media_pack_api import (
            list_platform_media_skill_names,
        )

        cat = list_platform_media_skill_names()
    except Exception:
        logger.debug("platform media catalog unavailable for role=%s", r, exc_info=True)
        return set()
    roles_map = cat.get("roles") if isinstance(cat.get("roles"), dict) else {}
    canons = {
        str(name).strip()
        for name, rs in roles_map.items()
        if str(name).strip()
        and r in {str(x).strip().lower() for x in (rs or [])}
    }
    if not canons:
        # 兼容旧 catalog：default_by_role 仅给默认项
        defaults = cat.get("default_by_role") if isinstance(cat.get("default_by_role"), dict) else {}
        d = str(defaults.get(r) or "").strip()
        if d:
            canons.add(d)
    out = set(canons)
    aliases = cat.get("aliases") if isinstance(cat.get("aliases"), dict) else {}
    for alias, canon in aliases.items():
        if str(canon).strip() in canons:
            a = str(alias).strip()
            if a:
                out.add(a)
    return out


def default_platform_skill_for_role(role: str) -> Optional[str]:
    """Path0 ``default_by_role[role]``；无则取该 role 下字典序首个 canonical。

    Args:
        role: 角色名（如 aggregator）。
    """
    r = str(role or "").strip().lower()
    if not r:
        return None
    try:
        from core.apps.multimodal.media_pack_api import (
            list_platform_media_skill_names,
        )

        cat = list_platform_media_skill_names()
    except Exception:
        logger.debug("default skill for role unavailable role=%s", r, exc_info=True)
        return None
    defaults = cat.get("default_by_role") if isinstance(cat.get("default_by_role"), dict) else {}
    d = str(defaults.get(r) or "").strip()
    if d:
        return d
    names = sorted(platform_media_skills_for_role(r))
    # 优先 canonical（无 alias 噪声）
    canonical = {
        str(x).strip()
        for x in (cat.get("canonical") or [])
        if str(x).strip()
    }
    for n in names:
        if n in canonical:
            return n
    return names[0] if names else None


def is_invent_lifecycle_skill_name(
    name: str, *, bom_skill_names: Optional[set] = None
) -> bool:
    """是否发明型 lifecycle skill（YAML denylist / prefix + Path0 role 门闩）。

    Args:
        name: skill 名。
        bom_skill_names: 当前 BOM 已有 skill 名；用于「已有 aggregator 则丢 prefix」。
    """
    sn = str(name or "").strip()
    sn_l = sn.lower()
    if not sn_l:
        return False
    pol = get_factory_skill_policy()
    drop = {str(x).strip().lower() for x in (pol.get("invent_lifecycle_drop") or [])}
    if sn_l in drop:
        return True
    prefixes = list(pol.get("invent_lifecycle_name_prefixes") or [])
    if not prefixes:
        return False
    role = str(pol.get("drop_invent_prefix_when_role_present") or "").strip()
    if not role:
        return any(sn_l.startswith(p) for p in prefixes if p)
    # 仅当 BOM（或全集）已含该 role 的 Path0 skill 时，prefix invent 才丢
    role_names = {x.lower() for x in platform_media_skills_for_role(role)}
    present = bom_skill_names or set()
    present_l = {str(x).strip().lower() for x in present if str(x).strip()}
    if present_l & role_names:
        return any(sn_l.startswith(p) for p in prefixes if p)
    return False


def remap_target_for_invent_lifecycle() -> Optional[str]:
    """invent lifecycle 尚无聚合项时的 remap 目标（Path0 default_by_role）。"""
    pol = get_factory_skill_policy()
    role = str(pol.get("remap_invent_lifecycle_to_role") or "aggregator").strip()
    return default_platform_skill_for_role(role)


def list_boundary_fail_codes() -> List[str]:
    """返回规则中声明的 fail_code 列表。

    Returns:
        去重后的 fail_code。
    """
    data = load_asset_boundary_rules()
    codes: List[str] = []
    seen: set[str] = set()
    for r in data.get("rules") or []:
        c = str(r.get("fail_code") or "").strip()
        if c and c not in seen:
            seen.add(c)
            codes.append(c)
    return codes


def hints_for_kind(kind: str, *, text: str = "") -> List[str]:
    """按 kind + 可选描述从 YAML 规则生成 UX 提示（Hint 消费方）。

    Args:
        kind: agent|skill|tool|mcp|team。
        text: 可选描述；命中 signals 时优先返回对应规则 note。
    """
    k = str(kind or "").strip().lower()
    blob = str(text or "")
    out: List[str] = []
    data = load_asset_boundary_rules()
    for rule in data.get("rules") or []:
        if not isinstance(rule, dict):
            continue
        expect = str(rule.get("expect_kind") or "").strip().lower()
        note = str(rule.get("note") or "").strip()
        if not note:
            continue
        signals = rule.get("signals_any") if isinstance(rule.get("signals_any"), list) else []
        hit = bool(blob) and any(str(s) in blob for s in signals)
        if expect == k:
            if hit or not blob:
                out.append(note)
        elif hit and expect and expect != k:
            # 描述像另一类资产 → 提醒改 kind
            anti = str(rule.get("anti_kind") or "")
            if not anti or anti == k:
                out.append(f"描述更像 {expect}：{note}")
    # 去重保序
    seen: set[str] = set()
    uniq: List[str] = []
    for h in out:
        if h not in seen:
            seen.add(h)
            uniq.append(h)
    return uniq[:4]


def static_copy_for_kind(kind: str) -> Dict[str, Any]:
    """AssetBoundaryHint 静态文案：title + 来自 YAML 的 bullets。

    Args:
        kind: 资产 kind。
    """
    k = str(kind or "").strip().lower()
    bullets = hints_for_kind(k)
    if not bullets:
        bullets = [f"边界规则见 asset_boundary_rules.yaml（kind={k or 'unknown'}）"]
    return {
        "kind": k,
        "title": _KIND_TITLES.get(k, k),
        "bullets": bullets,
        "source": "asset_boundary_rules.yaml",
    }
