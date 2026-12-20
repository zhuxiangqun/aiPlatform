#!/usr/bin/env python3
"""Sync llm_profile.yaml model_capabilities coarse scores from LMArena Elo.

职责
----
按 model_arena_name_map.yaml 将 Arena Elo 映射为 reasoning_quality /
semantic_understanding，写入 YAML 种子（默认 dry-run）。

非目标
------
- 不改 weakness_areas / strength_areas / routing_rules
- 不进 core；不接 Eval claim 回写
- 不把未登记模型自动加入 model_capabilities
"""

from __future__ import annotations

import argparse
import csv
import io
import os
import re
import sys
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

try:
    import yaml
except ImportError:  # pragma: no cover
    print("PyYAML required: pip install pyyaml", file=sys.stderr)
    sys.exit(2)

_INFRA_ROOT = Path(__file__).resolve().parents[1]
_DEFAULT_PROFILE = _INFRA_ROOT / "config" / "infra" / "llm_profile.yaml"
_DEFAULT_MAP = _INFRA_ROOT / "config" / "infra" / "model_arena_name_map.yaml"
_DEFAULT_CACHE = Path(
    os.path.expanduser("~/.aiplat/cache/lmarena_history.csv")
)
_DEFAULT_CSV_URL = (
    "https://raw.githubusercontent.com/kevinschaul/"
    "lmarena-leaderboard-history/main/history.csv"
)

_RANKING_REF_RE = re.compile(
    r"^[ \t]*#\s*ranking_ref:\s*.*$", re.MULTILINE
)


def elo_to_reasoning_quality(elo: float) -> int:
    """Map Arena Elo to reasoning_quality 1–5.

    Args:
        elo: Arena score.

    Returns:
        Integer tier 1–5.
    """
    if elo >= 1400:
        return 5
    if elo >= 1350:
        return 4
    if elo >= 1280:
        return 3
    if elo >= 1200:
        return 2
    return 1


def _load_yaml(path: Path) -> Dict[str, Any]:
    with path.open(encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}
    return raw if isinstance(raw, dict) else {}


def fetch_or_load_csv(
    *,
    url: str,
    cache_path: Path,
    use_cache_only: bool = False,
) -> str:
    """Download Arena history CSV or read cache.

    Args:
        url: Raw CSV URL.
        cache_path: Local cache file.
        use_cache_only: If True, never hit the network.

    Returns:
        CSV text.
    """
    if use_cache_only:
        if not cache_path.is_file():
            raise FileNotFoundError(f"cache missing: {cache_path}")
        return cache_path.read_text(encoding="utf-8")

    try:
        req = urllib.request.Request(
            url, headers={"User-Agent": "aiPlat-arena-sync/1.0"}
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            text = resp.read().decode("utf-8", errors="replace")
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(text, encoding="utf-8")
        return text
    except Exception as exc:
        if cache_path.is_file():
            print(
                f"warn: fetch failed ({exc}); using cache {cache_path}",
                file=sys.stderr,
            )
            return cache_path.read_text(encoding="utf-8")
        raise


def parse_latest_arena_scores(
    csv_text: str,
) -> Tuple[str, Dict[str, float]]:
    """Parse newest date snapshot → model_name(lower) → score.

    Args:
        csv_text: Full history.csv body.

    Returns:
        (as_of_date, {model_lower: elo}).
    """
    reader = csv.DictReader(io.StringIO(csv_text))
    by_date: Dict[str, Dict[str, float]] = {}
    for row in reader:
        date = str(row.get("date") or "").strip()
        model = str(row.get("model") or "").strip()
        if not date or not model:
            continue
        try:
            score = float(str(row.get("score") or "").replace(",", ""))
        except ValueError:
            continue
        bucket = by_date.setdefault(date, {})
        # Prefer first occurrence; aliases may collide
        low = model.lower()
        if low not in bucket:
            bucket[low] = score
    if not by_date:
        raise ValueError("no Arena rows parsed from CSV")
    latest = max(by_date.keys())
    return latest, by_date[latest]


def resolve_arena_hit(
    aliases: List[str],
    scores: Mapping[str, float],
) -> Optional[Tuple[str, float]]:
    """First alias present in scores.

    Args:
        aliases: Candidate Arena names.
        scores: Lowercased name → Elo.

    Returns:
        (matched_name, elo) or None.
    """
    for alias in aliases:
        key = str(alias or "").strip().lower()
        if key and key in scores:
            return str(alias).strip(), float(scores[key])
    return None


def propose_scores(
    *,
    existing_rq: int,
    existing_su: int,
    elo: float,
    allow_downgrade: bool,
) -> Tuple[int, int, int]:
    """Compute final rq/su from Elo and existing seeds.

    Args:
        existing_rq: Current reasoning_quality.
        existing_su: Current semantic_understanding.
        elo: Arena Elo.
        allow_downgrade: If False, never lower existing rq/su.

    Returns:
        (proposed_rq_from_elo, final_rq, final_su).
    """
    proposed = elo_to_reasoning_quality(elo)
    if allow_downgrade:
        final_rq = proposed
        final_su = max(1, proposed)
    else:
        final_rq = max(int(existing_rq), proposed)
        final_su = max(int(existing_su), final_rq)
    return proposed, final_rq, final_su


def _model_block_span(text: str, model_name: str) -> Optional[Tuple[int, int]]:
    """Return [start, end) char span of a top-level model_capabilities entry."""
    # Match "  name:" at indent 2 under model_capabilities
    pat = re.compile(
        rf"(?m)^  ({re.escape(model_name)})\s*:(?:[ \t].*)?$"
    )
    m = pat.search(text)
    if not m:
        return None
    start = m.start()
    # Next sibling at same indent (2 spaces) that looks like a key, or section
    rest = text[m.end() :]
    nxt = re.search(r"(?m)^  [A-Za-z0-9_.:/-]+\s*:", rest)
    end = m.end() + (nxt.start() if nxt else len(rest))
    # Trim trailing blank lines belonging to next section carefully
    return start, end


def _upsert_int_field(block: str, field: str, value: int) -> str:
    """Replace or insert ``field: N`` inside a model YAML block."""
    pat = re.compile(rf"(?m)^(\s*){re.escape(field)}\s*:\s*\d+\s*$")
    m = pat.search(block)
    line = f"    {field}: {value}"
    if m:
        return block[: m.start()] + line + block[m.end() :]
    # Insert after model key line
    lines = block.splitlines(keepends=True)
    if not lines:
        return block
    return lines[0] + line + "\n" + "".join(lines[1:])


def _upsert_ranking_ref_comment(block: str, ref: str) -> str:
    """Insert or replace ``# ranking_ref: ...`` after the model key line."""
    comment = f"    # ranking_ref: {ref}"
    if _RANKING_REF_RE.search(block):
        return _RANKING_REF_RE.sub(comment, block, count=1)
    lines = block.splitlines(keepends=True)
    if not lines:
        return block
    # After first line (model key)
    return lines[0] + comment + "\n" + "".join(lines[1:])


def apply_patches_to_profile_text(
    text: str,
    patches: Mapping[str, Mapping[str, Any]],
) -> str:
    """Surgically update rq/su + ranking_ref comments; preserve rest.

    Args:
        text: Full llm_profile.yaml text.
        patches: model → {reasoning_quality, semantic_understanding, ranking_ref}.

    Returns:
        Updated file text.
    """
    out = text
    # Apply from end to start so offsets stay valid
    spans: List[Tuple[int, int, str]] = []
    for name, patch in patches.items():
        span = _model_block_span(out, name)
        if not span:
            print(f"warn: block not found for {name}", file=sys.stderr)
            continue
        start, end = span
        block = out[start:end]
        block = _upsert_int_field(
            block, "reasoning_quality", int(patch["reasoning_quality"])
        )
        block = _upsert_int_field(
            block, "semantic_understanding", int(patch["semantic_understanding"])
        )
        block = _upsert_ranking_ref_comment(block, str(patch["ranking_ref"]))
        spans.append((start, end, block))
    spans.sort(key=lambda t: t[0], reverse=True)
    for start, end, block in spans:
        out = out[:start] + block + out[end:]
    return out


def run_sync(
    *,
    profile_path: Path,
    map_path: Path,
    cache_path: Path,
    write: bool,
    allow_downgrade: bool,
    use_cache_only: bool,
) -> int:
    """Run Arena → YAML seed sync.

    Args:
        profile_path: llm_profile.yaml.
        map_path: model_arena_name_map.yaml.
        cache_path: CSV cache path.
        write: Persist changes when True.
        allow_downgrade: Allow lowering existing rq/su.
        use_cache_only: Skip network.

    Returns:
        Process exit code (0 ok).
    """
    name_map = _load_yaml(map_path)
    url = str(name_map.get("history_csv_url") or _DEFAULT_CSV_URL).strip()
    models_cfg = name_map.get("models") or {}
    if not isinstance(models_cfg, dict):
        print("error: models map invalid", file=sys.stderr)
        return 1

    csv_text = fetch_or_load_csv(
        url=url, cache_path=cache_path, use_cache_only=use_cache_only
    )
    as_of, scores = parse_latest_arena_scores(csv_text)
    print(f"Arena snapshot as_of={as_of} models={len(scores)}")

    profile = _load_yaml(profile_path)
    caps = profile.get("model_capabilities") or {}
    if not isinstance(caps, dict):
        print("error: model_capabilities missing", file=sys.stderr)
        return 1

    patches: Dict[str, Dict[str, Any]] = {}
    skipped: List[str] = []
    unchanged: List[str] = []

    for model_name, seed in caps.items():
        if not isinstance(seed, dict):
            skipped.append(f"{model_name}: invalid seed")
            continue
        entry = models_cfg.get(model_name)
        if entry is None:
            skipped.append(f"{model_name}: no map entry")
            continue
        if not isinstance(entry, dict):
            skipped.append(f"{model_name}: bad map entry")
            continue
        if entry.get("skip"):
            reason = entry.get("reason") or "skip"
            skipped.append(f"{model_name}: {reason}")
            continue
        aliases = list(entry.get("arena_aliases") or [])
        hit = resolve_arena_hit(aliases, scores)
        if not hit:
            skipped.append(f"{model_name}: no Arena alias hit")
            continue
        arena_name, elo = hit
        existing_rq = int(seed.get("reasoning_quality") or 1)
        existing_su = int(seed.get("semantic_understanding") or 1)
        proposed, final_rq, final_su = propose_scores(
            existing_rq=existing_rq,
            existing_su=existing_su,
            elo=elo,
            allow_downgrade=allow_downgrade,
        )
        ref = f"arena={arena_name} elo={elo:.0f} as_of={as_of}"
        if final_rq == existing_rq and final_su == existing_su:
            # Still refresh ranking_ref comment on --write
            unchanged.append(
                f"{model_name}: rq={final_rq} su={final_su} "
                f"(elo={elo:.0f}→proposed_rq={proposed}) {ref}"
            )
            patches[model_name] = {
                "reasoning_quality": final_rq,
                "semantic_understanding": final_su,
                "ranking_ref": ref,
                "_score_changed": False,
            }
            continue
        print(
            f"UPDATE {model_name}: rq {existing_rq}→{final_rq} "
            f"su {existing_su}→{final_su} ({ref}; proposed_rq={proposed})"
        )
        patches[model_name] = {
            "reasoning_quality": final_rq,
            "semantic_understanding": final_su,
            "ranking_ref": ref,
            "_score_changed": True,
        }

    print("---")
    print(f"patched={len(patches)} skipped={len(skipped)} score_unchanged={len(unchanged)}")
    for line in skipped:
        print(f"  skip  {line}")
    for line in unchanged:
        print(f"  keep  {line}")

    if not write:
        print("dry-run: pass --write to persist ranking_ref + score patches")
        return 0

    if not patches:
        print("nothing to write")
        return 0

    text = profile_path.read_text(encoding="utf-8")
    # Strip internal flags before apply
    apply_map = {
        k: {
            "reasoning_quality": v["reasoning_quality"],
            "semantic_understanding": v["semantic_understanding"],
            "ranking_ref": v["ranking_ref"],
        }
        for k, v in patches.items()
    }
    new_text = apply_patches_to_profile_text(text, apply_map)
    profile_path.write_text(new_text, encoding="utf-8")
    print(f"wrote {profile_path}")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entry.

    Args:
        argv: Optional argv override.

    Returns:
        Exit code.
    """
    p = argparse.ArgumentParser(
        description="Sync model_capabilities coarse scores from LMArena Elo"
    )
    p.add_argument(
        "--profile",
        type=Path,
        default=_DEFAULT_PROFILE,
        help="Path to llm_profile.yaml",
    )
    p.add_argument(
        "--map",
        type=Path,
        default=_DEFAULT_MAP,
        dest="map_path",
        help="Path to model_arena_name_map.yaml",
    )
    p.add_argument(
        "--cache",
        type=Path,
        default=_DEFAULT_CACHE,
        help="CSV cache path",
    )
    p.add_argument(
        "--write",
        action="store_true",
        help="Persist patches to llm_profile.yaml",
    )
    p.add_argument(
        "--allow-downgrade",
        action="store_true",
        help="Allow lowering existing reasoning_quality / semantic_understanding",
    )
    p.add_argument(
        "--cache-only",
        action="store_true",
        help="Do not fetch; require existing cache",
    )
    args = p.parse_args(argv)
    return run_sync(
        profile_path=args.profile,
        map_path=args.map_path,
        cache_path=args.cache,
        write=bool(args.write),
        allow_downgrade=bool(args.allow_downgrade),
        use_cache_only=bool(args.cache_only),
    )


if __name__ == "__main__":
    raise SystemExit(main())
