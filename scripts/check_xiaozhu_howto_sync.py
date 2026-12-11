#!/usr/bin/env python3
"""check_xiaozhu_howto_sync.py — 小朱画布步骤答法 SSOT 与 consultantLayerA 同步门禁。

防止：
1. consultantLayerA 引用的 howto 文件缺失（曾导致前端断链、答法漂移）
2. SSOT 正文重新出现已禁旧措辞
3. Layer A 所需 export 符号丢失

用法：
  python3 scripts/check_xiaozhu_howto_sync.py
  # exit 0 = 绿；exit 1 = 漂移/缺失
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FE = ROOT / "aiPlat-management/frontend/src"
LAYER_A = FE / "lib/consultantLayerA.ts"
HOWTO_DIR = FE / "pages/Knowledge"
REQUIRED_FILES = (
    HOWTO_DIR / "reasoningPathsHowto.ts",
    HOWTO_DIR / "ontologyCanvasHowto.ts",
)

# 历史错答口令：不得再出现在 SSOT 操作正文（banned 列表常量本身除外）
GLOBAL_BANNED = (
    "匹配 TrainingProgram",
    "背稿三下操作",
    "每行手填关系名",
    "先核口径才能进评估域",
)


def _imports_from_howto(layer_a: str) -> dict[str, list[str]]:
    """解析 consultantLayerA 从两个 howto 模块 import 的符号。

    为什么：``from '...'`` 路径上的 ``.*`` 不可贪婪跨两个 import，
    否则会把 ontology 符号误挂到 reasoningPaths。
    """
    out: dict[str, list[str]] = {
        "ontologyCanvasHowto": [],
        "reasoningPathsHowto": [],
    }
    for mod in out:
        m = re.search(
            rf"import\s*\{{([^}}]+)\}}\s*from\s*['\"][^'\"]*/{re.escape(mod)}['\"]",
            layer_a,
            re.S,
        )
        if not m:
            continue
        names = re.findall(r"\b([A-Z][A-Z0-9_]*)\b", m.group(1))
        out[mod] = names
    return out


def _exported_consts(src: str) -> set[str]:
    return set(re.findall(r"^export const ([A-Z][A-Z0-9_]*)\b", src, re.M))


def _body_without_banned_arrays(src: str) -> str:
    """去掉 *BANNED* 常量数组，避免自检命中列表自身。"""
    return re.sub(
        r"export const \w*BANNED\w*\s*=\s*\[[^\]]*\]\s*as const;",
        "",
        src,
        flags=re.S,
    )


def main() -> int:
    """校验 howto SSOT 存在、符号齐全、无历史错答措辞。"""
    errors: list[str] = []

    if not LAYER_A.is_file():
        print(f"FAIL: missing {LAYER_A}", file=sys.stderr)
        return 2

    for path in REQUIRED_FILES:
        if not path.is_file():
            errors.append(f"missing SSOT file: {path.relative_to(ROOT)}")

    if errors:
        for e in errors:
            print(f"FAIL: {e}")
        print(
            "Fix: restore ontologyCanvasHowto.ts / reasoningPathsHowto.ts "
            "under frontend/src/pages/Knowledge/ (imported by consultantLayerA)."
        )
        return 1

    layer_text = LAYER_A.read_text(encoding="utf-8")
    needed = _imports_from_howto(layer_text)
    for mod, names in needed.items():
        path = HOWTO_DIR / f"{mod}.ts"
        src = path.read_text(encoding="utf-8")
        exported = _exported_consts(src)
        missing = [n for n in names if n not in exported]
        if missing:
            errors.append(
                f"{path.name} missing exports required by consultantLayerA: "
                + ", ".join(missing)
            )
        body = _body_without_banned_arrays(src)
        # 模块自带 banned 列表优先
        local_banned = re.findall(
            r"export const \w*BANNED\w*\s*=\s*\[([^\]]*)\]",
            src,
            flags=re.S,
        )
        phrases = list(GLOBAL_BANNED)
        for block in local_banned:
            phrases.extend(re.findall(r"['\"]([^'\"]+)['\"]", block))
        for phrase in phrases:
            if phrase and phrase in body:
                # 允许出现在注释说明「禁止…」一行
                hits = [
                    ln
                    for ln in body.splitlines()
                    if phrase in ln and "禁止" not in ln and "勿" not in ln
                ]
                if hits:
                    errors.append(
                        f"{path.name} contains banned phrase {phrase!r}: {hits[0][:80]}"
                    )

    if errors:
        print("FAIL: xiaozhu howto sync")
        for e in errors:
            print(f"  - {e}")
        return 1

    n_sym = sum(len(v) for v in needed.values())
    print(
        f"PASS: howto SSOT present; {n_sym} Layer A imports resolved; "
        "no banned wrong-answer phrases in howto bodies"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
