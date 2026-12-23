"""应用工厂生成物契约校验器（Generated-Artifact Conformance, 2026-08-26）。

借鉴 skill-based-architecture 的 conformance 模式：应用工厂（agent 模式）生成的
AGENT.md / SKILL.md 在注册到工作区前，必须通过本校验器 —— 生成物不是"LLM 碰运气"，
而是可机器验收的契约。

契约文件：generated_conformance.yaml
挂点：builder_project_service.py 注册循环（AGENT.md/SKILL.md 复制前校验，不通过则跳过注册）。

契约类型（见 generated_conformance.yaml）：
  first_line_must_be    — 首行必须等于（防 ```markdown / 空行 残留导致 frontmatter 解析失败）
  must_contain          — 必须包含子串（治理字段存在性）
  must_not_contain      — 禁止包含子串
  must_contain_in_order — 必须按顺序出现的一组子串
  per_field_must_contain— 对 frontmatter 某字段的值必须包含子串（如 input_schema 值含 "type:"）

用法：
    from builder.generated_conformance import validate_text, validate_file, validate_manifest
    violations = validate_text(skill_md_text, kind="skill")   # → list[str]，空=通过
    violations = validate_file("/path/SKILL.md", kind="skill")
    violations = validate_manifest(manifest_dict)             # mode/routing/multi 门禁
"""
from __future__ import annotations
from core.utils.paths import get_aiplat_home, get_aiplat_data_dir

import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import yaml

# P2：文本 schema 真源在 core asset_schema；本模块薄委托 + 保留 manifest/handler/拒绝登记。
_LEGACY_CONTRACT_PATH = Path(__file__).resolve().parent / "generated_conformance.yaml"
_KINDS = ("skill", "agent")

_contract_cache: Optional[Dict[str, Any]] = None

_ALLOWED_MODES = frozenset({"single", "multi_agent"})


def load_contract(path: Optional[str] = None) -> Dict[str, Any]:
    """加载契约（默认 core ``asset_schema_contract.yaml``；可覆盖）。

    Args:
        path: 路径。
    """
    global _contract_cache
    if path:
        p = Path(path)
        with open(p, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        if not isinstance(data, dict):
            raise ValueError(f"contract not a mapping: {p}")
        return data
    try:
        from core.api.core_facade import load_asset_schema_contract

        data = load_asset_schema_contract()
        if isinstance(data, dict) and not data.get("error"):
            _contract_cache = {k: v for k, v in data.items() if not str(k).startswith("_")}
            return _contract_cache
    except Exception:
        logging.getLogger(__name__).debug(
            "load_asset_schema_contract via CoreFacade failed; legacy yaml",
            exc_info=True,
        )
    # 兼容：core 不可用时回退 platform 副本
    if _contract_cache is None:
        with open(_LEGACY_CONTRACT_PATH, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        if not isinstance(data, dict):
            raise ValueError(f"contract not a mapping: {_LEGACY_CONTRACT_PATH}")
        _contract_cache = data
    return _contract_cache


def validate_text(text: str, kind: str, contract: Optional[Dict[str, Any]] = None) -> List[str]:
    """校验生成物文本，返回违规消息列表（空 = 通过）。委托 CoreFacade ``schema_ok``。

    Args:
        text: text 参数。
        kind: kind 参数。
        contract: contract 参数。
    """
    if kind not in _KINDS:
        raise ValueError(f"kind must be one of {_KINDS}, got {kind!r}")
    from core.api.core_facade import validate_asset_text as _core_validate

    return list(_core_validate(text, kind, contract=contract or load_contract()) or [])

def _media_catalog_names() -> frozenset:
    """Platform media HANDLERS names — must stay prompt + Path0 (no generated handler.py)."""
    try:
        from core.api.core_facade import list_platform_media_skill_names

        cat = list_platform_media_skill_names() or {}
        names = set(cat.get("all") or []) | set(cat.get("canonical") or [])
        return frozenset(str(n).strip().lower() for n in names if n)
    except Exception:
        return frozenset(
            {
                "video_downloader",
                "frame_analyzer",
                "subtitle_extractor",
                "speech_analyzer",
                "report_json_export",
            }
        )


def _handler_has_execute(handler_path: Path) -> bool:
    """True if handler.py defines top-level execute (async or sync)."""
    try:
        import ast

        tree = ast.parse(handler_path.read_text(encoding="utf-8"), filename=str(handler_path))
    except (OSError, SyntaxError):
        return False
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "execute":
            return True
    return False


def check_handler_pairing(skill_md_path: str, fm: Optional[Dict[str, Any]] = None) -> List[str]:
    """E2: handler/hybrid requires sibling handler.py; media catalog must stay prompt.

    Args:
        skill_md_path: skill_md_path 参数。
        fm: fm 参数。
    """
    path = Path(skill_md_path)
    if fm is None:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as e:
            return [f"file unreadable: {e}"]
        fm = _parse_frontmatter(text)
    et = str(fm.get("execution_type") or "").strip().lower()
    name = str(fm.get("name") or path.parent.name).strip().lower()
    out: List[str] = []
    media = _media_catalog_names()
    if name in media and et in ("handler", "hybrid", "python_class"):
        out.append(
            f"execution_type: 媒体目录 Skill {name!r} 必须保持 prompt（Path0 平台 handler），"
            f"禁止声明 {et!r} 或自造 handler.py"
        )
        return out
    if et not in ("handler", "hybrid"):
        return out
    handler = path.parent / "handler.py"
    if not handler.is_file():
        out.append(
            f"execution_type={et!r} 但缺少同目录 handler.py"
            f"（E2：声明 handler/hybrid 必须附带可执行 handler.py）"
        )
        return out
    if not _handler_has_execute(handler):
        out.append(
            f"handler.py 缺少顶层 execute()（E2：须 async/sync def execute(params) → dict）"
        )
    return out


def validate_file(path: str, kind: str, contract: Optional[Dict[str, Any]] = None) -> List[str]:
    """校验生成物文件，返回违规消息列表。

    Args:
        path: 路径。
        kind: kind 参数。
        contract: contract 参数。
    """
    try:
        from core.api.core_facade import validate_asset_file as _core_file

        violations = list(
            _core_file(path, kind, contract=contract or load_contract()) or []
        )
    except Exception:
        try:
            with open(path, "r", encoding="utf-8") as f:
                text = f.read()
        except OSError as e:
            return [f"file unreadable: {e}"]
        violations = validate_text(text, kind, contract)
        text_for_fm = text
    else:
        try:
            with open(path, "r", encoding="utf-8") as f:
                text_for_fm = f.read()
        except OSError:
            text_for_fm = ""
    if kind == "skill":
        violations.extend(check_handler_pairing(path, _parse_frontmatter(text_for_fm)))
    return violations


def validate_manifest(data: Union[Dict[str, Any], str, bytes]) -> List[str]:
    """校验 agent_manifest.json（mode / routing / multi 五条 AND 字段）。

    Args:
        data: data 参数。
    """
    violations: List[str] = []
    if isinstance(data, (str, bytes)):
        try:
            data = json.loads(data)
        except Exception as e:
            return [f"manifest_json: 无法解析 JSON: {e}"]
    if not isinstance(data, dict):
        return ["manifest: 根必须为 object"]

    mode = data.get("mode") or "single"
    if mode not in _ALLOWED_MODES:
        violations.append(
            f"manifest.mode: 必须是 'single' 或 'multi_agent'，实际 {mode!r}"
        )

    agents = data.get("agents")
    if not isinstance(agents, list) or not agents:
        violations.append("manifest.agents: 必须为非空列表")
        agent_names: set = set()
        agent_skills: Dict[str, set] = {}
    else:
        agent_names = set()
        agent_skills = {}
        for i, a in enumerate(agents):
            if not isinstance(a, dict):
                violations.append(f"manifest.agents[{i}]: 必须为 object")
                continue
            name = a.get("name")
            if not isinstance(name, str) or not name.strip():
                violations.append(f"manifest.agents[{i}].name: 必填非空字符串")
            else:
                agent_names.add(name)
            skills = a.get("skills") or []
            if not isinstance(skills, list):
                violations.append(f"manifest.agents[{i}].skills: 必须为列表")
                agent_skills[str(name or i)] = set()
            else:
                agent_skills[str(name or i)] = {s for s in skills if isinstance(s, str)}

    routing = data.get("skill_routing")
    if not isinstance(routing, dict) or not routing:
        violations.append("manifest.skill_routing: 必填非空 object（Skill→Agent）")
        routing = {}
    else:
        for sk, ag in routing.items():
            if not isinstance(sk, str) or not sk.strip():
                violations.append("manifest.skill_routing: key 必须为非空 Skill 名")
            if ag not in agent_names:
                violations.append(
                    f"manifest.skill_routing[{sk!r}]: Agent {ag!r} 不在 agents[].name 中"
                )
            elif sk not in agent_skills.get(str(ag), set()):
                # soft consistency: skill should appear on that agent's skills list
                violations.append(
                    f"manifest.skill_routing[{sk!r}]: Skill 未出现在 Agent {ag!r} 的 skills 列表"
                )

    ui = data.get("ui_bindings")
    if not isinstance(ui, dict) or not ui:
        violations.append("manifest.ui_bindings: 必填非空 object（组件→Skill）")
    else:
        for comp, sk in ui.items():
            if sk not in routing:
                violations.append(
                    f"manifest.ui_bindings[{comp!r}]: 值 {sk!r} 必须是 skill_routing 的 key"
                )

    if mode == "multi_agent":
        rationale = data.get("multi_agent_rationale")
        if not isinstance(rationale, str) or len(rationale.strip()) < 16:
            violations.append(
                "manifest.multi_agent_rationale: multi_agent 必填（≥16 字，说明五条 AND）"
            )
        metrics = data.get("success_metrics")
        if not isinstance(metrics, dict):
            violations.append("manifest.success_metrics: multi_agent 必填 object")
        else:
            min_runs = metrics.get("min_runs")
            try:
                min_runs_n = int(min_runs)
            except (TypeError, ValueError):
                min_runs_n = 0
            if min_runs_n < 20:
                violations.append(
                    f"manifest.success_metrics.min_runs: 必须 ≥20，实际 {min_runs!r}"
                )
            rate = metrics.get("target_success_rate")
            try:
                rate_f = float(rate)
            except (TypeError, ValueError):
                rate_f = -1.0
            if not (0.0 < rate_f <= 1.0):
                violations.append(
                    "manifest.success_metrics.target_success_rate: 必须在 (0,1]"
                )
        # 五条 AND — 委托 promotion_gate（避免重复实现；importlib 避开 builder/__init__）
        try:
            import importlib.util as _iu
            _pg_path = Path(__file__).resolve().parent / "promotion_gate.py"
            _spec = _iu.spec_from_file_location("promotion_gate_standalone", _pg_path)
            if _spec is None or _spec.loader is None:
                raise ImportError(f"cannot load {_pg_path}")
            _pg = _iu.module_from_spec(_spec)
            _spec.loader.exec_module(_pg)
            _up = _pg.evaluate_multi_agent_upgrade(data.get("upgrade_criteria"))
            if not _up.get("ok"):
                if _up.get("summary"):
                    violations.append(f"manifest.upgrade_criteria: {_up['summary']}")
                for b in _up.get("blockers") or []:
                    violations.append(f"manifest.upgrade_criteria: {b}")
                for act in (_up.get("next_actions") or [])[:3]:
                    violations.append(f"manifest.upgrade_criteria.next: {act}")
        except Exception as e:
            violations.append(f"manifest.upgrade_criteria: 无法评估五条 AND ({e})")

        if len(agent_names) < 2:
            violations.append("manifest.agents: multi_agent 至少需要 2 个 Agent")

    return violations


def validate_manifest_file(path: str) -> List[str]:
    """校验磁盘上的 agent_manifest.json。

    Args:
        path: 路径。
    """
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = f.read()
    except OSError as e:
        return [f"file unreadable: {e}"]
    return validate_manifest(raw)


def _body_line_count(text: str) -> int:
    """frontmatter 之后的正文行数（含空行），用于上下文预算检查。"""
    if not text.startswith("---"):
        return len(text.split("\n"))
    parts = text.split("---", 2)
    if len(parts) < 3:
        return 0
    body = parts[2].strip("\n")
    return len(body.split("\n")) if body else 0


def _parse_frontmatter(text: str) -> Dict[str, Any]:
    """解析 --- frontmatter 为 dict（失败返回空 dict，由 per_field 断言兜底报缺字段）。"""
    if not text.startswith("---"):
        return {}
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}
    try:
        data = yaml.safe_load(parts[1])
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


# 便捷：注册前批量校验（供 builder_project_service 调用）
def validate_generated_file_and_report(path: str, kind: str) -> List[str]:
    """校验并返回违规；供注册循环调用（违规则跳过注册）。

    Args:
        path: 路径。
        kind: kind 参数。
    """
    return validate_file(path, kind)


# ── 原则 13：失败经验立即写回并接入下次动作（SBA, 2026-08-26） ──
# conformance 拒绝（失败）→ 审计落盘 → 聚合出"生成规范改进建议"（哪些字段频繁缺失），
# 供 agent_engineering 模板迭代——失败不沉淀为被动日志，而是可行动的改进信号。

def _rejections_path() -> str:
    """拒绝审计文件路径：AIPLAT_HOME/builder/conformance_rejections.jsonl。"""
    import os as _os
    _home = get_aiplat_home()
    _dir = _os.path.join(_home, "builder")
    _os.makedirs(_dir, exist_ok=True)
    return _os.path.join(_dir, "conformance_rejections.jsonl")


def record_rejection(project_id: str, kind: str, path: str, violations: List[str]) -> None:
    """记录一次生成物拒绝（append 审计 JSONL）+ L2 经验回写（生成物侧接线，2026-08-27）。

    Args:
        project_id: project 标识。
        kind: kind 参数。
        path: 路径。
        violations: violations 参数。
    """
    import json as _json
    import time as _t
    try:
        with open(_rejections_path(), "a", encoding="utf-8") as f:
            f.write(_json.dumps({
                "ts": _t.time(),
                "project_id": project_id,
                "kind": kind,
                "path": path,
                "violations": list(violations),
            }, ensure_ascii=False) + "\n")
    except Exception:
        pass  # noqa: cleanup-best-effort — 审计失败不影响主流程
    # ── L2 经验回写：生成失败登记为待验证经验（生成物侧接线） ──
    try:
        import importlib.util as _iu
        import sys as _sys
        _spec = _iu.spec_from_file_location(
            "experience_feedback",
            str(Path(__file__).resolve().parents[1] / "governance/experience_feedback/experience_feedback.py"))
        _mod = _iu.module_from_spec(_spec)
        # dataclass 装饰器需要模块已注册进 sys.modules（Experience 含 @dataclass）
        _sys.modules["experience_feedback"] = _mod
        _spec.loader.exec_module(_mod)
        _mod.register_failure(
            f"generated-conformance-reject-{kind}",
            f"生成物 {kind} 契约校验拒绝：{path}（{len(violations)} 项违规：{'; '.join(violations[:3])}）",
            source="generated_conformance", confidence=1.0, risk="low")
    except Exception:
        pass  # noqa: cleanup-best-effort — 经验登记失败不影响主流程


def aggregate_rejections(limit: int = 10) -> Dict[str, Any]:
    """聚合拒绝审计：统计 top 缺失字段/断言类型（→ 生成规范改进建议）。

    Args:
        limit: 返回条数上限。
    """
    import collections
    import json as _json
    _path = _rejections_path()
    total = 0
    by_kind = collections.Counter()
    by_assert = collections.Counter()
    by_field = collections.Counter()
    if not os.path.isfile(_path):
        return {"total": 0, "by_kind": {}, "top_violations": [], "top_fields": [],
                "suggestion": "暂无 conformance 拒绝记录——生成物均通过契约校验。"}
    try:
        with open(_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = _json.loads(line)
                except Exception:
                    continue
                total += 1
                by_kind[rec.get("kind", "?")] += 1
                for v in rec.get("violations", []):
                    _tag = _violation_tag(v)
                    by_assert[_tag] += 1
                    if _tag in ("must_contain", "per_field_must_contain"):
                        _f = _violation_field(v)
                        if _f:
                            by_field[_f] += 1
    except Exception:
        return {"total": total, "by_kind": dict(by_kind),
                "top_violations": by_assert.most_common(limit),
                "top_fields": by_field.most_common(limit), "suggestion": ""}
    top_fields = by_field.most_common(limit)
    _sugg = ""
    if top_fields:
        _names = "、".join(f"`{f}`({n} 次)" for f, n in top_fields[:5])
        _sugg = (f"生成规范建议：模板高频缺失字段 {_names}——agent_engineering 模板应补强"
                 "这些字段的必填说明/示例，减少同型拒绝（SBA 原则 13 失败写回）。")
    return {"total": total, "by_kind": dict(by_kind),
            "top_violations": by_assert.most_common(limit),
            "top_fields": top_fields, "suggestion": _sugg}


def _violation_tag(v: str) -> str:
    """从违规消息提取断言类型（first_line_must_be / must_contain / ...）。"""
    for tag in ("first_line_must_be", "must_contain_in_order", "must_contain",
                "must_not_contain", "per_field_must_contain", "body_max_lines",
                "triggers_in_description"):
        if v.startswith(tag):
            return tag
    return "other"


def _violation_field(v: str) -> str:
    """从 per_field/must_contain 违规消息提取缺失字段名。"""
    import re as _re
    m = _re.search(r"\[([^\]]+)\]", v)
    if m:
        return m.group(1)
    m = _re.search(r"缺少 '([^']+)'", v)
    if m:
        return m.group(1).rstrip(":")
    return ""
