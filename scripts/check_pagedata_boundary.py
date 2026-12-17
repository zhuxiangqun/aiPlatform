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

# *HowTo 一律禁止（画布答法 SSOT 已退役；与 pageDataBoundary.ts 同步）
_HOWTO_ALLOW: set[str] = set()

# 仅 camelCase 属性键（排除 PascalCase 组件名如 WorkspacePageGuide）
_HOWTO_KEY = re.compile(r"""(?P<key>\b[a-z][A-Za-z0-9]*(?:HowTo|Howto)\b)\s*:""")
# camelCase *Guide / *WriteGuide / *ButtonGuide（仅 guideCatalog；guideGlossary 已停用）
_GUIDE_KEY = re.compile(
    r"""(?P<key>\b[a-z][A-Za-z0-9]*(?:WriteGuide|ButtonGuide|AnswerGuide|Guide)\b)\s*:"""
)
_GUIDE_ALLOW = {"guideCatalog"}
# 与 pageDataBoundary.ts PAGE_DATA_HOWTO_DUMP_KEYS 对齐
_HOWTO_DUMP_KEYS = {"what", "can", "why", "not"}
_HOWTO_DUMP_KEY = re.compile(
    r"""(?P<key>\b(?:what|can|why|not)\b)\s*:"""
)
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
        for m in _HOWTO_DUMP_KEY.finditer(text):
            key = m.group("key")
            if key not in _HOWTO_DUMP_KEYS:
                continue
            rel = path.relative_to(ROOT)
            bad.append(
                f"{rel}: key `{key}` (pageData what/can/why/not？→ UI 或 Layer B；定向用 purpose+DOM)"
            )
        for m in _GUIDE_KEY.finditer(text):
            key = m.group("key")
            if key in _GUIDE_ALLOW or key in _HOWTO_ALLOW:
                continue
            rel = path.relative_to(ROOT)
            bad.append(
                f"{rel}: key `{key}` (pageData *Guide 说明书？→ DOM/知识查询)"
            )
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
            "Fix: 词义 → 知识查询；操作 → DOM；短事实才 reportPageData。"
            "禁止 guideGlossary / *HowTo / *WriteGuide/*ButtonGuide 等说明书键；"
            "操作靠 DOM，短事实才 reportPageData。"
        )
        return 1
    print("PASS: pageData boundary static key scan clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
