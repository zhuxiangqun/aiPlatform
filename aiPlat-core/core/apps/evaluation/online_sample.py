"""Online eval sampling — measured JSONL, never invent pass rates.

默认关闭：``outcome_log_enabled()`` 为 False 时 ``summarize`` 恒
``available=False``，``maybe_record`` 空操作。开启后写入
``$AIPLAT_HOME/org/online_sample/samples.jsonl``（可用 env 覆盖）。

样本不足 ``min_samples`` 时仍 ``available=False``（禁发明通过率）。
值班板经 ``summarize_online_samples`` 折叠；``accuracy_claim`` 永不打开。

Env / 配置：
  - ``AIPLAT_ONLINE_SAMPLE_ENABLED=1`` — 开启采样
  - ``AIPLAT_ONLINE_SAMPLE_RATE`` — 0..1，默认 0.1
  - ``AIPLAT_ONLINE_SAMPLE_DIR`` — JSONL 目录
  - ``AIPLAT_ONLINE_SAMPLE_WINDOW_DAYS`` — 窗口天，默认 30
  - ``AIPLAT_ONLINE_SAMPLE_MIN_SAMPLES`` — 最小样本，默认 5
  - ``AIPLAT_ONLINE_SAMPLE_CONFIG`` — 可选 YAML（覆盖上述键）
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

logger = logging.getLogger(__name__)

_DEFAULT_RATE = 0.1
_DEFAULT_WINDOW_DAYS = 30.0
_DEFAULT_MIN_SAMPLES = 5


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _load_yaml_config() -> Dict[str, Any]:
    """Load optional online_sample YAML override.

    Returns:
        扁平配置 dict；缺文件/解析失败返回空 dict。
    """
    raw = (os.getenv("AIPLAT_ONLINE_SAMPLE_CONFIG") or "").strip()
    if not raw:
        try:
            from core.utils.paths import get_aiplat_home

            cand = Path(get_aiplat_home()) / "org" / "online_sample.yaml"
        except Exception:
            cand = None
        if cand is None or not cand.is_file():
            return {}
        path = cand
    else:
        path = Path(raw).expanduser()
    if not path.is_file():
        return {}
    try:
        import yaml

        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        return dict(data) if isinstance(data, dict) else {}
    except Exception:
        logger.debug("online_sample YAML load failed", exc_info=True)
        return {}


def _cfg() -> Dict[str, Any]:
    """合并 YAML 与 env（env 优先于 YAML 对标量开关）。"""
    cfg = _load_yaml_config()
    out = dict(cfg)
    en = (os.getenv("AIPLAT_ONLINE_SAMPLE_ENABLED") or "").strip()
    if en:
        out["enabled"] = en.lower() in ("1", "true", "yes", "on")
    rate = (os.getenv("AIPLAT_ONLINE_SAMPLE_RATE") or "").strip()
    if rate:
        try:
            out["sample_rate"] = float(rate)
        except ValueError:
            logger.debug("ignore invalid AIPLAT_ONLINE_SAMPLE_RATE=%r", rate)
    window = (os.getenv("AIPLAT_ONLINE_SAMPLE_WINDOW_DAYS") or "").strip()
    if window:
        try:
            out["window_days"] = float(window)
        except ValueError:
            logger.debug("ignore invalid AIPLAT_ONLINE_SAMPLE_WINDOW_DAYS=%r", window)
    mins = (os.getenv("AIPLAT_ONLINE_SAMPLE_MIN_SAMPLES") or "").strip()
    if mins:
        try:
            out["min_samples"] = int(mins)
        except ValueError:
            logger.debug("ignore invalid AIPLAT_ONLINE_SAMPLE_MIN_SAMPLES=%r", mins)
    return out


def outcome_log_enabled() -> bool:
    """采样是否开启（默认 False）。

    Returns:
        True 仅当显式启用。
    """
    cfg = _cfg()
    if "enabled" in cfg:
        return bool(cfg["enabled"])
    return False


def sample_rate() -> float:
    """采样率 0..1。

    Returns:
        钳位后的采样率。
    """
    cfg = _cfg()
    try:
        rate = float(cfg.get("sample_rate", _DEFAULT_RATE))
    except (TypeError, ValueError):
        rate = _DEFAULT_RATE
    return max(0.0, min(1.0, rate))


def window_days() -> float:
    """汇总窗口（天）。

    Returns:
        窗口天数，至少 1。
    """
    cfg = _cfg()
    try:
        days = float(cfg.get("window_days", _DEFAULT_WINDOW_DAYS))
    except (TypeError, ValueError):
        days = _DEFAULT_WINDOW_DAYS
    return max(1.0, days)


def min_samples() -> int:
    """宣称 available 所需最小样本数。

    Returns:
        正整数最小样本。
    """
    cfg = _cfg()
    try:
        n = int(cfg.get("min_samples", _DEFAULT_MIN_SAMPLES))
    except (TypeError, ValueError):
        n = _DEFAULT_MIN_SAMPLES
    return max(1, n)


def online_sample_dir() -> Path:
    """JSONL 目录。

    Returns:
        目录 Path（未必已创建）。
    """
    env = (os.getenv("AIPLAT_ONLINE_SAMPLE_DIR") or "").strip()
    if env:
        return Path(env).expanduser()
    try:
        from core.utils.paths import get_aiplat_home

        return Path(get_aiplat_home()) / "org" / "online_sample"
    except Exception:
        return Path.home() / ".aiplat" / "org" / "online_sample"


def online_sample_jsonl_path() -> Path:
    """样本 JSONL 路径。

    Returns:
        ``samples.jsonl`` 完整路径。
    """
    return online_sample_dir() / "samples.jsonl"


def should_sample_run(run_id: str = "") -> bool:
    """确定性抽样：同一 run_id 稳定命中。

    Args:
        run_id: 运行 ID；空则用时间片伪随机（仍受 rate 约束）。

    Returns:
        是否应写入本条样本。
    """
    if not outcome_log_enabled():
        return False
    rate = sample_rate()
    if rate <= 0.0:
        return False
    if rate >= 1.0:
        return True
    key = (run_id or "").strip() or f"t:{int(time.time() // 60)}"
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
    bucket = int(digest[:8], 16) / 0xFFFFFFFF
    return bucket < rate


def _infer_success(context: Any) -> Optional[bool]:
    """从 context 推断成败；未知返回 None（仍可记样本但不计入成功率分子分母的成功侧）。"""
    if not isinstance(context, Mapping):
        return None
    if context.get("error"):
        return False
    if context.get("_agent_row_finalized") or context.get("_primary_skill_delivered"):
        return True
    if context.get("_require_review_incomplete"):
        return False
    return None


def maybe_record_online_sample(context: Any) -> None:
    """按配置抽样写入一条 JSONL；未开启或未命中则空操作。不得抛出。

    Args:
        context: ReAct/Pipeline context（Mapping）；非 Mapping 时忽略。
    """
    try:
        if not outcome_log_enabled():
            return None
        ctx: Mapping[str, Any] = context if isinstance(context, Mapping) else {}
        run_id = str(
            ctx.get("_run_id") or ctx.get("run_id") or ctx.get("trace_id") or ""
        ).strip()
        if not should_sample_run(run_id):
            return None
        success = _infer_success(ctx)
        row = {
            "ts": time.time(),
            "written_at": _now_iso(),
            "run_id": run_id or None,
            "agent_id": str(ctx.get("_agent_id") or ctx.get("agent_id") or "") or None,
            "success": success,
            "accuracy_claim": False,
        }
        path = online_sample_jsonl_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception:
        logger.debug("maybe_record_online_sample failed", exc_info=True)
    return None


def _read_rows(path: Path, *, since_ts: float) -> List[Dict[str, Any]]:
    if not path.is_file():
        return []
    rows: List[Dict[str, Any]] = []
    try:
        with path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if not isinstance(obj, dict):
                    continue
                ts = obj.get("ts")
                try:
                    ts_f = float(ts) if ts is not None else 0.0
                except (TypeError, ValueError):
                    ts_f = 0.0
                if ts_f < since_ts:
                    continue
                rows.append(obj)
    except OSError:
        logger.debug("online_sample read failed", exc_info=True)
    return rows


def summarize_online_samples() -> Dict[str, Any]:
    """汇总窗口内样本；不足最小数则 available=False。

    Returns:
        ``available`` / ``sampled`` / ``metrics`` / ``pass_rate`` /
        ``scorecard_status`` / ``accuracy_claim=False``。
    """
    base: Dict[str, Any] = {
        "available": False,
        "sampled": 0,
        "metrics": {},
        "pass_rate": None,
        "scorecard_status": "unavailable",
        "accuracy_claim": False,
        "enabled": outcome_log_enabled(),
        "window_days": window_days(),
        "min_samples": min_samples(),
        "jsonl": str(online_sample_jsonl_path()),
    }
    if not outcome_log_enabled():
        return base
    since = time.time() - window_days() * 86400.0
    rows = _read_rows(online_sample_jsonl_path(), since_ts=since)
    sampled = len(rows)
    base["sampled"] = sampled
    if sampled < min_samples():
        base["scorecard_status"] = "unavailable"
        return base

    known = [r for r in rows if isinstance(r.get("success"), bool)]
    if not known:
        # 有样本但无成败标记 → 不发明通过率
        base["available"] = True
        base["scorecard_status"] = "watch"
        base["metrics"] = {"online_sampled": float(sampled)}
        return base

    ok = sum(1 for r in known if r.get("success") is True)
    rate = ok / float(len(known))
    base["available"] = True
    base["pass_rate"] = rate
    base["metrics"] = {
        "online_pass_rate": rate,
        "online_sampled": float(sampled),
    }
    # 粗阈值：<0.5 block，<0.8 watch，否则 go（细阈值见 release_scorecard / duty_board）
    if rate < 0.5:
        base["scorecard_status"] = "block"
    elif rate < 0.8:
        base["scorecard_status"] = "watch"
    else:
        base["scorecard_status"] = "go"
    return base
