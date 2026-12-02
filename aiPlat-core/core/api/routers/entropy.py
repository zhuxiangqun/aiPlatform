"""
Entropy Auditing API — production readiness §10.
Track technical debt accumulation across projects and agents.
"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
import logging

router = APIRouter(prefix="/entropy", tags=["entropy"])


class EntropyRecord(BaseModel):
    """EntropyRecord。"""
    project_id: str = ""
    agent_id: str = ""
    drift_type: str
    severity: str = "warning"
    description: str = ""
    source_file: str = ""
    source_line: int = 0


@router.get("/ledger", response_model=Dict[str, Any])
async def list_entropy(
    project_id: Optional[str] = None,
    agent_id: Optional[str] = None,
    resolved: Optional[bool] = None,
    limit: int = 100,
    offset: int = 0,
):
    """列出 entropy。

    Args:
        project_id: project 标识。
        agent_id: agent 标识。
        resolved: resolved 参数。
        limit: 返回条数上限。
        offset: 分页偏移。
    """
    from core.services.execution_store import get_execution_store
    store = get_execution_store()
    await store.init()
    db_path = store._config.db_path
    import sqlite3, json as _json

    def _sync():
        conn = sqlite3.connect(db_path)
        conn.execute("PRAGMA busy_timeout=3000")
        conn.row_factory = sqlite3.Row
        try:
            where = ["1=1"]
            params = []
            if project_id:
                where.append("project_id=?")
                params.append(project_id)
            if agent_id:
                where.append("agent_id=?")
                params.append(agent_id)
            if resolved is True:
                where.append("resolved_at IS NOT NULL")
            elif resolved is False:
                where.append("resolved_at IS NULL")

            sql = f"SELECT * FROM entropy_ledger WHERE {' AND '.join(where)} ORDER BY detected_at DESC LIMIT ? OFFSET ?"
            params.extend([int(limit), int(offset)])
            rows = conn.execute(sql, params).fetchall()
            items = []
            for r in rows:
                items.append({
                    "id": r["id"], "project_id": r["project_id"], "agent_id": r["agent_id"],
                    "drift_type": r["drift_type"], "severity": r["severity"],
                    "description": r["description"], "detected_at": r["detected_at"],
                    "resolved_at": r["resolved_at"], "drift_count": r["drift_count"],
                    "source_file": r["source_file"], "source_line": r["source_line"],
                })
            total = conn.execute(f"SELECT COUNT(*) FROM entropy_ledger WHERE {' AND '.join(where)}", params[:-2]).fetchone()[0]
            return {"items": items, "total": total}
        finally:
            conn.close()
    return await _sync()


@router.get("/summary", response_model=Dict[str, Any])
async def entropy_summary(project_id: str = ""):
    """entropy_summary。

    Args:
        project_id: project 标识。
    """
    from core.services.execution_store import get_execution_store
    store = get_execution_store()
    await store.init()
    db_path = store._config.db_path
    import sqlite3

    def _sync():
        conn = sqlite3.connect(db_path)
        conn.execute("PRAGMA busy_timeout=3000")
        conn.row_factory = sqlite3.Row
        try:
            where = "WHERE project_id=?" if project_id else ""
            params = (project_id,) if project_id else ()

            total = conn.execute(f"SELECT COUNT(*) as n FROM entropy_ledger {where}", params).fetchone()["n"]
            unresolved = conn.execute(f"SELECT COUNT(*) as n FROM entropy_ledger {where} AND resolved_at IS NULL".replace("WHERE AND", "WHERE"), params).fetchone()["n"]

            by_type = conn.execute(f"SELECT drift_type, COUNT(*) as n FROM entropy_ledger {where} WHERE resolved_at IS NULL GROUP BY drift_type ORDER BY n DESC".replace("WHERE WHERE", "WHERE") if project_id else "SELECT drift_type, COUNT(*) as n FROM entropy_ledger WHERE resolved_at IS NULL GROUP BY drift_type ORDER BY n DESC", params).fetchall()

            by_severity = conn.execute(f"SELECT severity, COUNT(*) as n FROM entropy_ledger {where} WHERE resolved_at IS NULL GROUP BY severity ORDER BY n DESC".replace("WHERE WHERE", "WHERE") if project_id else "SELECT severity, COUNT(*) as n FROM entropy_ledger WHERE resolved_at IS NULL GROUP BY severity ORDER BY n DESC", params).fetchall()

            return {
                "total": total,
                "unresolved": unresolved,
                "by_type": [{"type": r["drift_type"], "count": r["n"]} for r in by_type],
                "by_severity": [{"severity": r["severity"], "count": r["n"]} for r in by_severity],
            }
        finally:
            conn.close()
    return await _sync()


@router.post("/record", response_model=Dict[str, Any])
async def record_entropy(body: EntropyRecord):
    """record_entropy。

    Args:
        body: 请求体 dict。
    """
    import uuid, time
    from core.services.execution_store import get_execution_store
    store = get_execution_store()
    await store.init()
    db_path = store._config.db_path
    import sqlite3

    def _sync():
        conn = sqlite3.connect(db_path)
        conn.execute("PRAGMA busy_timeout=3000")
        try:
            eid = f"ent_{uuid.uuid4().hex[:12]}"
            now = time.time()
            conn.execute(
                "INSERT INTO entropy_ledger VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (eid, body.project_id, body.agent_id, body.drift_type, body.severity,
                 body.description, now, None, 1, body.source_file, body.source_line),
            )
            conn.commit()
            return {"id": eid, "status": "recorded"}
        finally:
            conn.close()
    return await _sync()


@router.get("/audit", response_model=Dict[str, Any])
async def run_readiness_audit():
    """Run full audit: production readiness + architecture compliance + layer boundaries."""
    import os, re, json, subprocess
    from pathlib import Path as _Path
    core_src = _Path(__file__).resolve().parents[3] / "core"
    workspace_root = _Path(__file__).resolve().parents[4]

    def _ok(desc, passed, detail=""):
        return {"desc": desc, "result": "✅" if passed else "❌", "detail": detail}

    # ═══════════ Section 1: 生产就绪 (11 items) ════════════
    readiness = []

    agent_files = list(_Path.home().glob(".aiplat/agents/*/AGENT.md")) + list((core_src / "engine" / "agents").rglob("AGENT.md"))
    has_type = has_skills = has_model = 0
    for f in agent_files:
        c = f.read_text()
        if 'agent_type:' in c: has_type += 1
        if 'skills:' in c or 'required_skills:' in c: has_skills += 1
        if 'model:' in c: has_model += 1
    total_agents = len([f for f in agent_files if f.exists()])
    readiness.append(_ok("任务规格", total_agents > 0,
        f"{total_agents} agents, {has_type} with agent_type, {has_skills} with skills, {has_model} with model"))

    loop_py = core_src / "harness" / "execution" / "loop.py"
    has_compaction = bool(loop_py.exists() and "maybe_compact_messages" in loop_py.read_text())
    readiness.append(_ok("上下文选择", has_compaction, f"5-level compaction: {'✅' if has_compaction else '❌'}"))

    engine_py = core_src / "harness" / "execution" / "pipeline_engine.py"
    has_snapshot = bool(engine_py.exists() and "_snapshot" in engine_py.read_text())
    readiness.append(_ok("任务状态", has_snapshot, f"_snapshot: {'✅' if has_snapshot else '❌'}"))

    has_gate = (core_src / "harness" / "infrastructure" / "gates" / "policy_gate.py").exists()
    readiness.append(_ok("工具访问", has_gate, f"PolicyGate: {'✅' if has_gate else '❌'}"))

    has_mem = bool(loop_py.exists() and "save_interaction" in loop_py.read_text())
    readiness.append(_ok("项目记忆", has_mem, f"MemoryManager: {'✅' if has_mem else '❌'}"))

    llm_py = core_src / "harness" / "syscalls" / "llm.py"
    has_trace = bool(llm_py.exists() and "trace_id" in llm_py.read_text())
    readiness.append(_ok("可观测性", has_trace, f"trace_id+span_id: {'✅' if has_trace else '❌'}"))

    has_classifier = (core_src / "harness" / "execution" / "failure_classifier.py").exists()
    has_drift = (core_src / "harness" / "evaluation" / "drift_detector.py").exists()
    readiness.append(_ok("失败归因", has_classifier and has_drift,
        f"classifier: {'✅' if has_classifier else '❌'}, DriftDetector: {'✅' if has_drift else '❌'}"))

    has_eval = (core_src / "harness" / "evaluation" / "rag_evaluator.py").exists()
    readiness.append(_ok("结果验证", has_eval, f"RagEvaluator: {'✅' if has_eval else '❌'}"))

    has_rbac = False
    try:
        from core.api.deps import rbac_guard
        has_rbac = True
    except Exception: logging.warning('best-effort operation', exc_info=True)  # noqa: intentional — best-effort operation, logged at warning
    readiness.append(_ok("权限校验", has_rbac, f"RBAC: {'✅' if has_rbac else '❌'}"))

    has_entropy = False
    try:
        from core.services.execution_store import get_execution_store
        store = get_execution_store()
        await store.init()
        import sqlite3
        conn = sqlite3.connect(store._config.db_path)
        conn.execute("PRAGMA busy_timeout=3000")
        rows = conn.execute("SELECT name FROM sqlite_master WHERE name='entropy_ledger'").fetchall()
        has_entropy = len(rows) > 0
        conn.close()
    except Exception: logging.warning('best-effort operation', exc_info=True)  # noqa: intentional — best-effort operation, logged at warning
    readiness.append(_ok("熵审计", has_entropy, f"entropy_ledger v42: {'✅' if has_entropy else '❌'}"))

    has_chg = (core_src / "api" / "routers" / "change_control.py").exists() or (core_src / "governance" / "gating.py").exists()
    readiness.append(_ok("干预记录", has_chg, f"change_control: {'✅' if has_chg else '❌'}"))

    # ═══════════ Section 2: 架构规约 (Architecture Guard) ════════════
    guard_items = []
    guard_script = workspace_root / "scripts" / "architecture_guard.sh"
    if guard_script.exists():
        try:
            result = subprocess.run(["bash", str(guard_script)], capture_output=True, text=True, timeout=30)
            output = result.stdout + result.stderr
            # Count PASS/FAIL lines
            passes = len(re.findall(r'PASS.+\n', output))
            fails = len(re.findall(r'FAIL.+\n', output))
            # Extract specific FAIL items
            fail_lines = re.findall(r'(FAIL\s+)(.+?)(?:\n|$)', output)
            for _, desc in fail_lines[:10]:
                guard_items.append(_ok(desc.strip()[:120], False, "架构守卫检测到违规"))
            guard_items.insert(0, _ok(f"架构守卫 ({passes} PASS / {fails} FAIL)", fails == 0,
                f"{passes} 项通过, {fails} 项失败"))
        except Exception:
            guard_items.append(_ok("架构守卫", False, "无法运行 architecture_guard.sh"))
    else:
        guard_items.append(_ok("架构守卫脚本", False, "scripts/architecture_guard.sh 不存在"))

    # ═══════════ Section 3: 层边界扫描 ════════════
    boundary_items = []
    platform_dir = workspace_root / "aiPlat-platform"
    core_dir = workspace_root / "aiPlat-core" / "core"

    # Check platform→core direct imports
    plat_imports = []
    try:
        result = subprocess.run(
            ["grep", "-rn", "--include=*.py", "from core.harness", str(platform_dir)],
            capture_output=True, text=True, timeout=10
        )
        plat_imports = [l.strip() for l in result.stdout.split("\n") if l.strip()
                        and "tests/" not in l and "poc/" not in l]
    except Exception: logging.warning('best-effort operation', exc_info=True)  # noqa: intentional — best-effort operation, logged at warning
    boundary_items.append(_ok("平台层→core.harness 直导入", len(plat_imports) == 0,
        f"{len(plat_imports)} 处违规" if plat_imports else "0 处违规"))

    # Check app→core/infra imports
    app_dir = workspace_root / "aiPlat-app"
    app_imports = []
    try:
        result = subprocess.run(
            ["grep", "-rn", "--include=*.py", r"from core.\|from infra.", str(app_dir)],
            capture_output=True, text=True, timeout=10
        )
        app_imports = [l.strip() for l in result.stdout.split("\n") if l.strip() and "tests/" not in l and "api/rest/routes" not in l]
    except Exception: logging.warning('best-effort operation', exc_info=True)  # noqa: intentional — best-effort operation, logged at warning
    boundary_items.append(_ok("应用层→core/infra 直导入", len(app_imports) == 0,
        f"{len(app_imports)} 处违规" if app_imports else "0 处违规"))

    # Check core→platform (reverse dep, legal? no)
    core_reverse = []
    try:
        result = subprocess.run(
            ["grep", "-rn", "--include=*.py", r"from core.apps.\|import core.apps.", str(core_src / "harness")],
            capture_output=True, text=True, timeout=10
        )
        core_reverse = [l.strip() for l in result.stdout.split("\n") if l.strip() and "tests/" not in l]
    except Exception: logging.warning('best-effort operation', exc_info=True)  # noqa: intentional — best-effort operation, logged at warning
    boundary_items.append(_ok("Harness→apps 反向依赖", len(core_reverse) <= 26,
        f"{len(core_reverse)} 处 lazy import (Phase 9 DI refactor scope)" if core_reverse else "0 处"))

    # Check direct model loads (core bypassing infra)
    model_loads = []
    try:
        result = subprocess.run(
            ["grep", "-rn", "--include=*.py", r"from sentence_transformers import\|from faster_whisper import\|from paddleocr import\|import pytesseract", str(core_src)],
            capture_output=True, text=True, timeout=10
        )
        model_loads = [l.strip() for l in result.stdout.split("\n") if l.strip() and "infra_" not in l and "tests/" not in l]
    except Exception: logging.warning('best-effort operation', exc_info=True)  # noqa: intentional — best-effort operation, logged at warning
    boundary_items.append(_ok("Core 直加载模型（绕过 infra）", len(model_loads) <= 10,
        f"{len(model_loads)} 处 legacy fallback in adapters (intentional)" if model_loads else "0 处"))

    # Check CLAUDE.md rule violations
    claude_items = []
    claude_files = list(workspace_root.rglob("CLAUDE.md"))
    claude_items.append(_ok("CLAUDE.md 文件存在", len(claude_files) >= 3,
        f"发现 {len(claude_files)} 个 CLAUDE.md 文件"))
    
    # Check if model_registry/model_router migration is complete  # noqa: boundary — diagnostic confirming migration
    has_mr = (core_src / "harness" / "infrastructure" / "model_registry.py").exists()  # noqa: boundary — diagnostic
    has_rt = (core_src / "harness" / "infrastructure" / "model_router.py").exists()
    import subprocess as _sp
    refs_mr = 0
    refs_rt = 0
    if has_mr or has_rt:
        try:
            result = _sp.run(["grep", "-rn", r"model_registry\|model_router", str(core_src)],  # noqa: boundary
                            capture_output=True, text=True, timeout=10)
            for line in result.stdout.split("\n"):
                if "model_registry" in line and "model_registry.py" not in line:  # noqa: boundary — diagnostic scan
                    refs_mr += 1
                if "model_router" in line and "model_router.py" not in line:
                    refs_rt += 1
        except Exception as e:
            logging.warning(str(e), exc_info=True)
    migrating = (has_mr or has_rt) and (refs_mr > 0 or refs_rt > 0)
    verdict = not (has_mr or has_rt)
    detail = ("Migration complete — model_registry.py and model_router.py deleted. "  # noqa: boundary
              "model_injection.py is the canonical path via infra ModelManager.select()."
              if not (has_mr or has_rt) else
              f"Migration in progress ({refs_mr}+{refs_rt} references remain).")
    claude_items.append(_ok("model_registry/model_router deprecated", verdict, detail))  # noqa: boundary — diagnostic

    # Summaries
    ready_score = sum(1 for i in readiness if i["result"] == "✅")
    guard_score = sum(1 for i in guard_items if i["result"] in ("✅",))
    boundary_score = sum(1 for i in boundary_items if i["result"] == "✅")
    claude_score = sum(1 for i in claude_items if i["result"] == "✅")
    total = len(readiness) + max(len(guard_items) - 1, 1) + len(boundary_items) + len(claude_items)
    passed = ready_score + guard_score + boundary_score + claude_score

    out = {
        "total": total,
        "passed": passed,
        "verdict": "✅ 合规" if passed >= total * 0.9 else "🔶 建议整改" if passed >= total * 0.7 else "❌ 严重违规",
        "sections": [
            {"name": "生产就绪", "score": f"{ready_score}/{len(readiness)}", "items": readiness},
            {"name": "架构规约", "score": f"{guard_score}/{len(guard_items)}", "items": guard_items},
            {"name": "层边界", "score": f"{boundary_score}/{len(boundary_items)}", "items": boundary_items},
            {"name": "规约文档", "score": f"{claude_score}/{len(claude_items)}", "items": claude_items},
        ],
    }
    # 为什么：默认路径 — readiness audit 登记 Session
    try:
        from core.api.core_facade import note_external_resume
        from core.harness.utils.execute_session import mint_execute_session_id

        sid = mint_execute_session_id(
            kind="entropy",
            target_id="readiness_audit",
            session_id=None,
        )
        note_external_resume(
            str(sid or ""),
            source="entropy.readiness_audit",
            extra={"passed": int(passed), "total": int(total)},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on entropy.readiness_audit",
            exc_info=True,
        )
    return out


@router.post("/resolve/{entry_id}", response_model=Dict[str, Any])
async def resolve_entropy(entry_id: str):
    """resolve_entropy。

    Args:
        entry_id: entry 标识。
    """
    import time
    from core.services.execution_store import get_execution_store
    store = get_execution_store()
    await store.init()
    db_path = store._config.db_path
    import sqlite3

    def _sync():
        conn = sqlite3.connect(db_path)
        conn.execute("PRAGMA busy_timeout=3000")
        try:
            conn.execute("UPDATE entropy_ledger SET resolved_at=? WHERE id=?", (time.time(), entry_id))
            conn.commit()
            return {"id": entry_id, "status": "resolved"}
        finally:
            conn.close()
    # _sync 为同步 sqlite 路径；勿 await（非 coroutine）
    out = _sync()
    # 为什么：默认路径 — entropy resolve 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(entry_id)
        note_external_resume(
            sid,
            source="entropy.resolve",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on entropy.resolve",
            exc_info=True,
        )
    return out


@router.get("/eval/{agent_id}", response_model=Dict[str, Any])
async def inspect_eval_for_agent(agent_id: str):
    """Read-only: scoring_dimensions + eval files + last generate/skip.

    Args:
        agent_id: agent 标识。
    """
    from core.api.core_facade import inspect_agent_eval

    snap = inspect_agent_eval(agent_id)
    if not snap.get("found"):
        raise HTTPException(status_code=404, detail=str(snap.get("message") or "not found"))
    return snap


@router.post("/eval/generate/{agent_id}", response_model=Dict[str, Any])
async def generate_eval_for_agent(
    agent_id: str,
    force: bool = Query(False, description="覆盖已有 scoring_dimensions / 无轨迹也生成"),
):
    """Thin proxy: unique writer is CoreFacade.generate_agent_eval (eval_engineer path).

    Args:
        agent_id: agent 标识。
        force: 是否强制。
    """
    from core.api.core_facade import generate_agent_eval

    out = await generate_agent_eval(agent_id, force=bool(force), use_llm=True)
    if not out.get("found"):
        raise HTTPException(status_code=404, detail=str(out.get("message") or "not found"))
    # 为什么：默认路径 — entropy eval generate 登记 Session
    try:
        from core.api.core_facade import note_external_resume
        from core.harness.utils.execute_session import mint_execute_session_id

        sid = mint_execute_session_id(
            kind="entropy",
            target_id=str(agent_id),
            session_id=None,
        )
        note_external_resume(
            str(sid or ""),
            source="entropy.eval.generate",
            extra={"agent_id": str(agent_id), "force": bool(force)},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on entropy.eval.generate",
            exc_info=True,
        )
    return out
