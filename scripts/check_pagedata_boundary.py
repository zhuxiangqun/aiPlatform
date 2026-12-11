#!/usr/bin/env python3
"""check_pagedata_boundary.py — 静态拦住 pageData 越界键名。

与 frontend ``pageDataBoundary.ts`` 对齐：禁止 PreferredPath / 非画布 HowTo 键等
被写进 ``reportPageData`` / ``patchPageData`` 对象字面量。
运行时告警见 ``assertPageDataBoundary``；本脚本做 CI 硬拦。

用法：
  python3 scripts/check_pagedata_boundary.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "aiPlat-management/frontend/src"

# 画布 SSOT 例外（与 pageDataBoundary.ts allowlist 同步）
_HOWTO_ALLOW = {
    "structureHowTo",
    "plotHowTo",
    "reasoningPathHowTo",
    "fillRelationHowTo",
}

# 仅 camelCase 属性键（排除 PascalCase 组件名如 WorkspacePageGuide）
_HOWTO_KEY = re.compile(r"""(?P<key>\b[a-z][A-Za-z0-9]*(?:HowTo|Howto)\b)\s*:""")
_PATH_KEY = re.compile(
    r"""(?P<key>\b[a-z][A-Za-z0-9]*(?:PreferredPath|AnswerGuide)\w*\b)\s*:"""
)

# pageDataBridge 内 PAGE_FIELD_LABELS 可含历史 *HowTo 中文短名，不算上报
_SKIP_FILES = {
    "pageDataBoundary.ts",
    "pageDataBoundary.test.ts",
    "pageDataBridge.ts",
    "pageDataBridge.test.ts",
}


def _iter_src() -> list[Path]:
    out: list[Path] = []
    for p in SRC.rglob("*"):
        if not p.is_file():
            continue
        if p.suffix not in {".ts", ".tsx"}:
            continue
        if ".test." in p.name or p.name.endswith(".test.ts") or p.name.endswith(".test.tsx"):
            continue
        if "node_modules" in p.parts or "dist" in p.parts:
            continue
        if p.name in _SKIP_FILES:
            continue
        out.append(p)
    return out


def main() -> int:
    """扫描 frontend 源码中可疑 pageData 键名（camelCase 属性）。"""
    bad: list[str] = []
    for path in _iter_src():
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        reports = "reportPageData" in text or "patchPageData" in text
        for m in _PATH_KEY.finditer(text):
            key = m.group("key")
            rel = path.relative_to(ROOT)
            bad.append(f"{rel}: key `{key}` (pageData 路径/答法说明书？)")
        if not reports:
            continue
        for m in _HOWTO_KEY.finditer(text):
            key = m.group("key")
            if key in _HOWTO_ALLOW:
                continue
            rel = path.relative_to(ROOT)
            bad.append(f"{rel}: key `{key}` (pageData howto 越界？)")
    seen: set[str] = set()
    uniq: list[str] = []
    for b in bad:
        if b in seen:
            continue
        seen.add(b)
        uniq.append(b)
    if uniq:
        print("FAIL: pageData boundary — forbidden-looking keys in frontend src:")
        for b in uniq:
            print(f"  - {b}")
        print(
            "Fix: 稳定规矩 → consultant_constitution / CAPABILITIES；"
            "操作 → DOM；短事实才 reportPageData。"
            "画布 HowTo 仅允许 structureHowTo|plotHowTo|reasoningPathHowTo|fillRelationHowTo。"
        )
        return 1
    print("PASS: pageData boundary static key scan clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
