#!/usr/bin/env python3
"""NORM-HITL-001：Factory L1 reason_code 金标 + HITL wait 回归锚点。

机械投影（不完全替代 checklist）：
1. 前端 ``formatL1SkippedMessage`` 精确匹配码 vs 金标；
   ``endpoint_empty`` / ``ollaya_endpoint_unconfigured`` 必须走「未配置」；
   ``endpoint_down`` 不得误标「未配置」。
2. 后端 ``drop_reason`` 静态字面量相对金标净增 → WARNING（``--strict`` 硬拦）。
3. HITL wait 回归测试文件必须存在（锚点；不在此重跑 pytest）。

默认 WARNING；``--strict`` / ``AIPLAT_HITL_L1_STRICT=1`` 硬拦。
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

import yaml

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = ROOT / "scripts" / "baselines" / "hitl_l1_reason_codes_golden.yaml"
FE_HELPER = (
    ROOT
    / "aiPlat-management"
    / "frontend"
    / "src"
    / "pages"
    / "App"
    / "Factory"
    / "prereviewPanelHelpers.ts"
)
BE_FILES = [
    ROOT / "aiPlat-core" / "core" / "harness" / "decision_shadow" / "client.py",
    ROOT
    / "aiPlat-core"
    / "core"
    / "harness"
    / "decision_shadow"
    / "independent_decide.py",
    ROOT
    / "aiPlat-core"
    / "core"
    / "harness"
    / "execution"
    / "factory_hitl_prereview.py",
]
_DROP_LIT = re.compile(
    r"""["']drop_reason["']\s*:\s*(?:f)?["']([^"']+)["']"""
    r"""|drop_reason\s*=\s*(?:f)?["']([^"']+)["']"""
)
_FE_EQ = re.compile(r"r === '([^']+)'")
_PREFIX_KEEP = ("http_", "api_error:")


def _rel(p: Path) -> str:
    try:
        return str(p.resolve().relative_to(ROOT))
    except ValueError:
        return str(p)


def _normalize_drop(raw: str) -> str:
    """动态前缀归一：http_*/api_error:* → 前缀族。

    Args:
        raw: 字面量。
    """
    s = (raw or "").strip()
    if s.startswith("http_"):
        return "http_*"
    if s.startswith("api_error:"):
        return "api_error:*"
    # 过滤 f-string 残片
    if "{" in s or "}" in s:
        return ""
    return s


def extract_backend_drop_reasons() -> Set[str]:
    """扫后端静态 drop_reason 字面量。"""
    out: Set[str] = set()
    for path in BE_FILES:
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        for m in _DROP_LIT.finditer(text):
            raw = m.group(1) or m.group(2) or ""
            norm = _normalize_drop(raw)
            if norm:
                out.add(norm)
        # factory 归一化后的 reason 字面量
        for m in re.finditer(
            r'["\'](ollaya_endpoint_unconfigured|endpoint_empty|invalid_choice|ollaya_drop)["\']',
            text,
        ):
            out.add(m.group(1))
    return out


def extract_frontend_exact_codes() -> Set[str]:
    """``formatL1SkippedMessage`` 中 ``r === '…'`` 精确码。"""
    if not FE_HELPER.is_file():
        return set()
    return set(_FE_EQ.findall(FE_HELPER.read_text(encoding="utf-8")))


def extract_fe_unconfigured_block() -> str:
    """未配置分支源码片段（用于禁误标检查）。

    Returns:
        含 endpoint_empty 判断的源码窗口。
    """
    if not FE_HELPER.is_file():
        return ""
    text = FE_HELPER.read_text(encoding="utf-8")
    # 取第一个含 endpoint_empty 的 if 块到下一个 if
    idx = text.find("endpoint_empty")
    if idx < 0:
        return ""
    start = text.rfind("if (", 0, idx)
    end = text.find("\n  if (", idx)
    if start < 0:
        start = idx
    if end < 0:
        end = idx + 400
    return text[start:end]


def load_golden() -> Dict[str, Any]:
    """加载金标 YAML。"""
    if not GOLDEN.is_file():
        return {}
    data = yaml.safe_load(GOLDEN.read_text(encoding="utf-8")) or {}
    return data if isinstance(data, dict) else {}


def rebuild_golden() -> str:
    """按当前代码重建金标（保留映射类字段）。"""
    prev = load_golden()
    be = sorted(extract_backend_drop_reasons())
    fe = sorted(extract_frontend_exact_codes())
    lines = [
        "# NORM-HITL-001：L1 reason / drop_reason 金标",
        "# unconfigured_codes → FE 必须标「未配置」；must_not_unconfigured → 禁止误标",
        "# hitl_wait_tests → HITL wait 回归测试路径（存在性锚点）",
        "version: 1",
        "updated: '2026-12-30'",
        "backend_drop_reasons:",
    ]
    for c in be:
        lines.append(f"  - {c}")
    lines.append("frontend_exact_codes:")
    for c in fe:
        lines.append(f"  - {c}")
    unc = prev.get("unconfigured_codes") or [
        "endpoint_empty",
        "ollaya_endpoint_unconfigured",
        "unconfigured",
    ]
    lines.append("unconfigured_codes:")
    for c in unc:
        lines.append(f"  - {c}")
    mno = prev.get("must_not_unconfigured") or ["endpoint_down"]
    lines.append("must_not_unconfigured:")
    for c in mno:
        lines.append(f"  - {c}")
    tests = prev.get("hitl_wait_tests") or [
        "aiPlat-core/core/tests/unit/test_harness/test_run_stages_hitl_wait.py",
        "aiPlat-core/core/tests/unit/test_harness/test_hitl_run_stages_wait.py",
    ]
    lines.append("hitl_wait_tests:")
    for t in tests:
        lines.append(f"  - {t}")
    return "\n".join(lines) + "\n"


def check(*, strict: bool = False, warn_only: bool = False) -> int:
    """对照金标 + 未配置误标 + HITL 测试存在。

    Args:
        strict: 净增/缺失 → ERROR。
        warn_only: 永不 exit 1。
    """
    golden = load_golden()
    if not golden:
        print("ERROR: missing golden " + _rel(GOLDEN))
        return 1

    be = extract_backend_drop_reasons()
    fe = extract_frontend_exact_codes()
    be_gold = {str(x) for x in (golden.get("backend_drop_reasons") or [])}
    fe_gold = {str(x) for x in (golden.get("frontend_exact_codes") or [])}
    unc = [str(x) for x in (golden.get("unconfigured_codes") or [])]
    mno = [str(x) for x in (golden.get("must_not_unconfigured") or [])]
    tests = [str(x) for x in (golden.get("hitl_wait_tests") or [])]

    problems: List[str] = []

    be_extra = sorted(be - be_gold)
    be_missing = sorted(be_gold - be)
    fe_extra = sorted(fe - fe_gold)
    fe_missing = sorted(fe_gold - fe)
    if be_extra:
        problems.append(f"backend drop_reason extras={be_extra}")
    if be_missing:
        problems.append(f"backend drop_reason missing_from_code={be_missing}")
    if fe_extra:
        problems.append(f"frontend exact extras={fe_extra}")
    if fe_missing:
        problems.append(f"frontend exact missing_from_code={fe_missing}")

    block = extract_fe_unconfigured_block()
    for code in unc:
        if code not in fe and code != "endpoint_down":
            # unconfigured 可能只出现在 === 列表；仍要求在 FE exact 或 block 文本
            if f"'{code}'" not in block and code not in fe:
                problems.append(f"unconfigured code not in FE helper: {code}")
        elif code in fe or f"'{code}'" in block:
            print(f"OK unconfigured-map {code}")
    for code in mno:
        # 为什么：endpoint_down 不得落在「未配置」精确分支
        if f"'{code}'" in block and "未配置" in block:
            # 粗检：同一 if 块同时含 must_not 与 未配置 return → 坏
            if re.search(
                rf"r === '{re.escape(code)}'|r\.includes\('{re.escape(code)}'\)",
                block,
            ):
                problems.append(
                    f"{code} appears in FE unconfigured branch (must not)"
                )
        print(f"OK must-not-unconfigured {code}")

    for rel in tests:
        p = ROOT / rel
        if p.is_file():
            print(f"OK hitl_wait_test {rel}")
        else:
            problems.append(f"missing HITL wait test: {rel}")

    print(
        f"OK scan backend={len(be)} frontend_exact={len(fe)} "
        f"golden_be={len(be_gold)} golden_fe={len(fe_gold)}"
    )

    if not problems:
        print("OK hitl L1 reason codes (golden aligned)")
        return 0

    for p in problems:
        print(f"ISSUE: {p}")
    msg = f"HITL L1 reason/golden issues: {len(problems)}"
    if warn_only:
        print(f"WARNING: {msg}")
        return 0
    if strict:
        print(f"ERROR: {msg}")
        print(
            "ERROR: align FE/BE reason codes; or rebuild "
            "scripts/baselines/hitl_l1_reason_codes_golden.yaml"
        )
        return 1
    print(f"WARNING: {msg} (set --strict / AIPLAT_HITL_L1_STRICT=1 to hard-fail)")
    return 0


def main(argv: List[str] | None = None) -> int:
    """CLI。

    Args:
        argv: 可选参数。
    """
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--warn-only", action="store_true")
    ap.add_argument("--rebuild", action="store_true")
    args = ap.parse_args(argv)
    if args.rebuild:
        GOLDEN.parent.mkdir(parents=True, exist_ok=True)
        GOLDEN.write_text(rebuild_golden(), encoding="utf-8")
        print(f"rebuilt {GOLDEN}")
        return 0
    return check(strict=bool(args.strict), warn_only=bool(args.warn_only))


if __name__ == "__main__":
    sys.exit(main())
