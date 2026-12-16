"""小朱答法金标评测 — 问句 + pageData(+近轮) → 必含/禁含 / 不定稿。

对标 code_review_gold：YAML 夹具落盘、CLI / CoreFacade / 评测中心可单独跑。
默认路径只走确定性答法（DOM/pageData 实况）与核对门，不调 LLM。
名词表/答法包词义短路已退役：词义题用 ``expect_none``。

生产调用方：CoreFacade.run_xiaozhu_answer_gold_eval、
scripts/eval_xiaozhu_answer_gold.py、platform apps/eval xiaozhu_answer_gold router、
scripts/verify_xiaozhu_acceptance.py。
"""

from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from core.harness.knowledge.domain_router import DomainRouter

logger = logging.getLogger(__name__)


def _safe_tenant(tenant_id: str = "") -> str:
    t = re.sub(r"[^a-zA-Z0-9_\-]", "_", (tenant_id or DomainRouter.default_tenant()).strip())[:64]
    return t or DomainRouter.default_tenant()


def _safe_case_id(case_id: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9_\-\u4e00-\u9fff]", "_", (case_id or "").strip())[:80]
    return s or "unnamed"


def default_gold_dir(tenant_id: str = "") -> Path:
    """运行时金标目录；租户隔离在 eval/tenants/{id}/xiaozhu_answer_gold/。

    Args:
        tenant_id: 租户 ID；空串用默认目录。
    """
    from core.utils.paths import get_aiplat_data_dir

    if not (tenant_id or "").strip():
        return Path(get_aiplat_data_dir("eval/xiaozhu_answer_gold"))
    return Path(get_aiplat_data_dir(f"eval/tenants/{_safe_tenant(tenant_id)}/xiaozhu_answer_gold"))


def reports_dir(tenant_id: str = "") -> Path:
    """评测报告 JSONL 目录。

    Args:
        tenant_id: 租户 ID。
    """
    from core.utils.paths import get_aiplat_data_dir

    tid = _safe_tenant(tenant_id) if (tenant_id or "").strip() else "default"
    return Path(get_aiplat_data_dir(f"eval/tenants/{tid}/xiaozhu_answer_gold_reports"))


def resolve_gold_dir(gold_dir: Optional[str] = None, tenant_id: str = "") -> Path:
    """解析金标目录；拒绝跳出 eval / workspace_seeds 根。

    Args:
        gold_dir: 显式目录；空则用默认。
        tenant_id: 租户 ID。
    """
    if not gold_dir:
        return default_gold_dir(tenant_id)
    from core.utils.paths import get_aiplat_data_dir

    candidate = Path(gold_dir).expanduser().resolve()
    roots: List[Path] = [Path(get_aiplat_data_dir("eval")).resolve()]
    try:
        seed = Path(__file__).resolve().parents[3] / "workspace_seeds" / "eval"
        if seed.is_dir():
            roots.append(seed.resolve())
    except Exception:
        logging.getLogger(__name__).debug(
            "xiaozhu gold_dir seed root probe skipped", exc_info=True
        )
    for root in roots:
        try:
            candidate.relative_to(root)
            return candidate
        except ValueError:
            continue
    raise ValueError(
        f"gold_dir not under allowed eval roots {roots}: {gold_dir!r}"
    )


@dataclass
class XiaozhuGoldCase:
    """单题夹具：确定性答法 / 不定稿（expect_none）或核对门。"""

    id: str
    mode: str = "guides"
    question: str = ""
    page_data: str = ""
    dialogue: str = ""
    description: str = ""
    expect_contains: List[str] = field(default_factory=list)
    forbid_contains: List[str] = field(default_factory=list)
    expect_none: bool = False
    # verify_gate
    answer: str = ""
    evidence: str = ""
    retry_answer: str = ""
    expect_ok: Optional[bool] = None
    expect_fallback: Optional[bool] = None
    expect_retried: Optional[bool] = None
    meta: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: Dict[str, Any], *, default_id: str = "") -> "XiaozhuGoldCase":
        """从 YAML/JSON dict 构造。

        Args:
            d: 夹具字段。
            default_id: 缺 id 时用文件名。
        """
        contains = d.get("expect_contains") or d.get("must_contain") or []
        forbid = d.get("forbid_contains") or d.get("must_not_contain") or []
        if isinstance(contains, str):
            contains = [contains]
        if isinstance(forbid, str):
            forbid = [forbid]
        expect_ok = d.get("expect_ok")
        if expect_ok is not None:
            expect_ok = bool(expect_ok)
        expect_fallback = d.get("expect_fallback")
        if expect_fallback is not None:
            expect_fallback = bool(expect_fallback)
        expect_retried = d.get("expect_retried")
        if expect_retried is not None:
            expect_retried = bool(expect_retried)
        known = {
            "id",
            "mode",
            "question",
            "page_data",
            "dialogue",
            "description",
            "expect_contains",
            "must_contain",
            "forbid_contains",
            "must_not_contain",
            "expect_none",
            "answer",
            "evidence",
            "retry_answer",
            "expect_ok",
            "expect_fallback",
            "expect_retried",
        }
        return cls(
            id=str(d.get("id") or default_id or "unnamed"),
            mode=str(d.get("mode") or "guides").strip().lower() or "guides",
            question=str(d.get("question") or ""),
            page_data=str(d.get("page_data") or ""),
            dialogue=str(d.get("dialogue") or ""),
            description=str(d.get("description") or ""),
            expect_contains=[str(x) for x in contains if str(x).strip()],
            forbid_contains=[str(x) for x in forbid if str(x).strip()],
            expect_none=bool(d.get("expect_none")),
            answer=str(d.get("answer") or ""),
            evidence=str(d.get("evidence") or ""),
            retry_answer=str(d.get("retry_answer") or ""),
            expect_ok=expect_ok,
            expect_fallback=expect_fallback,
            expect_retried=expect_retried,
            meta={k: v for k, v in d.items() if k not in known},
        )


def persist_eval_report(result: Dict[str, Any], *, tenant_id: str = "") -> Optional[str]:
    """追加一条 JSONL 报告；不改金标。

    Args:
        result: 评测结果。
        tenant_id: 租户 ID。
    """
    try:
        out_dir = reports_dir(tenant_id)
        out_dir.mkdir(parents=True, exist_ok=True)
        ts = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        path = out_dir / "runs.jsonl"
        slim = {k: v for k, v in result.items() if k != "cases"}
        slim["case_ids"] = [
            c.get("id") for c in (result.get("cases") or []) if isinstance(c, dict)
        ]
        slim["written_at"] = ts
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(slim, ensure_ascii=False) + "\n")
        return str(path)
    except Exception as e:
        logger.debug("persist_xiaozhu_eval_report skipped: %s", e, exc_info=True)
        return None


def list_eval_reports(*, tenant_id: str = "", limit: int = 20) -> List[Dict[str, Any]]:
    """列出已落盘报告。

    Args:
        tenant_id: 租户 ID。
        limit: 条数上限。
    """
    path = reports_dir(tenant_id) / "runs.jsonl"
    if not path.is_file():
        return []
    rows: List[Dict[str, Any]] = []
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    except OSError:
        return []
    return rows[-max(1, min(int(limit or 20), 100)) :]


def _read_gold_cases_from_dir(root: Path) -> List[XiaozhuGoldCase]:
    if not root.is_dir():
        return []
    cases: List[XiaozhuGoldCase] = []
    for path in sorted(root.iterdir()):
        if path.suffix.lower() not in (".yaml", ".yml", ".json") or path.name.startswith("_"):
            continue
        if path.name.upper() == "README.MD" or path.name.lower() == "readme.md":
            continue
        try:
            text = path.read_text(encoding="utf-8")
            if path.suffix.lower() == ".json":
                data = json.loads(text)
            else:
                import yaml

                data = yaml.safe_load(text)
            if data is None:
                continue
            if isinstance(data, list):
                for i, item in enumerate(data):
                    if isinstance(item, dict):
                        cases.append(
                            XiaozhuGoldCase.from_dict(item, default_id=f"{path.stem}_{i}")
                        )
            elif isinstance(data, dict):
                if isinstance(data.get("cases"), list):
                    for i, item in enumerate(data["cases"]):
                        if isinstance(item, dict):
                            cases.append(
                                XiaozhuGoldCase.from_dict(
                                    item, default_id=f"{path.stem}_{i}"
                                )
                            )
                else:
                    cases.append(XiaozhuGoldCase.from_dict(data, default_id=path.stem))
        except Exception as e:
            logger.warning("skip xiaozhu gold file %s: %s", path, e, exc_info=True)
    by_id: Dict[str, XiaozhuGoldCase] = {}
    for c in cases:
        cid = str(c.id or "").strip()
        if cid:
            by_id[cid] = c
    return list(by_id.values()) if by_id else cases


def _workspace_seed_gold_dir() -> Optional[Path]:
    try:
        seed = (
            Path(__file__).resolve().parents[3]
            / "workspace_seeds"
            / "eval"
            / "xiaozhu_answer_gold"
        )
        return seed if seed.is_dir() else None
    except Exception:
        return None


def load_gold_cases(
    gold_dir: Optional[str] = None, *, tenant_id: str = ""
) -> List[XiaozhuGoldCase]:
    """加载 YAML/JSON 金标题。

    Args:
        gold_dir: 显式目录。
        tenant_id: 租户 ID。
    """
    root = resolve_gold_dir(gold_dir, tenant_id)
    cases = _read_gold_cases_from_dir(root)
    if cases or gold_dir:
        return cases
    seed = _workspace_seed_gold_dir()
    if seed is not None:
        cases = _read_gold_cases_from_dir(seed)
        if cases:
            logger.info(
                "xiaozhu gold empty at %s; using workspace seeds %s", root, seed
            )
            return cases
    legacy = default_gold_dir("")
    if legacy.resolve() != root.resolve():
        cases = _read_gold_cases_from_dir(legacy)
        if cases:
            logger.info("xiaozhu gold empty at %s; using legacy %s", root, legacy)
            return cases
    return []


def _missing_contains(text: str, needles: Sequence[str]) -> List[str]:
    return [n for n in needles if n and n not in (text or "")]


def _forbidden_hits(text: str, needles: Sequence[str]) -> List[str]:
    return [n for n in needles if n and n in (text or "")]


def score_guides_case(case: XiaozhuGoldCase) -> Dict[str, Any]:
    """跑 try_answer_from_page_guides 并核对必含/禁含/不定稿。

    Args:
        case: 金标题。
    """
    from core.apps.digital_human.service.page_guides import try_answer_from_page_guides

    ans = try_answer_from_page_guides(
        case.question, case.page_data, dialogue=case.dialogue
    )
    row: Dict[str, Any] = {
        "id": case.id,
        "mode": "guides",
        "description": case.description,
        "answer": ans,
        "ok": False,
        "reason": "",
    }
    if case.expect_none:
        if ans is None or not str(ans).strip():
            row["ok"] = True
            row["reason"] = "expect_none"
            return row
        row["reason"] = "expected_none_got_answer"
        return row
    if ans is None or not str(ans).strip():
        row["reason"] = "no_guide_answer"
        return row
    text = str(ans)
    miss = _missing_contains(text, case.expect_contains)
    bad = _forbidden_hits(text, case.forbid_contains)
    if miss or bad:
        row["reason"] = "assert_fail"
        row["missing"] = miss
        row["forbidden_hits"] = bad
        return row
    row["ok"] = True
    row["reason"] = "pass"
    return row


def score_verify_gate_case(case: XiaozhuGoldCase) -> Dict[str, Any]:
    """跑答链核对门。

    Args:
        case: 金标题。
    """
    from core.apps.digital_human.service.answer_chain import apply_answer_verify_gate

    out = apply_answer_verify_gate(
        question=case.question,
        answer=case.answer,
        page_data=case.page_data,
        evidence=case.evidence,
        retry_answer=case.retry_answer or None,
    )
    row: Dict[str, Any] = {
        "id": case.id,
        "mode": "verify_gate",
        "description": case.description,
        "ok": False,
        "reason": "",
        "gate": {
            "ok": out.get("ok"),
            "used_fallback": out.get("used_fallback"),
            "retried": out.get("retried"),
            "final_answer": (out.get("final_answer") or "")[:400],
        },
    }
    fails: List[str] = []
    if case.expect_ok is not None and bool(out.get("ok")) != case.expect_ok:
        fails.append(f"expect_ok={case.expect_ok} got={out.get('ok')}")
    if case.expect_fallback is not None and bool(out.get("used_fallback")) != case.expect_fallback:
        fails.append(f"expect_fallback={case.expect_fallback} got={out.get('used_fallback')}")
    if case.expect_retried is not None and bool(out.get("retried")) != case.expect_retried:
        fails.append(f"expect_retried={case.expect_retried} got={out.get('retried')}")
    final = str(out.get("final_answer") or "")
    miss = _missing_contains(final, case.expect_contains)
    bad = _forbidden_hits(final, case.forbid_contains)
    if miss:
        fails.append(f"missing={miss}")
    if bad:
        fails.append(f"forbidden={bad}")
    if fails:
        row["reason"] = "; ".join(fails)
        return row
    row["ok"] = True
    row["reason"] = "pass"
    return row


def score_case(case: XiaozhuGoldCase) -> Dict[str, Any]:
    """按 mode 分发计分。

    Args:
        case: 金标题。
    """
    mode = (case.mode or "guides").strip().lower()
    if mode == "verify_gate":
        return score_verify_gate_case(case)
    if mode != "guides":
        return {
            "id": case.id,
            "mode": mode,
            "ok": False,
            "reason": f"unknown_mode:{mode}",
        }
    return score_guides_case(case)


def run_xiaozhu_answer_gold_eval(
    *,
    gold_dir: Optional[str] = None,
    case_ids: Optional[Sequence[str]] = None,
    limit: int = 0,
    tenant_id: str = "",
    persist: bool = True,
) -> Dict[str, Any]:
    """跑小朱答法金标（确定性，无 LLM）。

    Args:
        gold_dir: 金标目录。
        case_ids: 过滤题 id。
        limit: 最多评几题；0=全部。
        tenant_id: 租户 ID。
        persist: 是否写 JSONL。
    """
    t0 = time.time()
    try:
        root = resolve_gold_dir(gold_dir, tenant_id)
    except ValueError as e:
        return {
            "ok": False,
            "reason": str(e),
            "case_count": 0,
            "scored_count": 0,
            "pass_count": 0,
            "fail_count": 0,
            "pass_rate": 0.0,
            "cases": [],
            "gold_dir": gold_dir or "",
            "tip": (
                "python3 scripts/eval_xiaozhu_answer_gold.py --install-seeds"
                + (f" --tenant-id {tenant_id}" if tenant_id else "")
            ),
        }

    cases = load_gold_cases(str(root) if gold_dir else None, tenant_id=tenant_id)
    # load_gold_cases with explicit gold_dir=None uses resolve + seed fallback;
    # when gold_dir was given via resolve above, re-read that root.
    if gold_dir:
        cases = _read_gold_cases_from_dir(root)
    elif not cases:
        cases = load_gold_cases(None, tenant_id=tenant_id)

    if case_ids:
        want = {str(x).strip() for x in case_ids if str(x).strip()}
        cases = [c for c in cases if c.id in want]
    if limit and limit > 0:
        cases = cases[: int(limit)]

    if not cases:
        return {
            "ok": False,
            "reason": "no_cases",
            "case_count": 0,
            "scored_count": 0,
            "pass_count": 0,
            "fail_count": 0,
            "pass_rate": 0.0,
            "cases": [],
            "gold_dir": str(root),
            "tip": (
                "python3 scripts/eval_xiaozhu_answer_gold.py --install-seeds"
                + (f" --tenant-id {tenant_id}" if tenant_id else "")
            ),
            "elapsed_sec": round(time.time() - t0, 3),
        }

    scored: List[Dict[str, Any]] = []
    for c in cases:
        try:
            scored.append(score_case(c))
        except Exception as e:
            logger.exception("xiaozhu gold case %s failed", c.id)
            scored.append(
                {
                    "id": c.id,
                    "mode": c.mode,
                    "ok": False,
                    "reason": f"exception:{e}",
                }
            )

    pass_count = sum(1 for r in scored if r.get("ok"))
    fail_count = len(scored) - pass_count
    pass_rate = round(pass_count / len(scored), 4) if scored else 0.0
    out: Dict[str, Any] = {
        "ok": fail_count == 0,
        "reason": "all_pass" if fail_count == 0 else "case_failures",
        "case_count": len(scored),
        "scored_count": len(scored),
        "pass_count": pass_count,
        "fail_count": fail_count,
        "pass_rate": pass_rate,
        "cases": scored,
        "gold_dir": str(root),
        "tenant_id": tenant_id or "",
        "elapsed_sec": round(time.time() - t0, 3),
        "accuracy_claim": False,
        "profile": "guides_match_only",
    }
    if persist:
        path = persist_eval_report(out, tenant_id=tenant_id)
        if path:
            out["report_path"] = path
    return out
