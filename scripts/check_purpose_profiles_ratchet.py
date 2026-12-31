#!/usr/bin/env python3
"""NORM-MODEL-002：purpose_profiles 净增 ratchet（B0 默认 WARNING）。

存量见 baselines/purpose_profiles_baseline.yaml。
净增 key 须在 aliases / allow_new_keys / baseline.keys 中，否则告警。
`--strict` 时升 ERROR（本切片不默认开启）。

失败用例意图：
- 新增同职平行 purpose（无 alias）
- factory_* 写入 purpose_profiles 却不在 aliases
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Dict, Set

import yaml

ROOT = Path(__file__).resolve().parent.parent
BASELINE = ROOT / "scripts" / "baselines" / "purpose_profiles_baseline.yaml"
PROFILE_PATHS = [
    ROOT / "aiPlat-infra" / "config" / "infra" / "llm_profile.yaml",
    ROOT / "config" / "infra" / "llm_profile.yaml",
]


def _load_yaml(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return data if isinstance(data, dict) else {}


def collect_live_keys() -> Set[str]:
    """汇总各 llm_profile 中的 purpose_profiles 键。"""
    keys: Set[str] = set()
    for p in PROFILE_PATHS:
        pp = (_load_yaml(p).get("purpose_profiles") or {})
        if isinstance(pp, dict):
            keys.update(str(k) for k in pp.keys())
    return keys


def check(*, strict: bool) -> int:
    """对照基线检查净增 purpose。

    Args:
        strict: True 时违规 exit 1；False 时仅打印 WARNING 仍 exit 0（有违规时）。
    """
    base = _load_yaml(BASELINE)
    known = set((base.get("keys") or {}).keys())
    aliases = {str(k): str(v) for k, v in (base.get("aliases") or {}).items()}
    allow = set(base.get("allow_new_keys") or [])
    live = collect_live_keys()
    extra = sorted(live - known)
    problems = []
    for k in extra:
        if k in aliases or k in allow:
            continue
        if k.startswith("factory_") and k not in aliases:
            problems.append(f"factory_* purpose_profiles key without alias: {k}")
        else:
            problems.append(f"new purpose_profiles key not in baseline/allow/aliases: {k}")
    # 代码别名与基线 aliases 一致性（抽样）
    try:
        from core.harness.execution.generation_protocol import _PURPOSE_ALIAS

        for src, dst in _PURPOSE_ALIAS.items():
            if aliases.get(src) != dst:
                problems.append(
                    f"baseline aliases mismatch code _PURPOSE_ALIAS: {src}->{dst} "
                    f"(baseline={aliases.get(src)!r})"
                )
    except Exception as exc:  # noqa: BLE001 — 无 PYTHONPATH 时跳过
        print(f"NOTE: skip code alias compare ({exc})")

    if not problems:
        print(f"OK purpose_profiles keys={sorted(live)} extras=0")
        return 0
    level = "ERROR" if strict else "WARNING"
    for p in problems:
        print(f"{level}: {p}")
    print(
        f"{level}: {len(problems)} purpose_profiles ratchet issue(s); "
        f"update {BASELINE.relative_to(ROOT)} or add aliases/allow_new_keys"
    )
    return 1 if strict else 0


def main(argv: list[str] | None = None) -> int:
    """CLI 入口。

    Args:
        argv: 可选参数列表。
    """
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--strict",
        action="store_true",
        help="违规 exit 1（B0 默认不加；稳定后再开）",
    )
    args = ap.parse_args(argv)
    return check(strict=bool(args.strict))


if __name__ == "__main__":
    sys.exit(main())
