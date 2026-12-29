"""Workspace Agent 种子导入（平台创建 / 启动物化 / 升级重导入）。

职责：把 ``workspace_seeds/agents`` 落到运行时 agents 目录。
非目标：不改引擎 Skill；不在 harness 硬编码业务角色约束（约束写在种子 AGENT.md）。
"""

from __future__ import annotations

import logging
import re
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from core.utils.paths import get_aiplat_data_dir, get_workspace_seeds_dir

_log = logging.getLogger(__name__)


def agent_seeds_dir() -> Path:
    """仓库内 Agent 种子根目录（与 server 启动物化同源：``core/workspace_seeds/agents``）。"""
    # 为什么：get_workspace_seeds_dir 默认指向仓根 workspace_seeds/，工厂角色种子在 core 下
    core_seeds = Path(__file__).resolve().parents[1] / "workspace_seeds" / "agents"
    if core_seeds.is_dir():
        return core_seeds
    env_seeds = Path(get_workspace_seeds_dir()) / "agents"
    return env_seeds


def runtime_agents_dir() -> Path:
    """运行时 Agent 目录（``~/.aiplat/agents`` 或 AIPLAT_HOME）。"""
    return Path(get_aiplat_data_dir("agents"))


def _parse_frontmatter_version(agent_md: Path) -> Tuple[int, ...]:
    """从 AGENT.md frontmatter 读 version。

    Args:
        agent_md: AGENT.md 路径。

    Returns:
        可比较的版本元组；缺省 ``(0,)``。
    """
    try:
        raw = agent_md.read_text(encoding="utf-8")
    except OSError:
        return (0,)
    if not raw.startswith("---"):
        return (0,)
    parts = raw.split("---", 2)
    if len(parts) < 3:
        return (0,)
    body = parts[1] or ""
    m = re.search(r"(?m)^version:\s*['\"]?([0-9]+(?:\.[0-9]+)*)['\"]?\s*$", body)
    if not m:
        return (0,)
    try:
        return tuple(int(x) for x in m.group(1).split("."))
    except ValueError:
        return (0,)


def install_workspace_agent_seed(
    seed_id: str,
    *,
    force: bool = False,
) -> Dict[str, Any]:
    """安装或强制重导入单个 Agent 种子。

    Args:
        seed_id: 种子目录名（如 ``architect_agent``）。
        force: True 时覆盖已安装副本。

    Returns:
        ``{ok, status, id, force?, detail?}``。
    """
    sid = str(seed_id or "").strip()
    if not sid or sid in {".", ".."} or "/" in sid or "\\" in sid:
        return {"ok": False, "status": "error", "id": sid, "detail": "invalid seed_id"}
    src = agent_seeds_dir() / sid
    if not src.is_dir() or not (src / "AGENT.md").is_file():
        return {"ok": False, "status": "error", "id": sid, "detail": "seed not found"}
    dst_root = runtime_agents_dir()
    dst = dst_root / sid
    if dst.exists() and not force:
        return {
            "ok": False,
            "status": "exists",
            "id": sid,
            "detail": "already installed; pass force=true to reimport",
        }
    try:
        dst_root.mkdir(parents=True, exist_ok=True)
        if dst.exists() and force:
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
    except OSError as e:
        return {"ok": False, "status": "error", "id": sid, "detail": str(e)[:200]}
    return {
        "ok": True,
        "status": "reinstalled" if force else "installed",
        "id": sid,
        "force": bool(force),
    }


def materialize_workspace_agent_seeds(
    *,
    refresh_newer: bool = True,
) -> Dict[str, Any]:
    """物化全部 Agent 种子：缺失则安装；种子 version 更高时可升级覆盖。

    为什么：平台创建/启动应导入角色规范；已装副本默认不盲覆盖，但种子升版
    （如架构师 FR/US 原文编号约束）须能随启动进入运行时，无需手改 ``~/.aiplat``。

    Args:
        refresh_newer: True 时当种子 version > 已装 version 则 force 重导入。

    Returns:
        ``{ok, installed, refreshed, skipped, errors}``。
    """
    seeds = agent_seeds_dir()
    installed: List[str] = []
    refreshed: List[str] = []
    skipped: List[str] = []
    errors: List[str] = []
    if not seeds.is_dir():
        return {
            "ok": False,
            "installed": installed,
            "refreshed": refreshed,
            "skipped": skipped,
            "errors": ["seeds dir missing"],
        }
    for item in sorted(seeds.iterdir()):
        if not item.is_dir() or not (item / "AGENT.md").is_file():
            continue
        sid = item.name
        dst = runtime_agents_dir() / sid
        if not dst.exists():
            res = install_workspace_agent_seed(sid, force=False)
            if res.get("ok"):
                installed.append(sid)
            else:
                errors.append(f"{sid}:{res.get('detail') or res.get('status')}")
            continue
        if not refresh_newer:
            skipped.append(sid)
            continue
        seed_ver = _parse_frontmatter_version(item / "AGENT.md")
        inst_ver = _parse_frontmatter_version(dst / "AGENT.md")
        if seed_ver > inst_ver:
            res = install_workspace_agent_seed(sid, force=True)
            if res.get("ok"):
                refreshed.append(sid)
            else:
                errors.append(f"{sid}:{res.get('detail') or res.get('status')}")
        else:
            skipped.append(sid)
    return {
        "ok": len(errors) == 0,
        "installed": installed,
        "refreshed": refreshed,
        "skipped": skipped,
        "errors": errors,
    }
