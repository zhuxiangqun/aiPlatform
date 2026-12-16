#!/usr/bin/env python3
"""check_xiaozhu_answer_sources.py — 小朱答法来源 ratchet（防手写 howto / 目录灌装回潮）。

拦四件事：
1. ``page_guides.py`` 新增 ``_compose_*`` 须进本脚本 allowlist（默认禁新特例）。
2. 控件 seek（含热路径）须 ``_dedupe_button_labels`` + 无手写「高级 →」；禁止回潮 ``_compose_eval_hotpath_test``。
3. ``query_platform_knowledge`` 须对画面 howto/点名控件跳过概念 pack。
4. 前端禁止再出现 ``*Glossary*.ts`` / 画布 ``*Howto.ts`` 答法 SSOT（名词表与画布答法包已退役）。

用法：
  python3 scripts/check_xiaozhu_answer_sources.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE_GUIDES = ROOT / "aiPlat-core/core/apps/digital_human/service/page_guides.py"
CONSULTANT_KNOWLEDGE = (
    ROOT / "aiPlat-core/core/apps/digital_human/service/consultant_knowledge.py"
)
FRONTEND_SRC = ROOT / "aiPlat-management/frontend/src"

# 存量 compose 特例；新增须先论证 DOM/pageData/图/文档不够用，再改本表
# 词义/澄清类 compose 已删（走知识层+Agent，不定稿）
_COMPOSE_ALLOW = frozenset(
    {
        "_compose_capability_gap_stance",
        "_compose_diagnosis_pending",
        "_compose_where_am_i",
        "_compose_control_seek_from_page",
        "_compose_screen_howto_from_page",
        "_compose_next_step",
        "_compose_where_to_go",
        "_compose_harm_from_dom",
    }
)

_COMPOSE_DEF = re.compile(r"^def (_compose_\w+)\(", re.M)
VOICE_PIPELINE = (
    ROOT / "aiPlat-core/core/apps/digital_human/service/voice_pipeline.py"
)


def _check_compose_allowlist(text: str) -> list[str]:
    found = set(_COMPOSE_DEF.findall(text))
    bad: list[str] = []
    extra = sorted(found - _COMPOSE_ALLOW)
    missing = sorted(_COMPOSE_ALLOW - found)
    if extra:
        bad.append(
            "page_guides.py 新增 _compose_* 未进 allowlist: " + ", ".join(extra)
        )
    if missing:
        bad.append(
            "page_guides.py 缺 allowlist 中的 _compose_*（删了请同步本脚本）: "
            + ", ".join(missing)
        )
    return bad


def _check_control_seek_uses_dom(text: str) -> list[str]:
    bad: list[str] = []
    if "def _compose_eval_hotpath_test" in text:
        bad.append("禁止回潮 _compose_eval_hotpath_test；须走通用 _compose_control_seek_from_page")
    m = re.search(
        r"def _compose_control_seek_from_page\(.*?\n(?:.*\n)*?^(?=\ndef |\Z)",
        text,
        re.M,
    )
    if not m:
        return bad + ["缺少 _compose_control_seek_from_page"]
    body = m.group(0)
    if "_dedupe_button_labels" not in body:
        bad.append("_compose_control_seek_from_page 必须调用 _dedupe_button_labels（DOM 定稿）")
    if "高级 →" in body or "高级→" in body:
        bad.append("_compose_control_seek_from_page 禁止硬编码「高级 →」导航说明书")
    return bad


def _check_knowledge_fail_closed(text: str) -> list[str]:
    bad: list[str] = []
    if "_wants_capabilities_catalog" not in text:
        bad.append("consultant_knowledge 缺少 _wants_capabilities_catalog（清单显式门）")
    if "def build_on_demand_pack" not in text:
        return bad + ["缺少 build_on_demand_pack"]
    # 为什么：无门时 AUTO-STATS 会对「怎么做」整章灌装
    m = re.search(
        r"def build_on_demand_pack\(.*?\n(?:.*\n)*?^(?=\ndef |\Z)",
        text,
        re.M,
    )
    if m and "_wants_capabilities_catalog" not in m.group(0):
        bad.append("build_on_demand_pack 必须经 _wants_capabilities_catalog 才灌 AUTO-STATS")
    return bad


def _check_query_skips_pack_on_page_howto() -> list[str]:
    path = ROOT / "aiPlat-core/core/apps/digital_human/service/query_platform_knowledge.py"
    if not path.is_file():
        return [f"missing {path}"]
    text = path.read_text(encoding="utf-8")
    bad: list[str] = []
    if "skipped_pack_on_page_howto" not in text:
        bad.append("query_platform_knowledge 须对画面 howto/控件 seek 跳过概念 pack")
    if "is_screen_howto_question" not in text or "control_needles_from_question" not in text:
        bad.append("query_platform_knowledge 须检测 is_screen_howto_question / control_needles")
    return bad


def _check_retired_frontend_ssot() -> list[str]:
    """名词表 / 画布答法 SSOT 文件不得回潮。"""
    bad: list[str] = []
    if not FRONTEND_SRC.is_dir():
        return bad
    for path in FRONTEND_SRC.rglob("*Glossary*.ts"):
        rel = path.relative_to(ROOT)
        bad.append(f"{rel}: 禁止 *Glossary*.ts（词义走知识层）")
    for name in ("ontologyCanvasHowto.ts", "reasoningPathsHowto.ts"):
        for path in FRONTEND_SRC.rglob(name):
            rel = path.relative_to(ROOT)
            bad.append(f"{rel}: 禁止画布答法 SSOT（操作靠 DOM）")
    layer_a = FRONTEND_SRC / "lib" / "consultantLayerA.ts"
    if layer_a.is_file():
        bad.append(
            f"{layer_a.relative_to(ROOT)}: 禁止 consultantLayerA 名词表（仅留 Routes）"
        )
    return bad


def _check_voice_no_guides_short_circuit() -> list[str]:
    """生产 generate_answer 不得再调用 try_answer_from_page_guides 定稿。"""
    if not VOICE_PIPELINE.is_file():
        return [f"missing {VOICE_PIPELINE}"]
    text = VOICE_PIPELINE.read_text(encoding="utf-8")
    if "try_answer_from_page_guides" in text:
        return ["voice_pipeline 禁止调用 try_answer_from_page_guides（答法短路已拆）"]
    return []


def main() -> int:
    """跑答法来源 ratchet；有违规打印并退出 1。"""
    bad: list[str] = []
    if not PAGE_GUIDES.is_file():
        print(f"missing {PAGE_GUIDES}", file=sys.stderr)
        return 1
    guides = PAGE_GUIDES.read_text(encoding="utf-8")
    bad.extend(_check_compose_allowlist(guides))
    bad.extend(_check_control_seek_uses_dom(guides))
    if CONSULTANT_KNOWLEDGE.is_file():
        bad.extend(_check_knowledge_fail_closed(CONSULTANT_KNOWLEDGE.read_text(encoding="utf-8")))
    else:
        bad.append(f"missing {CONSULTANT_KNOWLEDGE}")
    bad.extend(_check_query_skips_pack_on_page_howto())
    bad.extend(_check_retired_frontend_ssot())
    bad.extend(_check_voice_no_guides_short_circuit())
    if bad:
        print("xiaozhu answer sources ratchet failed:")
        for b in bad:
            print(f"  - {b}")
        return 1
    print(
        "ok: compose allowlist + control-seek DOM + knowledge gates "
        "+ no glossary/howto SSOT + voice no guides short-circuit"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
