"""experience_feedback.py — L2 经验回写链路（gotchas 登记 → 两次验证 → 升级）。

HarnessEval × SBA 落地（docs/archive/sba-harnesseval-执行评测双闭环.md §5.5）：
评测失败不再止于"扣分"，而是按 ratchet 哲学沉淀为可升级的经验：

  register_failure(登记) ──▶ pending
      │                           │ record_verification(success) ×2（独立案例）
      ▼                           ▼
  confidence<0.7 拒绝          promoted（低风险自动 / 高风险 require_review 待人工确认）
      │
      └── record_verification(fail) ×2 ──▶ rejected

设计要点（对应 §5.5 实施边界）：
- 记录失败是安全的（gotchas = 可逆日志）：register 永远不失败（仅低置信度拒收）；
- 改写知识是不安全的：升级只生成 promote_draft + 可粘贴守卫 stub（arch_guard/eslint/pytest），不自动改写 SKILL.md/AGENT.md；
- 两次独立验证：同 case_id 重复验证不计数（防刷），连续 2 次失败判定经验无效（rejected）；
- 兜底门槛：MIN_CONFIDENCE=0.7（低于只提示不登记）；risk=high 升级需人工确认（require_review）。
- Lauren 对齐：纠偏默认沉淀为会报错的检查草案，散文只作辅。

用法（Python）:
    from governance.experience_feedback import register_failure, record_verification, status
    register_failure("rag-groundedness-missing-source", "RAG 回答缺失检索来源", source="evidence_tree", confidence=0.9)

用法（CLI）:
    python3 aiPlat-platform/governance/experience_feedback/experience_feedback.py \
        --register --rule <rule_id> --content "<描述>" [--source x] [--confidence 0.9] [--risk low|high]
    python3 .../experience_feedback.py --verify --rule <rule_id> --case <case_id> --outcome success|fail
    python3 .../experience_feedback.py --status [--rule <rule_id>]
    python3 .../experience_feedback.py --promote --rule <rule_id> [--confirm]   # 高风险需 --confirm

存储：JSON 文件（环境变量 AIPLAT_EXPERIENCE_FILE 指定；默认 $AIPLAT_HOME/experience_feedback.json）。
"""
from __future__ import annotations
from core.utils.paths import get_aiplat_home, get_aiplat_data_dir

import json
import os
import sys
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional

MIN_CONFIDENCE = 0.7      # 低于此置信度的失败只提示、不登记（§5.5.3 兜底①）
PROMOTE_THRESHOLD = 2     # 两次独立验证成功才固化（SBA 原则 14）
FAIL_LIMIT = 2            # 连续 2 次验证失败 → 经验无效（rejected）

STATUS_PENDING = "pending"
STATUS_PROMOTED = "promoted"
STATUS_REJECTED = "rejected"

VALID_RISKS = ("low", "high")

# Map envelope confidence → float for MIN_CONFIDENCE gate
_ENVELOPE_CONF_FLOAT = {"measured": 1.0, "derived": 0.85, "speculative": 0.5}


def _attach_register_envelope(
    content: str,
    source: str,
    *,
    evidence_envelope: Optional[Dict[str, Any]] = None,
    evidence: Optional[List[Dict[str, Any]]] = None,
    limitations: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Force Evidence Envelope on register (via CoreFacade; demote fake confirmed)."""
    if isinstance(evidence_envelope, dict) and evidence_envelope:
        issue: Dict[str, Any] = {
            "description": content,
            "source": source,
            "evidence_envelope": evidence_envelope,
        }
    else:
        ev = list(evidence or [])
        if not ev:
            ev = [{
                "type": "log",
                "ref": f"experience:{source or 'manual'}",
                "snippet": (content or "")[:200],
            }]
        lim = list(limitations or [])
        if not lim:
            lim = [
                "experience_feedback registration; not auto-written to SKILL.md/AGENT.md",
                "promote only after two independent verifications",
            ]
        issue = {
            "description": content,
            "source": source,
            "evidence_envelope": {
                "status": "suspected",
                "confidence": "derived",
                "evidence": ev,
                "limitations": lim,
                "next_check": "record_verification with independent case_id ×2 before promote",
            },
        }
    try:
        from core.api.core_facade import attach_evidence_envelopes

        out = attach_evidence_envelopes([issue], run_id=f"experience:{source or 'manual'}")
        issues = out.get("issues") or []
        if issues and isinstance(issues[0], dict):
            env = issues[0].get("evidence_envelope")
            if isinstance(env, dict) and env:
                return env
    except Exception:
        pass  # noqa: fall through to local normalize if core unavailable
    # Offline fallback (tests without full core import): keep derived + evidence
    raw = issue.get("evidence_envelope") if isinstance(issue.get("evidence_envelope"), dict) else {}
    return {
        "status": str(raw.get("status") or "suspected"),
        "confidence": str(raw.get("confidence") or "derived"),
        "evidence": list(raw.get("evidence") or []),
        "limitations": list(raw.get("limitations") or [
            "experience_feedback registration; offline envelope fallback",
        ]),
        "next_check": str(raw.get("next_check") or "record_verification ×2"),
    }


def _publish_promoted_to_team_brain(rec: Dict[str, Any]) -> None:
    """Best-effort: promoted gotcha → Team Brain shared_memory（跨 Agent Auto-Recall）。"""
    try:
        from core.api.core_facade import publish_team_brain_manual

        rule_id = str(rec.get("rule_id") or rec.get("id") or "experience")
        summary = str(rec.get("content") or rec.get("promote_draft") or "").strip()
        if not summary:
            return
        publish_team_brain_manual(
            title=f"experience:{rule_id}",
            summary=summary[:800],
            source_agent=str(rec.get("source") or "experience_feedback"),
            keywords=[rule_id] if rule_id else None,
        )
    except Exception:
        pass  # noqa: experience store must not fail if core unavailable


def _default_path() -> str:
    """默认存储路径：AIPLAT_EXPERIENCE_FILE > $AIPLAT_HOME/experience_feedback.json > ~/.aiplat/..."""
    env = os.environ.get("AIPLAT_EXPERIENCE_FILE")
    if env:
        return env
    home = get_aiplat_home()
    return os.path.join(home, "experience_feedback.json")


@dataclass
class Experience:
    """一条经验（gotcha）。id 唯一；rule_id 为同类失败的聚合键。"""
    rule_id: str
    content: str
    source: str = "manual"
    confidence: float = 1.0
    risk: str = "low"
    id: str = field(default_factory=lambda: f"exp-{int(time.time()*1000)}")
    status: str = STATUS_PENDING
    verify_count: int = 0
    verify_events: List[Dict[str, str]] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    updated_at: str = field(default_factory=lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    promoted_at: Optional[str] = None
    promote_draft: Optional[str] = None
    guard_kind: Optional[str] = None  # arch_guard | eslint | constitution_pytest
    patch_stub: Optional[str] = None  # 可粘贴进对应守卫文件的草案（人工合入）
    require_review: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """to_dict。
        """
        return asdict(self)


def _infer_guard_kind(rule_id: str, content: str) -> str:
    """按 rule/正文启发式选择守卫种类（不自动合入，仅草案）。

    Args:
        rule_id: 经验聚合键。
        content: 失败描述。

    Returns:
        arch_guard | eslint | constitution_pytest
    """
    blob = f"{rule_id} {content}".lower()
    # 用窄关键词；裸 "import" 会误伤 "imported harness" 等 arch 叙述
    if any(
        k in blob
        for k in (
            "eslint",
            "frontend",
            "tsx",
            "coreapi",
            "vite",
            "no-restricted-imports",
            "services/coreapi",
        )
    ):
        return "eslint"
    if any(k in blob for k in ("constitution", "pytest", "kernel_agnostic", "test_")):
        return "constitution_pytest"
    return "arch_guard"


def build_guard_promote_stub(rule_id: str, content: str) -> Dict[str, str]:
    """生成 promote 时的守卫草案（kind + 可粘贴 stub）。

    Args:
        rule_id: 经验聚合键。
        content: 失败描述（写入 message）。

    Returns:
        dict with guard_kind, patch_stub, promote_draft
    """
    kind = _infer_guard_kind(rule_id, content)
    safe_id = "".join(c if c.isalnum() or c in "-_" else "-" for c in rule_id).strip("-") or "gotcha"
    msg = (content or rule_id).replace('"', "'")[:200]
    if kind == "eslint":
        stub = (
            "// eslint.config.js — no-restricted-imports / no-restricted-syntax stub\n"
            f"// rule_id: {rule_id}\n"
            "{\n"
            "  rules: {\n"
            "    'no-restricted-syntax': ['error', {\n"
            f"      selector: 'TODO_AST_SELECTOR_FOR_{safe_id}',\n"
            f"      message: '{msg} — fix root cause; do not patch around the lint.',\n"
            "    }],\n"
            "  },\n"
            "}\n"
        )
    elif kind == "constitution_pytest":
        stub = (
            f"# tests/constitution/test_{safe_id.replace('-', '_')}.py stub\n"
            "def test_gotcha_does_not_regress():\n"
            f"    # TODO: assert production code no longer exhibits: {msg}\n"
            "    assert False, 'wire real assertion before merge'\n"
        )
    else:
        stub = (
            f"  - id: gotcha_{safe_id}\n"
            '    section: "§gotcha"\n'
            '    section_name: "Experience Feedback Promote"\n'
            "    level: error\n"
            "    check:\n"
            "      type: grep_forbidden\n"
            f'      pattern: "TODO_PATTERN_FOR_{safe_id}"\n'
            '      paths: ["aiPlat-core"]\n'
            '      exclude: ["__pycache__", "tests/"]\n'
            f'    message: "{msg} — fix root cause path; do not add prose-only CLAUDE.md line"\n'
        )
    draft = (
        f"「{rule_id}」——{content}\n"
        f"guard_kind={kind}\n"
        f"—— patch_stub below（人工粘贴到对应守卫；禁止只写进 SKILL.md）——\n"
        f"{stub}"
    )
    return {"guard_kind": kind, "patch_stub": stub, "promote_draft": draft}


class ExperienceStore:
    """JSON 文件持久化的经验注册表。"""

    def __init__(self, path: Optional[str] = None):
        """初始化。

        Args:
            path: 路径。
        """
        self.path = path or _default_path()

    def _load(self) -> List[Dict[str, Any]]:
        if not os.path.exists(self.path):
            return []
        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, list) else []
        except (json.JSONDecodeError, OSError):
            return []

    def _save(self, records: List[Dict[str, Any]]) -> None:
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        tmp = f"{self.path}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)

    # ── 状态机 ──
    def register_failure(
        self,
        rule_id: str,
        content: str,
        source: str = "manual",
        confidence: float = 1.0,
        risk: str = "low",
        *,
        evidence_envelope: Optional[Dict[str, Any]] = None,
        evidence: Optional[List[Dict[str, Any]]] = None,
        limitations: Optional[List[str]] = None,
        harness_change: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """登记失败经验 → pending。置信度低于门槛拒绝；同 rule_id 已存在则合并证据。

        Args:
            rule_id: rule 标识。
            content: content 参数。
            source: source 参数。
            confidence: confidence 参数。
            risk: risk 参数。
            evidence_envelope: evidence_envelope 参数。
            evidence: evidence 参数。
            limitations: limitations 参数。
            harness_change: 改哪一层；``AIPLAT_HARNESS_CHANGE_HARD=1`` 时非法/≥3 层拒收。
        """
        if risk not in VALID_RISKS:
            risk = "low"
        if confidence < MIN_CONFIDENCE:
            return {"registered": False, "reason": "confidence_below_threshold",
                    "threshold": MIN_CONFIDENCE, "confidence": confidence}

        env = _attach_register_envelope(
            content,
            source,
            evidence_envelope=evidence_envelope,
            evidence=evidence,
            limitations=limitations,
        )
        env_conf = str(env.get("confidence") or "speculative")
        env_float = float(_ENVELOPE_CONF_FLOAT.get(env_conf, 0.5))
        if env_conf == "speculative" and not env.get("evidence"):
            return {
                "registered": False,
                "reason": "envelope_speculative_no_evidence",
                "evidence_envelope": env,
            }
        if env_float < MIN_CONFIDENCE:
            return {
                "registered": False,
                "reason": "envelope_confidence_below_threshold",
                "threshold": MIN_CONFIDENCE,
                "confidence": env_float,
                "evidence_envelope": env,
            }

        records = self._load()
        existing = next((r for r in records if r.get("rule_id") == rule_id
                         and r.get("status") == STATUS_PENDING), None)
        if existing:
            # 同源失败再次出现：合并证据（source 去重追加）
            sources = existing.get("sources") or [existing.get("source")]
            if source not in sources:
                sources.append(source)
            existing["sources"] = sources
            existing["occurrences"] = existing.get("occurrences", 1) + 1
            existing["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            existing["evidence_envelope"] = env
            hc_warns: List[str] = []
            try:
                from core.api.core_facade import attach_harness_change

                hc_res = attach_harness_change(existing, harness_change)
                hc_warns = list(hc_res.get("warnings") or [])
                if hc_res.get("rejected"):
                    return {
                        "registered": False,
                        "reason": "harness_change_rejected",
                        "harness_change_warnings": hc_warns,
                    }
            except Exception:  # noqa: cleanup-best-effort
                if harness_change is None:
                    hc_warns = ["harness_change_missing"]
                    existing["harness_change_warnings"] = hc_warns
            self._save(records)
            out = {"registered": True, "id": existing["id"], "merged": True,
                   "occurrences": existing["occurrences"],
                   "evidence_envelope": env}
            if hc_warns:
                out["harness_change_warnings"] = hc_warns
            return out

        exp = Experience(rule_id=rule_id, content=content, source=source,
                         confidence=confidence, risk=risk)
        rec = exp.to_dict()
        rec["sources"] = [source]
        rec["occurrences"] = 1
        rec["evidence_envelope"] = env
        hc_warns: List[str] = []
        try:
            from core.api.core_facade import attach_harness_change

            hc_res = attach_harness_change(rec, harness_change)
            hc_warns = list(hc_res.get("warnings") or [])
            if hc_res.get("rejected"):
                return {
                    "registered": False,
                    "reason": "harness_change_rejected",
                    "harness_change_warnings": hc_warns,
                }
        except Exception:  # noqa: cleanup-best-effort
            if harness_change is None:
                hc_warns = ["harness_change_missing"]
                rec["harness_change_warnings"] = hc_warns
        records.append(rec)
        self._save(records)
        out = {"registered": True, "id": rec["id"], "merged": False,
               "evidence_envelope": env}
        if hc_warns:
            out["harness_change_warnings"] = hc_warns
        return out

    def record_verification(self, rule_id: str, case_id: str, outcome: str) -> Dict[str, Any]:
        """记录一次独立案例的验证结果。success 累计（同 case 不重复）；fail 重置累计。

        Args:
            rule_id: rule 标识。
            case_id: case 标识。
            outcome: outcome 参数。
        """
        if outcome not in ("success", "fail"):
            return {"error": f"invalid outcome: {outcome}"}

        records = self._load()
        rec = next((r for r in records if r.get("rule_id") == rule_id), None)
        if not rec:
            return {"error": f"rule not found: {rule_id}"}
        if rec.get("status") == STATUS_REJECTED:
            return {"error": "rule already rejected"}

        events = rec.get("verify_events", [])
        if any(e.get("case_id") == case_id for e in events):
            return {"verified": False, "duplicate_case": True, "id": rec["id"]}

        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        events.append({"case_id": case_id, "outcome": outcome, "at": now})
        rec["verify_events"] = events
        rec["updated_at"] = now

        if outcome == "success":
            count = rec.get("verify_count", 0) + 1
            rec["verify_count"] = count
            self._save(records)
            if count >= PROMOTE_THRESHOLD:
                return {"verified": True, "id": rec["id"], "count": count,
                        **self._promote(rec, records)}
            return {"verified": True, "id": rec["id"], "count": count,
                    "status": rec["status"], "promote_pending": PROMOTE_THRESHOLD - count}
        else:
            rec["verify_count"] = 0
            fail_streak = rec.get("fail_streak", 0) + 1
            rec["fail_streak"] = fail_streak
            if fail_streak >= FAIL_LIMIT:
                rec["status"] = STATUS_REJECTED
                result = {"verified": False, "id": rec["id"], "status": STATUS_REJECTED,
                          "reason": "连续 2 次验证失败，经验判定无效"}
            else:
                result = {"verified": False, "id": rec["id"], "count": 0,
                          "status": rec["status"], "fail_streak": fail_streak}
            self._save(records)
            return result

    def _promote(self, rec: Dict[str, Any], records: List[Dict[str, Any]]) -> Dict[str, Any]:
        """升级：生成可执行守卫草案（非散文-only）。低风险自动 promoted；高风险 require_review。"""
        rec["status"] = STATUS_PROMOTED
        rec["promoted_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        stub = build_guard_promote_stub(str(rec.get("rule_id") or ""), str(rec.get("content") or ""))
        meta = (
            f"（经验来源 {rec.get('source')}，{rec.get('verify_count')} 次独立验证成功，"
            f"置信度 {rec.get('confidence')}，风险 {rec.get('risk')}）\n"
        )
        rec["guard_kind"] = stub["guard_kind"]
        rec["patch_stub"] = stub["patch_stub"]
        rec["promote_draft"] = stub["promote_draft"] + meta
        if rec.get("risk") == "high":
            rec["require_review"] = True
            rec["status"] = STATUS_PROMOTED + ":review"  # 待人工确认
            self._save(records)
            return {
                "promoted": True,
                "require_review": True,
                "id": rec["id"],
                "draft": rec["promote_draft"],
                "guard_kind": rec["guard_kind"],
                "patch_stub": rec["patch_stub"],
            }
        self._save(records)
        _publish_promoted_to_team_brain(rec)
        return {
            "promoted": True,
            "require_review": False,
            "id": rec["id"],
            "draft": rec["promote_draft"],
            "guard_kind": rec["guard_kind"],
            "patch_stub": rec["patch_stub"],
        }

    def confirm_promotion(self, rule_id: str, accept: bool = True) -> Dict[str, Any]:
        """高风险经验的升级确认（人工门槛）。accept=False → 回退为 rejected。

        Args:
            rule_id: rule 标识。
            accept: accept 参数。
        """
        records = self._load()
        rec = next((r for r in records if r.get("rule_id") == rule_id), None)
        if not rec:
            return {"error": f"rule not found: {rule_id}"}
        if rec.get("status") != STATUS_PROMOTED + ":review":
            return {"error": f"rule not in review state: {rec.get('status')}"}
        if accept:
            rec["status"] = STATUS_PROMOTED
            rec["require_review"] = False
            rec["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            self._save(records)
            _publish_promoted_to_team_brain(rec)
            return {"confirmed": True, "id": rec["id"], "status": STATUS_PROMOTED}
        rec["status"] = STATUS_REJECTED
        rec["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        self._save(records)
        return {"confirmed": False, "id": rec["id"], "status": STATUS_REJECTED}

    def status(self, rule_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """status。

        Args:
            rule_id: rule 标识。
        """
        records = self._load()
        if rule_id:
            records = [r for r in records if r.get("rule_id") == rule_id]
        return records


def register_failure(
    rule_id: str,
    content: str,
    source: str = "manual",
    confidence: float = 1.0,
    risk: str = "low",
    path: Optional[str] = None,
    *,
    evidence_envelope: Optional[Dict[str, Any]] = None,
    evidence: Optional[List[Dict[str, Any]]] = None,
    limitations: Optional[List[str]] = None,
    harness_change: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """register_failure。

    Args:
        rule_id: rule 标识。
        content: content 参数。
        source: source 参数。
        confidence: confidence 参数。
        risk: risk 参数。
        path: 路径。
        evidence_envelope: evidence_envelope 参数。
        evidence: evidence 参数。
        limitations: limitations 参数。
        harness_change: 改哪一层；hard env 时非法/≥3 层拒收。
    """
    return ExperienceStore(path).register_failure(
        rule_id,
        content,
        source,
        confidence,
        risk,
        evidence_envelope=evidence_envelope,
        evidence=evidence,
        limitations=limitations,
        harness_change=harness_change,
    )


def record_verification(rule_id: str, case_id: str, outcome: str,
                        path: Optional[str] = None) -> Dict[str, Any]:
    """record_verification。

    Args:
        rule_id: rule 标识。
        case_id: case 标识。
        outcome: outcome 参数。
        path: 路径。
    """
    return ExperienceStore(path).record_verification(rule_id, case_id, outcome)


def status(rule_id: Optional[str] = None, path: Optional[str] = None) -> List[Dict[str, Any]]:
    """status。

    Args:
        rule_id: rule 标识。
        path: 路径。
    """
    return ExperienceStore(path).status(rule_id)


# ── CLI ──
def _cli(argv: List[str]) -> int:
    path = os.environ.get("AIPLAT_EXPERIENCE_FILE")
    def arg(name: str, default: str = "") -> str:
        if name in argv:
            i = argv.index(name)
            return argv[i + 1] if i + 1 < len(argv) else default
        return default

    if "--register" in argv:
        r = register_failure(arg("--rule"), arg("--content"),
                             source=arg("--source", "manual"),
                             confidence=float(arg("--confidence", "1.0")),
                             risk=arg("--risk", "low"), path=path)
        print(json.dumps(r, ensure_ascii=False))
        return 0 if r.get("registered") else 1
    if "--verify" in argv:
        r = record_verification(arg("--rule"), arg("--case"), arg("--outcome"), path=path)
        print(json.dumps(r, ensure_ascii=False))
        return 0
    if "--confirm" in argv:
        r = ExperienceStore(path).confirm_promotion(arg("--rule"))
        print(json.dumps(r, ensure_ascii=False))
        return 0
    if "--status" in argv:
        rule = arg("--rule") or None
        print(json.dumps(status(rule, path=path), ensure_ascii=False, indent=2))
        return 0
    print(__doc__)
    return 0


if __name__ == "__main__":
    # 允许直接按文件路径运行（不经包导入）：把平台根加入 sys.path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    sys.exit(_cli(sys.argv[1:]))
