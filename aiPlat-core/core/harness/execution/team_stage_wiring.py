"""任意团队阶段上下游自动接线（与团队 id / 业务角色名无关）。

契约来自 Agent AGENT.md（input_artifacts / depends_on / output_artifact）；
实例化时与画布前序产出并集。非目标：不用 LLM 猜边；读路径不静默改盘。
入口：``auto_wire_team_stages`` / ``diff_team_stage_wiring`` / ``load_agent_wiring_contract``。
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, List, Mapping, MutableMapping, Optional, Sequence, Tuple, Union

logger = logging.getLogger(__name__)

StageLike = Union[Mapping[str, Any], Any]


def _as_str_list(value: Any) -> List[str]:
    if not isinstance(value, (list, tuple)):
        return []
    out: List[str] = []
    seen = set()
    for x in value:
        s = str(x or "").strip()
        if not s or s in seen:
            continue
        seen.add(s)
        out.append(s)
    return out


def _stage_get(stage: StageLike, key: str, default: Any = None) -> Any:
    if isinstance(stage, Mapping):
        return stage.get(key, default)
    return getattr(stage, key, default)


def _stage_set(stage: StageLike, key: str, value: Any) -> None:
    if isinstance(stage, MutableMapping):
        stage[key] = value
        return
    try:
        setattr(stage, key, value)
    except Exception:
        logger.debug("stage set %s failed", key, exc_info=True)


def load_agent_wiring_contract(agent_id: str) -> Dict[str, Any]:
    """从 AGENT.md 读接线契约（无则空声明）。

    Args:
        agent_id: Agent id。

    Returns:
        ``input_artifacts`` / ``depends_on`` / ``output_artifact``。
    """
    aid = str(agent_id or "").strip()
    empty = {"input_artifacts": [], "depends_on": [], "output_artifact": ""}
    if not aid:
        return empty
    try:
        from core.utils.paths import get_aiplat_data_dir
        import yaml
    except Exception:
        logger.debug("wiring contract imports failed", exc_info=True)
        return empty

    agent_home = get_aiplat_data_dir(f"agents/{aid}/AGENT.md")
    try:
        from core.utils.paths import get_workspace_seeds_dir

        seeds_root = get_workspace_seeds_dir()
    except Exception:
        seeds_root = os.getenv(
            "AIPLAT_WORKSPACE_SEEDS",
            get_aiplat_data_dir("workspace_seeds"),
        )
    seeds_path = os.path.join(seeds_root, "agents", aid, "AGENT.md")

    def _read_fm(path: str) -> Dict[str, Any]:
        try:
            with open(path, "r", encoding="utf-8") as f:
                raw = f.read()
        except Exception:
            logger.debug("read AGENT.md failed path=%s", path, exc_info=True)
            return {}
        if not raw.startswith("---"):
            return {}
        parts = raw.split("---", 2)
        if len(parts) < 3:
            return {}
        try:
            loaded = yaml.safe_load(parts[1]) or {}
            return loaded if isinstance(loaded, dict) else {}
        except Exception:
            logger.debug("parse AGENT.md yaml failed path=%s", path, exc_info=True)
            return {}

    # home 优先；接线字段空时用种子 fill-empty（避免旧安装挡住 prd_data 等契约）
    home_fm = _read_fm(agent_home) if os.path.exists(agent_home) else {}
    seed_fm = _read_fm(seeds_path) if os.path.exists(seeds_path) else {}
    if not home_fm and not seed_fm:
        return empty

    def _filled(key: str) -> List[str]:
        a = _as_str_list(home_fm.get(key))
        if a:
            return a
        return _as_str_list(seed_fm.get(key))

    out_art = str(home_fm.get("output_artifact") or "").strip() or str(
        seed_fm.get("output_artifact") or ""
    ).strip()
    return {
        "input_artifacts": _filled("input_artifacts"),
        "depends_on": _filled("depends_on"),
        "output_artifact": out_art,
    }


def _resolve_output(
    stage: StageLike,
    *,
    index: int,
    contract: Mapping[str, Any],
) -> str:
    cur = str(_stage_get(stage, "output_artifact", "") or "").strip()
    if cur:
        return cur
    from_agent = str(contract.get("output_artifact") or "").strip()
    if from_agent:
        return from_agent
    phase = str(_stage_get(stage, "phase", "") or "").strip()
    if phase:
        return f"{phase}_output"
    return f"stage_{index}_output"


def auto_wire_team_stages(
    stages: Sequence[StageLike],
    *,
    resolve_contract=None,
) -> List[StageLike]:
    """按「Agent 契约 ∪ 前序产出」重算任意团队的 stages 接线。

    Args:
        stages: 阶段列表（dict 或 PipelineStageConfig）。
        resolve_contract: 可选 ``(agent_id) -> contract``；默认读 AGENT.md。

    Returns:
        同一列表（已就地更新）；空输入原样返回。
    """
    items = list(stages or [])
    if not items:
        return items
    resolve = resolve_contract or load_agent_wiring_contract
    outputs_so_far: List[str] = []
    for i, stage in enumerate(items):
        agent_id = str(
            _stage_get(stage, "agent_id", "")
            or _stage_get(stage, "id", "")
            or ""
        ).strip()
        try:
            contract = resolve(agent_id) or {}
        except Exception:
            logger.debug("resolve_contract failed agent=%s", agent_id, exc_info=True)
            contract = {
                "input_artifacts": [],
                "depends_on": [],
                "output_artifact": "",
            }
        if not isinstance(contract, Mapping):
            contract = {}
        out_key = _resolve_output(stage, index=i, contract=contract)
        declared = _as_str_list(contract.get("input_artifacts")) + _as_str_list(
            contract.get("depends_on")
        )
        # 去重保序
        declared = _as_str_list(declared)
        merged: List[str] = []
        seen = set()
        for k in declared + list(outputs_so_far):
            if not k or k == out_key or k in seen:
                continue
            seen.add(k)
            merged.append(k)
        _stage_set(stage, "output_artifact", out_key)
        _stage_set(stage, "input_artifacts", merged)
        # depends_on 保留 Agent 契约（语义依赖），不覆盖为链
        dep = _as_str_list(contract.get("depends_on"))
        if dep:
            _stage_set(stage, "depends_on", dep)
        outputs_so_far.append(out_key)
    return items


def diff_team_stage_wiring(
    stages: Sequence[StageLike],
    *,
    resolve_contract=None,
) -> List[Dict[str, Any]]:
    """Dry-run：对比当前 input/output 与 auto_wire 结果（不改入参）。

    Args:
        stages: 原阶段列表。
        resolve_contract: 可选契约解析。

    Returns:
        每条含 agent_id / before / after；无变化可为空列表。
    """
    import copy

    before_rows: List[Dict[str, Any]] = []
    clones: List[Any] = []
    for s in stages or []:
        if isinstance(s, Mapping):
            c = dict(s)
        else:
            try:
                c = copy.deepcopy(s)
            except Exception:
                c = s
        clones.append(c)
        before_rows.append(
            {
                "agent_id": str(_stage_get(s, "agent_id", "") or ""),
                "input_artifacts": list(_as_str_list(_stage_get(s, "input_artifacts"))),
                "output_artifact": str(_stage_get(s, "output_artifact", "") or ""),
            }
        )
    auto_wire_team_stages(clones, resolve_contract=resolve_contract)
    diffs: List[Dict[str, Any]] = []
    for i, c in enumerate(clones):
        b = before_rows[i] if i < len(before_rows) else {}
        after_in = list(_as_str_list(_stage_get(c, "input_artifacts")))
        after_out = str(_stage_get(c, "output_artifact", "") or "")
        if after_in != list(b.get("input_artifacts") or []) or after_out != str(
            b.get("output_artifact") or ""
        ):
            diffs.append(
                {
                    "index": i,
                    "agent_id": b.get("agent_id")
                    or str(_stage_get(c, "agent_id", "") or ""),
                    "before": {
                        "input_artifacts": b.get("input_artifacts") or [],
                        "output_artifact": b.get("output_artifact") or "",
                    },
                    "after": {
                        "input_artifacts": after_in,
                        "output_artifact": after_out,
                    },
                }
            )
    return diffs
