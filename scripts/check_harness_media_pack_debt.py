#!/usr/bin/env python3
"""check_harness_media_pack_debt.py — Harness 媒体垂直包债务探针（ratchet）。

立约：docs/architecture/plans/harness-media-pack-decouple.md
  Path0 媒体不算 harness 合法垂直内核；本脚本冻「新增」债务行，不要求一次清零。

Usage:
  python3 scripts/check_harness_media_pack_debt.py
  python3 scripts/check_harness_media_pack_debt.py --ci
  python3 scripts/check_harness_media_pack_debt.py --write-baseline
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Iterable, List, Tuple

WORKSPACE = Path(__file__).resolve().parents[1]
HARNESS_EXEC = WORKSPACE / "aiPlat-core" / "core" / "harness" / "execution"
BASELINE = WORKSPACE / "scripts" / "baselines" / "harness_media_pack_debt_baseline.txt"

# (code, compiled regex) — 命中记为 file:line:code
_RULES: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    (
        "canonical_skill_md",
        re.compile(r"^\s*def\s+_canonical_\w*_skill_md\s*\("),
    ),
    (
        "field_alias_ssot",
        re.compile(
            r"^_AGENT_FIELD_ALIASES\s*[:=]|^_FIELD_OWNER_ROLES\s*[:=]|"
            r"^_SOP_INPUT_KEY_ALIASES\s*[:=]"
        ),
    ),
    (
        "speech_pipeline_hard",
        re.compile(
            r"infer_speech_pipeline|audio_features_only|vision_tag_granularity"
        ),
    ),
    (
        "media_handlers_wide_import",
        re.compile(
            r"from\s+core\.apps\.multimodal\.media_skill_handlers\s+import"
        ),
    ),
    (
        "product_zh_trigger",
        re.compile(r"画面分析|语音转写|字幕提取|结构化报告"),
    ),
    (
        "factory_sanitize_embed",
        re.compile(r"completion_criterion:\s*\|"),
    ),
    # 防回潮：口语针 / 旧 video_qa 名 / FR ac_ref 硬表须走 media_pack_true_test YAML
    (
        "product_zh_assert",
        re.compile(
            r"无可用音轨|该视频无可用音轨|未检测到语音轨道|"
            r"无字幕轨|无软字幕|未检测到字幕轨道"
        ),
    ),
    (
        "video_qa_literal",
        re.compile(
            r"video_qa_injected|_looks_like_mislabeled_video_qa|"
            r"['\"]video_qa['\"]"
        ),
    ),
    (
        "ac_ref_fallback_hard",
        re.compile(
            r"['\"]vision['\"]\s*:\s*['\"]FR-VISION['\"]|"
            r"['\"]speech['\"]\s*:\s*['\"]FR-SPEECH['\"]|"
            r"['\"]subtitle['\"]\s*:\s*['\"]FR-SUBTITLE['\"]"
        ),
    ),
    # 防回潮：注入题 ac_ref 须走 _ac_label / YAML，禁止字面 FR-*
    (
        "ac_ref_literal_hard",
        re.compile(
            r"""['\"]ac_ref['\"]\s*:\s*['\"]FR-(?:SPEECH|VISION|SUBTITLE|REPORT|INGRESS|QA)['\"]"""
        ),
    ),
    # 防回潮：fixture 别名须 YAML；禁止 Python f-string 发明 s3://media/{kind}
    (
        "fixture_s3_hardcode",
        re.compile(r"""s3://media/\{|f["']s3://media/"""),
    ),
    # 防回潮：产品中文 contains 针不得回落到 harness 基表
    (
        "product_zh_contains",
        re.compile(r"未在视频中找到相关内容|没有与该问题匹配"),
    ),
    # 防回潮：垂直 fixture 须 YAML 别名，禁止 Python 硬兜底 s3://media/
    (
        "fixture_s3_hard",
        re.compile(r"""["']s3://media/|f["']s3://media/"""),
    ),
    # 防回潮：QA 无匹配中文针须在 media pack，不进 harness synonym 表
    (
        "product_zh_qa_syn",
        re.compile(r"未在视频中找到相关内容"),
    ),
    (
        "retired_harness_media_shim",
        re.compile(
            r"from\s+core\.harness\.multimodal|"
            r"import\s+core\.harness\.multimodal|"
            r"from\s+core\.harness\.media_skill_handlers|"
            r"import\s+core\.harness\.media_skill_handlers"
        ),
    ),
    # 防回潮：媒体 fixture 禁 /tmp/media 硬路径
    (
        "fixture_tmp_media",
        re.compile(r"/tmp/media/"),
    ),
    # 防回潮：演示平台 host 须走 demo_platform_host_markers
    (
        "demo_host_literal",
        re.compile(
            r"youtube\.com/watch|youtu\.be/|bilibili\.com|vimeo\.com"
        ),
    ),
    # 防回潮：NO_* 轨道码 / 媒体 fix 信号表须在 pack
    (
        "media_track_code_literal",
        re.compile(r"""["']NO_AUDIO_TRACK["']|["']NO_SOFT_SUBTITLE_TRACK["']|["']SKIPPED_NO_AUDIO["']"""),
    ),
    # 防回潮：媒体叙事针 / 中文 section 启发式 / upsert 默认 match 不得回落 harness
    (
        "media_narrative_alias_hard",
        re.compile(
            r"""["']frame_labels["']\s*:\s*["']keyframes["']|"""
            r"""["']speech_analysis["']\s*:\s*["']acoustic_labels["']|"""
            r"""语音\|音轨\|转写\|说话|视频 字幕 语音"""
        ),
    ),
    # 防回潮：SKILL 正文中文启发式须走 media_skill_body_hints
    (
        "skill_body_zh_hint",
        re.compile(
            r"_SPEECH_ASR_HINTS|_SPEECH_ACOUSTIC_HINTS|_QA_BODY_HINTS|_DOWNLOAD_BODY_HINTS|"
            r"""["']语音识别["']|["']多模态问答["']|["']引用时间戳["']|"""
            r"""同时输出语种/说话人/情绪|["']元数据["']|["']摘要["']|"""
            r"""["']srt_format["']|["']subtitle_extract["']"""
        ),
    ),
    # 防回潮：结果页媒体 type/别名 + 问答承诺针须走 media pack
    (
        "media_result_type_alias_hard",
        re.compile(
            r"""["']keyframes["']\s*:\s*["']image_timeline["']|"""
            r"""["']subtitle["']\s*:\s*["']subtitle_timeline["']|"""
            r"""["']image_timeline["']\s*,\s*["']subtitle_timeline["']|"""
            r"""RESULT_DASHBOARD_SECTION_TYPES\s*=\s*frozenset\([\s\S]*?image_timeline"""
        ),
    ),
    (
        "product_zh_qa_commit",
        re.compile(
            r"""["']交互式问答["']|["']对报告追问["']|["']侧栏问答["']|"""
            r"""["']问答 Skill["']|["']问答技能["']|["']grounded_qa["']|"""
            r"""["']AD-004["']"""
        ),
    ),
    # 防回潮：声学嵌套字段 / 字面 FR-SPEECH 回落须走 pack / _ac_label
    (
        "media_acoustic_nested_hard",
        re.compile(
            r"""["']speaker_count_estimate["']\s*,\s*["']emotion_tendency["']|"""
            r"""or\s+["']FR-SPEECH["']"""
        ),
    ),
    # 防回潮：视频扩展名白名单 / 角色 enrich 断言针须走 media_pack
    (
        "media_ext_whitelist_hard",
        re.compile(
            r"""\["mp4",\s*"avi",\s*"mkv",\s*"mov"\]|"""
            r"""\['mp4',\s*'avi',\s*'mkv',\s*'mov'\]"""
        ),
    ),
    (
        "media_enrich_assert_hard",
        re.compile(
            r"""["']result\.contains["']\s*,\s*["']text["']\s*:\s*["']srt["']|"""
            r"""["']syllable_density["']|["']speaker_count["']|["']wpm_zh["']|"""
            r"""["']keyframe_density_ok["']|["']scene_changes["']"""
        ),
    ),
    # 防回潮：vision strengthen / input-only interval / fix_plan image_timeline 须走 pack
    (
        "media_vision_strengthen_hard",
        re.compile(
            r"""["']result\.contains["']\s*,\s*["']text["']\s*:\s*["']keyframes["']|"""
            r"""["']interval_sec["']\s*,\s*["']interval_seconds["']\s*,\s*["']interval["']|"""
            r"""["']segment_tags["']\s*,\s*["']scene_tags["']|"""
            r"""["']image_timeline["']\s*,\s*["']skill_alias_not_canonical["']"""
        ),
    ),
    # 防回潮：抽帧默认秒 / interval_tokens 硬兜底须走 media_pack_true_test YAML
    (
        "media_interval_fallback_hard",
        re.compile(
            r"""or\s*\(\s*["']5s["']|"""
            r"""default_interval_sec\s*=\s*5\b|"""
            r"""or\s+5\s*\)|"""
            r"""interval_tokens["']?\s*:\s*\[\s*["']5s["']"""
        ),
    ),
)

_SCAN_GLOBS = ("factory_*.py", "prd_quality_gate.py", "true_test_*.py", "app_page_skill_inject.py")


def _iter_scan_files() -> Iterable[Path]:
    if not HARNESS_EXEC.is_dir():
        return
    seen = set()
    for pattern in _SCAN_GLOBS:
        for path in HARNESS_EXEC.glob(pattern):
            if path.is_file() and path not in seen:
                seen.add(path)
                yield path


def _rel(path: Path) -> str:
    try:
        return str(path.relative_to(WORKSPACE)).replace("\\", "/")
    except ValueError:
        return str(path)


def collect_hits() -> List[str]:
    """收集债务命中，格式 ``relpath:lineno:code``（稳定排序）。"""
    hits: List[str] = []
    for path in _iter_scan_files():
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for i, line in enumerate(lines, 1):
            stripped = line.lstrip()
            # 纯注释行仍计入 product_zh / embed（模板常在三引号内；注释也算可见债务提示）
            for code, rx in _RULES:
                if rx.search(line):
                    # 跳过本文件自描述 docstring 里的规则枚举（若将来拷入）
                    if "check_harness_media_pack_debt" in stripped:
                        continue
                    hits.append(f"{_rel(path)}:{i}:{code}")
    return sorted(set(hits))


def _load_baseline() -> List[str]:
    if not BASELINE.is_file():
        return []
    out: List[str] = []
    for line in BASELINE.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s and not s.startswith("#"):
            out.append(s)
    return out


def _write_baseline(hits: List[str]) -> None:
    BASELINE.parent.mkdir(parents=True, exist_ok=True)
    header = (
        "# harness media-pack debt baseline (ratchet)\n"
        "# SSOT: docs/architecture/plans/harness-media-pack-decouple.md\n"
        "# format: relpath:lineno:code — only shrink; --write-baseline on debt-down PRs\n"
    )
    BASELINE.write_text(header + "\n".join(hits) + ("\n" if hits else ""), encoding="utf-8")


def main(argv: List[str] | None = None) -> int:
    """CLI。

    Args:
        argv: 可选参数列表。
    """
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ci", action="store_true", help="ratchet: fail on hits not in baseline")
    ap.add_argument(
        "--write-baseline",
        action="store_true",
        help="rewrite baseline to current hits (debt-down commits only)",
    )
    args = ap.parse_args(argv)

    hits = collect_hits()
    if args.write_baseline:
        _write_baseline(hits)
        print(f"Wrote {len(hits)} hits → {_rel(BASELINE)}")
        return 0

    print(f"harness media-pack debt hits: {len(hits)}")
    by_code: dict[str, int] = {}
    for h in hits:
        code = h.rsplit(":", 1)[-1]
        by_code[code] = by_code.get(code, 0) + 1
    for code, n in sorted(by_code.items()):
        print(f"  {code}: {n}")

    if not args.ci:
        for h in hits[:30]:
            print(f"  - {h}")
        if len(hits) > 30:
            print(f"  … {len(hits) - 30} more")
        print("OK (inventory only; pass --ci for ratchet)")
        return 0

    baseline = set(_load_baseline())
    if not baseline and hits:
        print(
            f"FAIL: missing baseline {_rel(BASELINE)}; "
            "run with --write-baseline once after review"
        )
        return 1
    new = sorted(set(hits) - baseline)
    gone = sorted(baseline - set(hits))
    if gone:
        print(f"note: {len(gone)} baseline hits cleared (debt down) — refresh baseline in same PR")
    if new:
        print(f"FAIL: {len(new)} new media-pack debt hit(s) in harness (ratchet):")
        for h in new[:40]:
            print(f"  + {h}")
        if len(new) > 40:
            print(f"  … {len(new) - 40} more")
        print("Fix or move to pack; do not grow harness vertical media logic.")
        return 1
    print(f"OK: ratchet clean ({len(hits)} grandfathered; 0 new)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
