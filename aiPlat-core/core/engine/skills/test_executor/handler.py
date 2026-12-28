"""test_executor 测试执行器 handler（v2.3 双模式）。

- 代码模式（params 含 `code` 产物）：解析 ## FILE: 代码 → 读 requirements.txt 自动装依赖
  → 跑 pytest → 生成 test_report（含 bug_summary）
- Agent 模式（params 含 `agent_app`/`frontend_pages`）：确定性文档校验（字符串匹配 assertions）

输入 params（由 pipeline engine 的 _build_handler_params 构造，来自 input_artifacts）:
    code:            代码产出的 raw_output 文本（## FILE: 格式，代码模式）
    test_cases:      测试用例（代码模式=## FILE: tests/*.py；Agent 模式=test_questions 数组）
    agent_app:       Agent 应用定义（Agent 模式）
    frontend_pages:  前端页面定义（Agent 模式）
    project:         (可选) 项目名

输出: 标准 test_report 结构(header/meta/test_results/bug_summary/...)
"""
from __future__ import annotations

import datetime as _dt
import json
import re
from typing import Any, Dict, List

_LANG_TAG_RE = None


def _lang_tag_pattern():
    global _LANG_TAG_RE
    if _LANG_TAG_RE is None:
        import re
        # Allow EOF (body is only a fence tag like bare ``python`` with no newline).
        _LANG_TAG_RE = re.compile(
            r'^(python3?|json|bash|sh|yaml|yml|typescript|javascript|js|ts|tsx|jsx|sql)\s*(?:\n|$)',
            re.IGNORECASE,
        )
    return _LANG_TAG_RE


# ══════════════════════════════════════════════════════════════════
# Agent 模式：确定性文档校验
# ══════════════════════════════════════════════════════════════════
def _realign_true_test_invoke_roles(cases: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """测执前按题意/modalities/analysis 改写错绑的 invoke.skill。

    Args:
        cases: 已解析的 test_questions。

    Returns:
        写回后的用例列表（失败则原样返回）。
    """
    if not cases:
        return cases
    try:
        from core.harness.execution.factory_artifact_sanitize import (
            _realign_true_test_invoke_skill,
        )
    except Exception:
        return cases
    out: List[Dict[str, Any]] = []
    for q in cases:
        if not isinstance(q, dict):
            continue
        q2, _note = _realign_true_test_invoke_skill(q)
        out.append(q2 if isinstance(q2, dict) else q)
    return out or cases


def _extract_questions(test_cases: Any) -> List[Dict[str, Any]]:
    """兼容三种输入: 直接数组 / {mode, test_questions} / 混合文本(含 JSON test_questions)。"""
    if isinstance(test_cases, dict):
        qs = test_cases.get("test_questions") or test_cases.get("test_cases") or []
        return [q for q in qs if isinstance(q, dict)]
    if isinstance(test_cases, list):
        return [q for q in test_cases if isinstance(q, dict)]
    if isinstance(test_cases, str):
        import re as _re, json as _j
        s = test_cases.strip()
        # 直接 JSON
        if s.startswith("{"):
            try:
                d = _j.loads(s)
                if isinstance(d, dict):
                    qs = d.get("test_questions") or d.get("test_cases") or []
                    return [q for q in qs if isinstance(q, dict)]
            except Exception:
                pass
        # 混合文本: 提取 "test_questions": [...] 数组
        m = _re.search(r'"test_questions"\s*:\s*(\[[\s\S]*\])', s)
        if m:
            try:
                arr = _j.loads(m.group(1))
                if isinstance(arr, list):
                    return [q for q in arr if isinstance(q, dict)]
            except Exception:
                pass
    return []


# Pipeline code_split passes scaffold/FE/BE as separate input_artifacts — not ``code``.
_CODE_ARTIFACT_KEYS = (
    "code",
    "project_scaffold",
    "frontend_code",
    "backend_code",
    "frontend",
    "backend",
)


def _artifact_text(value: Any) -> str:
    if isinstance(value, dict):
        return str(value.get("raw_output") or value.get("content") or "")
    if value is None:
        return ""
    return str(value)


def _file_blocks_have_bodies(text: str) -> bool:
    """True when ## FILE: blocks include substantive bodies (not path-only stubs)."""
    if not text or "## FILE:" not in text:
        return False
    for block in re.split(r"^#{2,4}\s*FILE:\s*", text, flags=re.MULTILINE)[1:]:
        lines = block.strip().split("\n", 1)
        if len(lines) < 2:
            continue
        body = lines[1].strip()
        if not body:
            continue
        # Skip language-tag-only / empty fence leftovers
        body = _lang_tag_pattern().sub("", body, count=1).strip()
        if len(body) >= 40:
            return True
    return False


def _assemble_code_from_params(params: Dict[str, Any]) -> str:
    """Merge code-like input_artifacts into one ## FILE: blob for pytest.

    code_split team YAML declares input_artifacts:
      [test_cases, project_scaffold, frontend_code, backend_code]
    without a single ``code`` key — handler must assemble them.
    Later keys overwrite same paths when written in order.
    """
    parts: List[str] = []
    for key in _CODE_ARTIFACT_KEYS:
        text = _artifact_text(params.get(key)).strip()
        if text and "## FILE:" in text:
            parts.append(text)
    tc = _artifact_text(params.get("test_cases")).strip()
    if tc and _file_blocks_have_bodies(tc):
        parts.append(tc)
    return "\n\n".join(parts)


def _hydrate_params(params: Dict[str, Any]) -> Dict[str, Any]:
    """Fill ``test_cases`` from execute JSON nested in input/message.

    ReAct skill_call often only sends ``input=请执行…``; management execute still
    has ``{message, test_cases}`` on the Agent payload (run-74a19d55326c: 0 cases).
    Also assemble ``code`` from scaffold/FE/BE when pytest mode lacks ``code``.
    """
    p = dict(params or {})
    if not _extract_questions(p.get("test_cases")):
        for extra in (p.get("input"), p.get("message"), p.get("user_requirement")):
            got = _extract_questions(extra)
            if got:
                p["test_cases"] = got
                break
            if isinstance(extra, dict):
                got = _extract_questions(extra.get("test_cases"))
                if got:
                    p["test_cases"] = got
                    if not p.get("agent_app") and extra.get("agent_app"):
                        p["agent_app"] = extra.get("agent_app")
                    break
            if isinstance(extra, str) and extra.strip().startswith("{"):
                try:
                    nested = json.loads(extra)
                except Exception:
                    nested = None
                if isinstance(nested, dict):
                    got = _extract_questions(nested.get("test_cases") or nested)
                    if got:
                        p["test_cases"] = got
                        break

    mode = str(p.get("mode") or p.get("test_execution_mode") or "").strip().lower()
    assembled = _assemble_code_from_params(p)
    if assembled:
        # Always prefer assembled blob in pytest mode (covers multi-artifact teams).
        if mode in ("pytest", "code_pytest") or not str(p.get("code") or "").strip():
            p["code"] = assembled
    return p


def _check_assertion(text: str, assertion: Dict[str, Any]) -> Dict[str, Any]:
    """确定性字符串匹配: 所有 must_contain 命中、所有 must_not_contain 不命中。"""
    must_contain = [str(k) for k in (assertion.get("must_contain") or [])]
    must_not_contain = [str(k) for k in (assertion.get("must_not_contain") or [])]
    missing = [k for k in must_contain if k not in text]
    banned_present = [k for k in must_not_contain if k in text]
    return {"missing": missing, "banned_present": banned_present}


async def _run_document_check(params: Dict[str, Any]) -> Dict[str, Any]:
    test_cases = _extract_questions(params.get("test_cases"))
    targets = {
        "agent_app": str(params.get("agent_app") or ""),
        "frontend_pages": str(params.get("frontend_pages") or ""),
    }
    project = str(params.get("project") or "未命名项目")
    today = _dt.date.today().isoformat()

    test_results: List[Dict[str, Any]] = []
    bugs: List[Dict[str, Any]] = []
    by_fr: Dict[str, Dict[str, int]] = {}
    by_category: Dict[str, int] = {"happy_path": 0, "boundary": 0, "exception": 0}

    for tc in test_cases:
        qid = str(tc.get("id") or f"AQ-{len(test_results) + 1:03d}")
        ac_ref = str(tc.get("ac_ref") or "FR-?")
        category = str(tc.get("category") or "happy_path")
        question = str(tc.get("question") or "")
        min_expectation = str(tc.get("min_expectation") or "")
        assertions = tc.get("assertions") or []

        fr = by_fr.setdefault(ac_ref, {"total": 0, "passed": 0, "failed": 0})
        fr["total"] += 1
        by_category[category] = by_category.get(category, 0) + 1

        failed: List[Dict[str, Any]] = []
        for a in assertions:
            if not isinstance(a, dict):
                continue
            target = str(a.get("target") or "")
            text = targets.get(target, "")
            chk = _check_assertion(text, a)
            if chk["missing"] or chk["banned_present"]:
                failed.append({
                    "target": target or "unknown",
                    "missing": chk["missing"],
                    "banned_present": chk["banned_present"],
                })

        if failed:
            result = "FAIL"
            is_bug = True
            score = 2
            fr["failed"] += 1
            missing_keywords = sorted({k for f in failed for k in f["missing"]})
            detail = "; ".join(
                f"[{f['target']}] 缺关键词 {f['missing']}" + (f", 含禁词 {f['banned_present']}" if f["banned_present"] else "")
                for f in failed
            )
            bug = {
                "id": f"BUG-{len(bugs) + 1:03d}",
                "test_id": qid,
                "severity": "high" if category == "happy_path" else ("medium" if category == "exception" else "low"),
                "title": f"{ac_ref} 未通过确定性校验：{question[:30]}",
                "FR": ac_ref,
                "reproduction": question,
                "expected": min_expectation,
                "actual": detail,
                "suggested_fix": (
                    f"确保产物中精确出现以下关键词/字段：{', '.join(missing_keywords)}。"
                    f"缺失详情：{detail}"
                ),
            }
            bugs.append(bug)
        else:
            result = "PASS"
            is_bug = False
            score = 4
            fr["passed"] += 1

        test_results.append({
            "id": qid, "ac_ref": ac_ref, "category": category,
            "question": question, "min_expectation": min_expectation,
            "result": result, "score": score, "is_bug": is_bug,
            "reason": ("确定性断言全部命中" if result == "PASS"
                       else f"确定性断言未命中: {failed[0].get('missing') if failed else ''}"),
        })

    total = len(test_results)
    failed_count = sum(1 for r in test_results if r["result"] == "FAIL")
    passed_count = total - failed_count
    pass_rate = round(passed_count / total * 100) if total else 0

    return {
        "header": {"report_id": "TR-2026-0001", "project": project,
                   "test_mode": "deterministic_document_check", "date": today, "executor": "test_executor"},
        "meta": {"total_test_cases": total, "passed": passed_count, "failed": failed_count,
                 "warnings": 0, "pass_rate": pass_rate, "by_fr": by_fr, "by_category": by_category},
        "test_results": test_results,
        "bug_summary": {"total_bugs": len(bugs), "bugs": bugs},
        "quality_analysis": {
            "functional_coverage": {"overview": f"{total} 条断言确定性校验", "by_fr": by_fr},
            "case_quality": {"expectation_clarity": {"explicit": total, "vague": 0, "missing": 0},
                             "category_distribution": by_category},
            "risk_assessment": {"high_risk": [], "medium_risk": [], "low_risk": []},
            "root_cause_analysis": {"design_gap": len(bugs), "requirement_gap": 0,
                                     "implementation_gap": 0, "environment_gap": 0,
                                     "details": [{"bug_id": b["id"], "root_cause": "design_gap",
                                                   "detail": b["actual"]} for b in bugs]},
        },
        "recommendation": "APPROVED" if failed_count == 0 else "REJECTED",
        "improvements": [{"priority": "MUST_FIX", "item": b["suggested_fix"], "ref": b["id"]} for b in bugs],
    }


# ══════════════════════════════════════════════════════════════════
# 代码模式：pytest 真实执行
# ══════════════════════════════════════════════════════════════════
def _is_pkg_installed(pkg: str) -> bool:
    import importlib.metadata as _imd
    try:
        _imd.version(pkg)
        return True
    except Exception:
        return False


def _install_requirements(tmp_dir: str) -> List[str]:
    """读 tmp_dir 下任一 requirements.txt，pip install 缺失的库。返回缺失包名列表。"""
    import os, re, subprocess, sys
    req_path = None
    for root, dirs, files in os.walk(tmp_dir):
        if "requirements.txt" in files:
            req_path = os.path.join(root, "requirements.txt")
            break
    if not req_path:
        return []

    if os.environ.get("AIPLAT_AUTO_INSTALL_DEPS", "1").lower() in ("0", "false", "no"):
        return []

    try:
        with open(req_path, "r", encoding="utf-8") as f:
            reqs = [ln.strip() for ln in f if ln.strip() and not ln.strip().startswith("#")]
    except Exception:
        return []

    missing = []
    for req in reqs:
        pkg = re.split(r'[<>=!~\[\]]', req, 1)[0].strip()
        if not pkg:
            continue
        if not _is_pkg_installed(pkg):
            missing.append(req)

    if not missing:
        return missing

    try:
        subprocess.run(
            [sys.executable, "-m", "pip", "install", *missing, "--quiet", "--disable-pip-version-check"],
            capture_output=True, text=True, timeout=180,
        )
    except Exception:
        pass  # best-effort: install failure surfaces as pytest ENV_ERROR anyway
    return missing


def _build_pytest_bug_summary(test_log: str, failed: int, errors: int) -> Dict[str, Any]:
    import re
    bugs = []
    for _m in re.finditer(r'^(FAILED|ERROR)\s+(.+)', test_log or "", flags=re.MULTILINE):
        _name = _m.group(2).strip()
        if _name and _name not in bugs:
            bugs.append(_name)
    _is_env = "ModuleNotFoundError" in (test_log or "")
    if _is_env:
        _fix = ("环境依赖缺失（ModuleNotFoundError）。"
                "请在 requirements.txt 声明该依赖，或改用 Mock/降级方案：\n"
                + (test_log or "")[-1500:])
    else:
        _fix = ("代码实现未通过测试，请修复生成的后端代码（含跨文件 import 一致性）：\n"
                + (test_log or "")[-2000:])
    return {
        "total_bugs": len(bugs) if bugs else int(failed or 0) + int(errors or 0),
        "failed_tests": bugs,
        "suggested_fix": _fix,
    }


async def _run_pytest(params: Dict[str, Any]) -> Dict[str, Any]:
    import os, re, subprocess, sys, tempfile, shutil, time, asyncio

    code_text = str(params.get("code") or "")
    test_text = str(params.get("test_cases") or "")
    project = str(params.get("project") or "未命名项目")
    today = _dt.date.today().isoformat()
    _t0 = time.time()

    _passed = _failed = _errors = 0
    _test_log = ""
    _repair_rounds = 0
    _repair_log = ""
    _fixed_code = ""
    _env_issues: List[str] = []

    tmp = tempfile.mkdtemp(prefix="aiplat_tests_")
    try:
        # 1. 写 code + test 文件（## FILE: 解析）
        for txt in [code_text, test_text]:
            if not txt:
                continue
            for block in re.split(r'^#{2,4}\s*FILE:\s*', txt, flags=re.MULTILINE)[1:]:
                lines = block.strip().split("\n", 1)
                if len(lines) < 2:
                    continue
                full = os.path.join(tmp, lines[0].strip())
                content = re.sub(r'^```\w*\n?', '', lines[1].strip())
                content = re.sub(r'\n?```\s*$', '', content)
                content = _lang_tag_pattern().sub('', content, count=1)
                os.makedirs(os.path.dirname(full), exist_ok=True)
                with open(full, "w", encoding="utf-8") as fw:
                    fw.write(content)

        # 2. 创建缺失的 __init__.py
        for root, dirs, files in os.walk(tmp):
            for d in dirs:
                init = os.path.join(root, d, "__init__.py")
                if not os.path.isfile(init):
                    with open(init, "w", encoding="utf-8") as f:
                        pass

        # 3. 读 requirements.txt + 自动装依赖
        _env_issues = _install_requirements(tmp)

        # 3.5 系统依赖健康检查（视频处理需要 ffmpeg/ffprobe，缺失 → ENV_ERROR）
        for _dep in ("ffmpeg", "ffprobe"):
            if not shutil.which(_dep):
                _env_issues.append(f"{_dep} not found on PATH")

        # 4. conftest.py：让 pytest 能 import `app.*`（pytest rootdir 是 tmp，代码在 backend/ 等子目录）
        conftest = os.path.join(tmp, "conftest.py")
        if not os.path.isfile(conftest):
            with open(conftest, "w", encoding="utf-8") as cf:
                cf.write(
                    "import sys, os\n"
                    "_root = os.path.dirname(os.path.abspath(__file__))\n"
                    "for _d in os.listdir(_root):\n"
                    "    _p = os.path.join(_root, _d)\n"
                    "    if os.path.isdir(_p) and _p not in sys.path:\n"
                    "        sys.path.insert(0, _p)\n"
                )

        # 5. PYTHONPATH：tmp + 一级子目录
        subdirs = [os.path.join(tmp, d) for d in os.listdir(tmp) if os.path.isdir(os.path.join(tmp, d))]
        pp = ":".join([tmp] + subdirs)
        env = {**os.environ, "PYTHONPATH": pp + (":" + os.environ.get("PYTHONPATH", "") if os.environ.get("PYTHONPATH") else "")}

        # 6. 跑 pytest
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", tmp, "--tb=short", "-q", "--no-header"],
            capture_output=True, text=True, timeout=120, env=env,
        )
        _test_log = proc.stdout + "\n" + proc.stderr
        m = re.search(r'(\d+)\s+passed', _test_log)
        if m:
            _passed = int(m.group(1))
        m = re.search(r'(\d+)\s+failed', _test_log)
        if m:
            _failed = int(m.group(1))
        m = re.search(r'(\d+)\s+error', _test_log)
        if m:
            _errors = int(m.group(1))

        # 7. Auto-repair：LLM 修复失败测试（探测修复可行性）
        _max_repairs = min(int(os.environ.get("AIPLAT_TEST_REPAIR_MAX", "2")), 3)
        while (_failed > 0 or _errors > 0) and _repair_rounds < _max_repairs and code_text:
            _repair_rounds += 1
            try:
                from core.harness.syscalls.llm import sys_llm_generate
                from core.harness.utils.model_injection import best_model_for_purpose
                _fix_prompt = (
                    "Tests failed with the following output. Analyze the errors and fix the code.\n\n"
                    f"## Test output\n{_test_log[:2500]}\n\n"
                    f"## Code to fix\n{code_text[:4000]}\n\n"
                    f"## Test code\n{test_text[:3000]}\n\n"
                    "Output ONLY the fixed code in ## FILE: format. Each file's code must be complete and runnable."
                )
                # 为什么：测试修复一次性补丁，禁会话组装（minimal-ok: test_executor repair）
                _fix_resp = await sys_llm_generate(
                    None, [{"role": "user", "content": _fix_prompt}],
                    model_name=best_model_for_purpose("code_gen"), max_tokens=16000,
                    gate_mode="minimal",  # minimal-ok: envelope
                    trace_context={"source": f"test_auto_repair_r{_repair_rounds}"},
                )
                _fix_text = getattr(_fix_resp, "content", "") or str(_fix_resp)
                if _fix_text and len(_fix_text) > 100:
                    for block in re.split(r'^#{2,4}\s*FILE:\s*', _fix_text, flags=re.MULTILINE)[1:]:
                        lines2 = block.strip().split("\n", 1)
                        if len(lines2) < 2:
                            continue
                        full2 = os.path.join(tmp, lines2[0].strip())
                        content2 = re.sub(r'^```\w*\n?', '', lines2[1].strip())
                        content2 = re.sub(r'\n?```\s*$', '', content2)
                        if os.path.isfile(full2):
                            with open(full2, "w", encoding="utf-8") as fw2:
                                fw2.write(content2)
                    proc2 = subprocess.run(
                        [sys.executable, "-m", "pytest", tmp, "--tb=short", "-q", "--no-header"],
                        capture_output=True, text=True, timeout=120, env=env,
                    )
                    new_log = proc2.stdout + "\n" + proc2.stderr
                    p2 = f2 = e2 = 0
                    m = re.search(r'(\d+)\s+passed', new_log)
                    if m:
                        p2 = int(m.group(1))
                    m = re.search(r'(\d+)\s+failed', new_log)
                    if m:
                        f2 = int(m.group(1))
                    m = re.search(r'(\d+)\s+error', new_log)
                    if m:
                        e2 = int(m.group(1))
                    if p2 > _passed or (f2 + e2) < (_failed + _errors):
                        _repair_log += f"Round {_repair_rounds}: {_passed}/{_failed}/{_errors} → {p2}/{f2}/{e2} (improved)\n"
                        _passed, _failed, _errors = p2, f2, e2
                        _test_log = new_log
                        if _failed == 0 and _errors == 0:
                            _fixed_code = _fix_text  # repair fully passed → keep fixed code for write-back
                    else:
                        _repair_log += f"Round {_repair_rounds}: no improvement\n"
                        break
            except Exception:
                _repair_log += f"Round {_repair_rounds}: repair failed\n"
                break
    except Exception as _te:
        _test_log = f"Test execution error: {str(_te)[:500]}"
        _errors = 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # 8. 生成 report
    _env_error = ""
    if "ModuleNotFoundError" in _test_log:
        _env_error = _test_log[:500]
    total = _passed + _failed + _errors
    pr = _passed / total if total > 0 else 0
    test_results = {"passed": _passed, "failed": _failed, "errors": _errors, "total": total, "pass_rate": round(pr, 2)}
    bug_summary = _build_pytest_bug_summary(_test_log, _failed, _errors)
    env_issues = list(_env_issues) + ([_env_error] if _env_error else [])

    return {
        "header": {"report_id": "TR-2026-0001", "project": project,
                   "test_mode": "pytest", "date": today, "executor": "test_executor"},
        "meta": {"total_test_cases": total, "passed": _passed, "failed": _failed,
                 "warnings": 0, "pass_rate": round(pr * 100), "errors": _errors},
        "test_results": test_results,
        "test_log": _test_log[:3000],
        "repair_rounds": _repair_rounds,
        "repair_log": _repair_log[:1000] if _repair_log else "",
        "test_mode_detail": "ENV_ERROR" if (_env_error or env_issues) else ("TEST_FAIL" if (_failed or _errors) else "PASS"),
        "env_issues": env_issues,
        "bug_summary": bug_summary,
        "fixed_code": _fixed_code,
        "recommendation": "APPROVED" if (_failed == 0 and _errors == 0) else "REJECTED",
        "improvements": [{"priority": "MUST_FIX", "item": bug_summary.get("suggested_fix", "")}],
    }


# ══════════════════════════════════════════════════════════════════
# Agent 真实对话测试（v2.3 — 从文档校验升级为真实行为验证）
# ══════════════════════════════════════════════════════════════════

def _parse_agent_manifest(agent_app_raw: str) -> Dict[str, Any]:
    """从 agent_app 的 ## FILE: 块解析 agent_manifest.json。"""
    import re
    for block in re.split(r'^#{2,4}\s*FILE:\s*', agent_app_raw, flags=re.MULTILINE)[1:]:
        lines = block.strip().split("\n", 1)
        if len(lines) >= 2 and "agent_manifest.json" in lines[0]:
            man = re.sub(r'^```(?:json)?\s*\n?', '', lines[1].strip())
            man = re.sub(r'\n?```\s*$', '', man)
            # 截断 frontmatter 分隔符残留（LLM 有时在 JSON 后跟 ---）
            man = man.split("\n---", 1)[0].strip()
            try:
                return json.loads(man)
            except Exception:
                pass
            # 兜底: raw_decode 提取第一个完整 JSON 对象（容忍尾随内容）
            try:
                obj, _ = json.JSONDecoder().raw_decode(man)
                return obj if isinstance(obj, dict) else {}
            except Exception:
                return {}
    return {}


def _parse_agent_sops(agent_app_raw: str) -> Dict[str, str]:
    """从 agent_app 的 ## FILE: 块解析每个 AGENT.md 的 SOP body（frontmatter 之后）。"""
    import re
    sops: Dict[str, str] = {}
    for block in re.split(r'^#{2,4}\s*FILE:\s*', agent_app_raw, flags=re.MULTILINE)[1:]:
        lines = block.strip().split("\n", 1)
        if len(lines) < 2:
            continue
        path = lines[0].strip()
        if not path.endswith("AGENT.md"):
            continue
        parts = [p for p in path.split("/") if p]
        name = parts[-2] if len(parts) >= 2 else ""
        if not name:
            continue
        content = re.sub(r'^```\w*\n?', '', lines[1].strip())
        content = re.sub(r'\n?```\s*$', '', content)
        if content.startswith("---"):
            _p = content.split("---", 2)
            content = _p[2].strip() if len(_p) >= 3 else content
        sops[name] = content
    return sops


async def _run_agent_conversation(params: Dict[str, Any]) -> Dict[str, Any]:
    """Agent 真实对话测试闭环：真实运行 Agent → 发 question → 评估真实回复。"""
    import asyncio
    from core.harness.utils.model_injection import best_model_for_purpose

    raw = str(params.get("agent_app") or "")
    test_cases = _extract_questions(params.get("test_cases"))
    if not test_cases:
        # 兜底：test_cases 非 test_questions 数组（如 test_case_generation 误判生成了 pytest 代码）
        # → 回退到文档校验，避免静默空报告
        return await _run_document_check(params)
    project = str(params.get("project") or "未命名项目")
    today = _dt.date.today().isoformat()

    manifest = _parse_agent_manifest(raw)
    routing = (manifest or {}).get("skill_routing", {}) or {}
    agents_meta = {a["name"]: a for a in (manifest or {}).get("agents", [])
                   if isinstance(a, dict) and a.get("name")}
    sops = _parse_agent_sops(raw)

    configs: Dict[str, Dict[str, Any]] = {}
    for name, meta in agents_meta.items():
        configs[name] = {
            "system_prompt": sops.get(name, ""),
            "model": best_model_for_purpose("chat"),
            "skills": (meta.get("skills") or meta.get("required_skills") or []),
            "tools": (meta.get("tools") or meta.get("required_tools") or []),
        }

    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for tc in test_cases:
        grouped.setdefault(str(tc.get("target_skill") or tc.get("skill") or ""), []).append(tc)

    # 组内串行、组间并发（受 max_concurrent_skills=2 限制）
    sem = asyncio.Semaphore(4)

    async def _run_group(skill: str, cases: list) -> list:
        async with sem:
            agent_name = routing.get(skill, "")
            if not agent_name or agent_name not in configs:
                return [{"id": c.get("id"), "result": "SKIP",
                         "reason": f"no agent for skill {skill}"} for c in cases]
            out = []
            for c in cases:
                out.append(await _run_single_conversation(agent_name, configs[agent_name], c))
            return out

    groups = [_run_group(skill, cases) for skill, cases in grouped.items()]
    group_results = await asyncio.gather(*groups) if groups else []
    results = [r for gr in group_results for r in gr]

    return _build_conversation_report(results, project, today)


async def _run_single_conversation(agent_name: str, cfg: dict, tc: Dict[str, Any]) -> Dict[str, Any]:
    """单次真实对话：构造 AgentInfo → run_workspace_agent → 评估回复。"""
    import asyncio
    from core.management.agent_manager import AgentInfo
    from core.api.core_facade import run_workspace_agent

    question = str(tc.get("question") or "")
    expectation = str(tc.get("min_expectation") or "")
    if not question:
        return {"id": tc.get("id"), "result": "SKIP", "reason": "empty question"}

    info = AgentInfo(id=agent_name, name=agent_name, type="react", status="ready",
                     config={"system_prompt": cfg["system_prompt"], "model": cfg["model"]},
                     skills=list(cfg["skills"]), tools=list(cfg["tools"]))
    try:
        resp = await asyncio.wait_for(
            run_workspace_agent(agent_info=info, user_message=question, max_steps=10,
                                session_id=f"qa-{agent_name}-{tc.get('id')}"),
            timeout=120,
        )
        reply = str(resp.get("output") or resp.get("reply") or "") if isinstance(resp, dict) else str(resp)
        status, evidence = await _evaluate_response(reply, expectation)
        return {"id": tc.get("id"), "agent": agent_name, "result": status,
                "response": reply[:500], "evidence": evidence}
    except asyncio.TimeoutError:
        return {"id": tc.get("id"), "agent": agent_name, "result": "TIMEOUT", "reason": "60s timeout"}
    except Exception as e:
        return {"id": tc.get("id"), "agent": agent_name, "result": "ERROR", "reason": str(e)[:200]}


async def _evaluate_response(reply: str, expectation: str):
    """评估：规则门禁（关键词命中）→ 未命中则 LLM 复核（doc_llm）。"""
    import re
    keywords = [k for k in re.findall(r'[\'"“]([^\'"”]{2,30})[\'"”]', expectation) if len(k) >= 2]
    if keywords and all(k in reply for k in keywords):
        return "PASS", f"规则命中关键词: {keywords}"
    try:
        from core.harness.syscalls.llm import sys_llm_generate
        from core.harness.utils.model_injection import best_model_for_purpose
        prompt = (f"判断 Agent 回复是否满足预期。\n预期: {expectation}\n回复: {reply[:2000]}\n"
                  f"只回 JSON: {{\"satisfied\": true|false, \"evidence\": \"...\"}}")
        # 为什么：期望核对一次性 JSON，禁会话组装（minimal-ok: test_executor judge）
        resp = await sys_llm_generate(
            None, [{"role": "user", "content": prompt}],
            model_name=best_model_for_purpose("doc_llm"),
            gate_mode="minimal",  # minimal-ok: envelope
        )
        txt = getattr(resp, "content", "") or str(resp)
        satisfied = '"satisfied": true' in txt or '"satisfied":true' in txt
        return ("PASS" if satisfied else "FAIL"), txt[:300]
    except Exception:
        return "WARNING", "LLM 复核不可用，人工确认"


def _build_conversation_report(results: List[Dict[str, Any]], project: str, today: str) -> Dict[str, Any]:
    """汇总真实对话测试结果为标准 test_report。"""
    passed = sum(1 for r in results if r.get("result") == "PASS")
    failed = [r for r in results if r.get("result") in ("FAIL", "TIMEOUT", "ERROR")]
    bugs = [{"id": f"BUG-{i+1:03d}", "test_id": r.get("id"), "severity": "high",
             "title": f"真实对话测试未通过: {r.get('id')}",
             "reproduction": r.get("response", ""), "actual": r.get("evidence", ""),
             "suggested_fix": f"修复 agent '{r.get('agent')}' 的对应 skill，使其回复满足 min_expectation。"}
            for i, r in enumerate(failed)]
    return {
        "header": {"report_id": "TR-CONV-0001", "project": project,
                   "test_mode": "agent_conversation", "date": today, "executor": "test_executor"},
        "meta": {"total_test_cases": len(results), "passed": passed, "failed": len(failed),
                 "warnings": 0, "pass_rate": round(passed / len(results) * 100) if results else 0},
        "test_results": results,
        "bug_summary": {"total_bugs": len(bugs), "bugs": bugs},
        "recommendation": "APPROVED" if not failed else "REJECTED",
        "improvements": [{"priority": "MUST_FIX", "item": b["suggested_fix"], "ref": b["id"]} for b in bugs],
    }


def _build_true_test_report(
    results: List[Dict[str, Any]], project: str, today: str
) -> Dict[str, Any]:
    from core.harness.execution.true_test_plain import (
        humanize_true_test_bug_title,
        humanize_true_test_fix,
        humanize_true_test_reason,
    )

    # 展示用大白话；evidence/failures 机器字段保留给一键修复解析
    for r in results:
        if not isinstance(r, dict):
            continue
        r["reason"] = humanize_true_test_reason(
            r.get("reason") or r.get("evidence"),
            failures=r.get("failures"),
        )

    passed = sum(1 for r in results if r.get("result") == "PASS")
    failed = [r for r in results if r.get("result") in ("FAIL", "TIMEOUT", "ERROR")]
    skipped = [r for r in results if r.get("result") == "SKIP"]
    bugs = [
        {
            "id": f"BUG-{i+1:03d}",
            "test_id": r.get("id"),
            "severity": "high",
            "title": humanize_true_test_bug_title(f"测真未通过: {r.get('id')}"),
            "reproduction": r.get("question") or r.get("execution") or "",
            "actual": r.get("evidence") or r.get("reason") or "",
            # 为什么：归因契约要靠 execution/failures 机器字段，不能只靠大白话 suggested_fix
            "execution": r.get("execution") or r.get("mode") or "",
            "failures": list(r.get("failures") or []),
            "suggested_fix": humanize_true_test_fix(
                execution=r.get("execution"),
                failures=r.get("failures"),
                evidence=r.get("evidence"),
            ),
        }
        for i, r in enumerate(failed)
    ]
    # Actionable diagnostics from prompt-SKIP when skill missing from platform handlers
    diagnostics: List[Dict[str, Any]] = []
    for r in skipped:
        ev = str(r.get("evidence") or "")
        diags = list(r.get("diagnostics") or [])
        if "no_platform_handler:" in ev and not diags:
            diags = [p for p in ev.split(";") if "no_platform_handler:" in p or "suggested_platform_skill:" in p]
        if not diags and "no_platform_handler:" not in ev:
            continue
        skill = ""
        suggested = ""
        for d in diags:
            d = str(d).strip()
            if d.startswith("no_platform_handler:"):
                skill = d.split(":", 1)[-1].strip()
            if d.startswith("suggested_platform_skill:"):
                suggested = d.split(":", 1)[-1].strip()
        if not skill and "no_platform_handler:" in ev:
            m = re.search(r"no_platform_handler:([^\s;]+)", ev)
            skill = m.group(1) if m else ""
        if not suggested and "suggested_platform_skill:" in ev:
            m = re.search(r"suggested_platform_skill:([^\s;]+)", ev)
            suggested = m.group(1) if m else ""
        # Prompt-only conversational skills (video_qa / *_chat) are intentional —
        # never treat as missing media handler bugs.
        try:
            from core.apps.multimodal.media_skill_handlers import is_prompt_only_skill_name

            if skill and is_prompt_only_skill_name(skill) and not suggested:
                continue
        except Exception:
            pass
        # Soft-pass evidence from runtime — not a defect
        if "prompt_only_skill_soft_pass:" in ev:
            continue
        fix = humanize_true_test_fix(
            execution=r.get("execution") or "skill_invoke",
            failures=r.get("failures"),
            evidence=ev,
            skill=skill,
            suggested=suggested,
            diagnostic="no_platform_handler",
        )
        diagnostics.append(
            {
                "code": "no_platform_handler",
                "skill": skill,
                "suggested_platform_skill": suggested or None,
                "test_id": r.get("id"),
                "suggested_fix": fix,
            }
        )
        bugs.append(
            {
                "id": f"BUG-{len(bugs)+1:03d}",
                "test_id": r.get("id"),
                "severity": "medium",
                "title": humanize_true_test_bug_title(
                    f"平台无 handler: {skill or r.get('id')}",
                    skill=skill,
                ),
                "reproduction": r.get("question") or "skill_invoke",
                "actual": ev[:300],
                "suggested_fix": fix,
                "diagnostic": "no_platform_handler",
            }
        )

    total = len(results)
    # All-SKIP (e.g. standalone execute without agent_app) is incomplete env, not APPROVED.
    if failed:
        recommendation = "REJECTED"
    elif diagnostics:
        recommendation = "NEEDS_FIX"
    elif skipped and not passed:
        recommendation = "NEEDS_FIX"
    else:
        recommendation = "APPROVED"
    meta: Dict[str, Any] = {
        "total_test_cases": total,
        "passed": passed,
        "failed": len(failed),
        "warnings": len(skipped),
        "pass_rate": round(passed / total * 100) if total else 0,
        "diagnostics": diagnostics,
    }
    if skipped and not passed:
        meta["standalone_note"] = (
            "全部用例被 SKIP：独立执行缺少 agent_app / 可调用 Skill。"
            "流水线或输入中提供被测 Agent 产物后再跑测真；"
            "本报告仅证明执行器能产出结构化结果。"
        )
    return {
        "header": {
            "report_id": "TR-TRUE-0001",
            "project": project,
            "test_mode": "agent_true_test",
            "date": today,
            "executor": "test_executor",
        },
        "meta": meta,
        "test_results": results,
        "bug_summary": {"total_bugs": len(bugs), "bugs": bugs},
        "recommendation": recommendation,
        "improvements": [
            {"priority": "MUST_FIX" if b.get("severity") == "high" else "SHOULD_FIX",
             "item": b["suggested_fix"], "ref": b["id"]}
            for b in bugs
        ],
    }


async def _run_agent_true_test(params: Dict[str, Any]) -> Dict[str, Any]:
    """测真：platform_check / skill_invoke / page_smoke / conversation 混合执行。"""
    import asyncio

    from core.harness.execution.true_test_runtime import (
        classify_execution,
        run_true_test_case,
    )

    cases = _extract_questions(params.get("test_cases"))
    if not cases:
        return await _run_document_check(params)
    cases = _realign_true_test_invoke_roles(cases)

    agent_app = str(params.get("agent_app") or "")
    frontend_pages = params.get("frontend_pages")
    project = str(params.get("project") or "未命名项目")
    today = _dt.date.today().isoformat()

    # Optional whole-suite page smoke when no case requests it but frontend exists
    has_page_case = any(classify_execution(c) == "page_smoke" for c in cases)
    results: List[Dict[str, Any]] = []

    for tc in cases:
        kind = classify_execution(tc)
        qid = str(tc.get("id") or f"TQ-{len(results)+1:03d}")
        base = {
            "id": qid,
            "ac_ref": tc.get("ac_ref"),
            "category": tc.get("category"),
            "question": tc.get("question"),
            "min_expectation": tc.get("min_expectation"),
            "execution": kind,
            "target_skill": tc.get("target_skill")
            or ((tc.get("invoke") or {}).get("skill") if isinstance(tc.get("invoke"), dict) else None),
        }
        if kind == "conversation":
            if not str(params.get("agent_app") or "").strip():
                results.append({
                    **base,
                    "result": "SKIP",
                    "reason": "conversation 需要 agent_app（被测 Agent）；本次为独立执行，无法嵌套跑对话",
                    "execution": "conversation",
                    "is_bug": False,
                })
                continue
            raw = str(params.get("agent_app") or "")
            manifest = _parse_agent_manifest(raw)
            routing = (manifest or {}).get("skill_routing", {}) or {}
            agents_meta = {
                a["name"]: a
                for a in (manifest or {}).get("agents", [])
                if isinstance(a, dict) and a.get("name")
            }
            sops = _parse_agent_sops(raw)
            skill = str(tc.get("target_skill") or "")
            agent_name = routing.get(skill) or next(iter(agents_meta), "") or "orchestrator"
            meta = agents_meta.get(agent_name) or {}
            from core.harness.utils.model_injection import best_model_for_purpose

            cfg = {
                "system_prompt": sops.get(agent_name, ""),
                "model": best_model_for_purpose("chat"),
                "skills": list(meta.get("skills") or meta.get("required_skills") or []),
                "tools": list(meta.get("tools") or meta.get("required_tools") or []),
            }
            one = await _run_single_conversation(agent_name, cfg, tc)
            results.append({**base, **one, "execution": "conversation"})
            continue

        try:
            from core.harness.execution.true_test_runtime import (
                TRUE_TEST_CASE_TIMEOUT_SEC,
            )

            out = await asyncio.wait_for(
                run_true_test_case(
                    tc, agent_app=agent_app, frontend_pages=frontend_pages
                ),
                timeout=TRUE_TEST_CASE_TIMEOUT_SEC,
            )
        except asyncio.TimeoutError:
            results.append(
                {
                    **base,
                    "result": "FAIL",
                    "reason": "case_timeout",
                    "failures": ["case_timeout"],
                    "is_bug": True,
                }
            )
            continue
        _result = str(out.get("result") or ("PASS" if out.get("ok") else "FAIL"))
        results.append(
            {
                **base,
                "result": _result,
                "evidence": out.get("evidence") or "",
                "failures": out.get("failures") or [],
                "reason": (
                    out.get("evidence")
                    if out.get("ok") or _result == "SKIP"
                    else "; ".join(out.get("failures") or [str(out.get("error") or "fail")])
                ),
                "diagnostics": out.get("diagnostics") or [],
                # SKIP = environment gap, not a product defect
                "is_bug": _result in ("FAIL", "TIMEOUT", "ERROR"),
            }
        )

    if frontend_pages and not has_page_case and agent_app:
        smoke_case = {
            "id": "TQ-PAGE-SMOKE",
            "execution": "page_smoke",
            "invoke_skills": False,
            "asserts": [
                {"type": "stage.component_known"},
                {"type": "stage.skill_in_routing"},
            ],
        }
        out = await run_true_test_case(
            smoke_case, agent_app=agent_app, frontend_pages=frontend_pages
        )
        results.append(
            {
                "id": "TQ-PAGE-SMOKE",
                "ac_ref": "PAGE",
                "category": "smoke",
                "question": "app_page 协议冒烟：组件已知且 skill ∈ routing",
                "execution": "page_smoke",
                "result": out.get("result"),
                "evidence": out.get("evidence"),
                "failures": out.get("failures"),
                "reason": out.get("evidence") if out.get("ok") else "; ".join(out.get("failures") or []),
                "is_bug": not bool(out.get("ok")),
            }
        )

    return _build_true_test_report(results, project, today)


# ══════════════════════════════════════════════════════════════════
# 入口：分流
# ══════════════════════════════════════════════════════════════════
async def _execute_body(params: Dict[str, Any]) -> Dict[str, Any]:
    params = _hydrate_params(params)
    mode = str(params.get("mode") or params.get("test_execution_mode") or "").strip().lower()
    code = params.get("code")
    if code and str(code).strip():
        return await _run_pytest(params)

    # Explicit pytest must not silently greenwash via document_check (0 cases / APPROVED).
    if mode in ("pytest", "code_pytest"):
        today = _dt.date.today().isoformat()
        return {
            "success": False,
            "error": "pytest_mode_missing_code",
            "header": {
                "report_id": f"TR-{today.replace('-', '')}-0000",
                "project": str(params.get("project") or ""),
                "test_mode": "pytest",
                "date": today,
                "executor": "test_executor",
            },
            "meta": {
                "total_test_cases": 0,
                "passed": 0,
                "failed": 0,
                "warnings": 0,
                "pass_rate": 0,
            },
            "test_results": [],
            "bug_summary": {
                "total_bugs": 1,
                "bugs": [
                    {
                        "id": "ENV-NO-CODE",
                        "severity": "critical",
                        "title": "pytest 模式缺少可执行代码产物",
                        "description": (
                            "test_execution_mode=pytest 但未收到 code / "
                            "project_scaffold / frontend_code / backend_code 的 ## FILE: 正文"
                        ),
                    }
                ],
            },
            "recommendation": "NEEDS_FIX",
        }

    agent_app = params.get("agent_app")
    cases = _extract_questions(params.get("test_cases"))

    # Explicit conversation-only (legacy soft mode)
    if mode == "agent_conversation":
        if agent_app and "agent_manifest.json" in str(agent_app):
            return await _run_agent_conversation(params)
        return await _run_document_check(params)

    # Default / agent_true_test: 测真 (platform_check / skill_invoke / page_smoke / conversation)
    if agent_app or cases:
        wants_true = mode in ("agent_true_test", "true_test", "skill_invoke", "") or any(
            isinstance(c, dict)
            and (
                c.get("execution")
                or c.get("invoke")
                or c.get("platform_check")
                or c.get("asserts")
                or c.get("assertions")
            )
            for c in cases
        )
        # Empty mode + agent_app → true test (conversation cases still classified per-case)
        # 套件总超时由 execute() 统一 wait_for，避免内外双 90s 把 32 条对话测掐死。
        if wants_true or mode in ("agent_true_test", "true_test", ""):
            return await _run_agent_true_test(params)

    if agent_app and "agent_manifest.json" in str(agent_app):
        return await _run_agent_conversation(params)
    return await _run_document_check(params)


def _suite_timeout_sec(params: Dict[str, Any] | None) -> float:
    """整套用例墙钟上限（秒）。对话测真按条数放大，避免 32×LLM 被 90s 必杀。

    Args:
        params: skill 入参（含 mode / test_cases / code 产物）。

    Returns:
        wait_for 秒数；pytest/代码≥300，测真按用例数 [300,900]，其余 90。
    """
    p = params or {}
    mode = str(p.get("mode") or p.get("test_execution_mode") or "").strip().lower()
    has_code = bool(str(p.get("code") or "").strip()) or any(
        "## FILE:" in _artifact_text(p.get(k))
        for k in _CODE_ARTIFACT_KEYS
        if k != "code"
    )
    if mode in ("pytest", "code_pytest") or has_code:
        return 300.0
    n = len(_extract_questions(p.get("test_cases")))
    if mode in ("agent_true_test", "true_test", "skill_invoke", "agent_conversation") or n > 0:
        # ~25–30s/条（含 conversation LLM）；上限 15min，与 SKILL.md timeout 对齐
        return float(min(900.0, max(300.0, n * 30.0)))
    return 90.0


async def execute(params: Dict[str, Any]) -> Dict[str, Any]:
    """Skill entry. Hard cap so nested true_test cannot hold ReAct forever.

    Args:
        params: params 参数。
    """
    import asyncio

    timeout = _suite_timeout_sec(params)

    try:
        return await asyncio.wait_for(_execute_body(params), timeout=timeout)
    except asyncio.TimeoutError:
        return {
            "success": False,
            "error": "test_executor_timeout",
            "header": {"title": "测试执行超时", "date": _dt.date.today().isoformat()},
            "test_results": [],
            "recommendation": "NEEDS_FIX",
            "timeout_sec": timeout,
        }
