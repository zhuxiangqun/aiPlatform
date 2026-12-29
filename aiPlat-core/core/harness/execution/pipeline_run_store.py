"""
PipelineRunStore — single source of truth for pipeline state.

Replaces the fragmented JSON + dict + SQLite persistence with a
single SQLite database (WAL mode, busy_timeout=5000) that is the
sole writer of pipeline progress.

All write operations include a retry wrapper (3 attempts, 100ms wait)
to handle SQLITE_BUSY from multi-worker concurrent access.
"""

from __future__ import annotations

import json
import logging
import os
import sqlite3
import time as _time
from functools import wraps
from typing import Any, Dict, List, Optional, Tuple

from core.utils.paths import get_aiplat_data_dir

_log = logging.getLogger("aiplat.pipeline.store")

_DB_PATH = os.path.join(get_aiplat_data_dir("data"), "pipeline_runs.db")
_BUSY_TIMEOUT_MS = 5000


def _looks_like_artifact_path(text: object) -> bool:
    """判断字符串是否像产物文件路径（非 JSON 正文）。

    Args:
        text: artifact_output 原始值。
    """
    if not isinstance(text, str):
        return False
    s = text.strip()
    if len(s) > 512 or len(s) < 2:
        return False
    if s.startswith("{") or s.startswith("["):
        return False
    norm = s.replace("\\", "/")
    return (
        norm.startswith("/")
        or norm.startswith("~/")
        or (len(norm) > 2 and norm[1] == ":" and norm[2] == "/")
    ) and (
        norm.endswith(".json")
        or norm.endswith(".md")
        or "/output/" in norm
    )


def _token_fields_from_run(run: Any) -> Dict[str, Any]:
    """从 pipeline_runs 行抽出工厂页 token 字段。

    Args:
        run: ``sqlite3.Row`` 或 dict。
    """
    d = dict(run) if run is not None else {}
    out: Dict[str, Any] = {
        "tokens_used": int(d.get("tokens_used") or 0),
        "tokens_budget": int(d.get("tokens_budget") or 0),
    }
    raw = d.get("tokens_json") or ""
    if raw:
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                out["stage_tokens"] = parsed
        except json.JSONDecodeError:
            pass  # noqa: schema-idempotent
    try:
        out["cost_used_usd"] = float(d.get("cost_used_usd") or 0)
    except (TypeError, ValueError):
        pass  # noqa: schema-idempotent
    return out


def _retry_on_busy(max_attempts: int = 3, wait_ms: int = 100):
    """Retry decorator for SQLITE_BUSY errors."""

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_err = None
            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except sqlite3.OperationalError as e:
                    if "database is locked" in str(e).lower() or "busy" in str(e).lower():
                        last_err = e
                        if attempt < max_attempts - 1:
                            _time.sleep(wait_ms / 1000.0)
                        continue
                    raise
            raise last_err  # type: ignore[misc]

        return wrapper

    return decorator


class PipelineRunStore:
    """SQLite-backed pipeline run & stage store.

    Usage:
        store = PipelineRunStore()
        run_id = store.create_run("prj_abc")
        store.update_stage(run_id, "canvas_node_1", stage_idx=0,
                           status="running", progress={"current_step": 3})
    """

    def __init__(self, db_path: str = _DB_PATH):
        """初始化。

        Args:
            db_path: db_path 参数。
        """
        self._db_path = db_path
        self._ensure_db()

    # ── Connection management ────────────────────────────────────

    def _get_conn(self) -> sqlite3.Connection:
        os.makedirs(os.path.dirname(self._db_path), exist_ok=True)
        conn = sqlite3.connect(self._db_path, timeout=10)
        conn.execute(f"PRAGMA busy_timeout = {_BUSY_TIMEOUT_MS};")
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        conn.row_factory = sqlite3.Row
        return conn

    def _ensure_db(self) -> None:
        conn = self._get_conn()
        try:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS pipeline_runs (
                    run_id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    phase TEXT NOT NULL DEFAULT 'executing',
                    current_stage_idx INTEGER NOT NULL DEFAULT 0,
                    total_stages INTEGER NOT NULL DEFAULT 0,
                    tokens_used INTEGER NOT NULL DEFAULT 0,
                    tokens_budget INTEGER NOT NULL DEFAULT 0,
                    pass_rate REAL NOT NULL DEFAULT 0.0,
                    error_message TEXT DEFAULT '',
                    started_at TEXT NOT NULL DEFAULT '',
                    finished_at TEXT NOT NULL DEFAULT '',
                    updated_at TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS pipeline_stages (
                    run_id TEXT NOT NULL,
                    stage_id TEXT NOT NULL,
                    stage_idx INTEGER NOT NULL DEFAULT 0,
                    agent_id TEXT NOT NULL DEFAULT '',
                    skill_name TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'pending',
                    progress_json TEXT NOT NULL DEFAULT '',
                    artifact_key TEXT NOT NULL DEFAULT '',
                    artifact_output TEXT NOT NULL DEFAULT '',
                    elapsed_sec REAL NOT NULL DEFAULT 0.0,
                    error_message TEXT NOT NULL DEFAULT '',
                    started_at TEXT NOT NULL DEFAULT '',
                    finished_at TEXT NOT NULL DEFAULT '',
                    PRIMARY KEY (run_id, stage_id)
                );

                CREATE INDEX IF NOT EXISTS idx_pipeline_runs_project
                    ON pipeline_runs(project_id);

                CREATE INDEX IF NOT EXISTS idx_pipeline_stages_run
                    ON pipeline_stages(run_id);

                -- ── P2-A1: append-only event log (event-sourced complement) ──
                CREATE TABLE IF NOT EXISTS pipeline_run_events (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    stage_id TEXT NOT NULL DEFAULT '',
                    payload TEXT NOT NULL DEFAULT '{}',
                    created_at REAL NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_run_events_run
                    ON pipeline_run_events(run_id, seq);
            """)
            # ── v3.1 migration: HITL fields (idempotent — ignore if already exist) ──
            for col, col_type in [
                ("_hitl_stage_id", "TEXT DEFAULT ''"),
                ("_hitl_phase_name", "TEXT DEFAULT ''"),
                ("_hitl_output_artifact", "TEXT DEFAULT ''"),
            ]:
                try:
                    conn.execute(f"ALTER TABLE pipeline_runs ADD COLUMN {col} {col_type}")
                except Exception:
                    pass  # noqa: schema-idempotent
            # ── v3.2: full stage config persistence (for restart recovery) ──
            for col, col_type in [
                ("output_artifact", "TEXT DEFAULT ''"),
                ("hitl", "INTEGER DEFAULT 0"),
                ("hitl_phase", "TEXT DEFAULT ''"),
                ("agent_name", "TEXT DEFAULT ''"),
                ("input_artifacts", "TEXT DEFAULT ''"),
            ]:
                try:
                    conn.execute(f"ALTER TABLE pipeline_stages ADD COLUMN {col} {col_type}")
                except Exception:
                    pass  # noqa: schema-idempotent
            # ── v3.3: cross-worker HITL signal ──
            try:
                conn.execute("ALTER TABLE pipeline_runs ADD COLUMN _hitl_action TEXT DEFAULT ''")
            except Exception:
                pass  # noqa: schema-idempotent
            # ── v3.4: one-shot migration (inline blob → filesystem path) ──
            # Why: old _ensure_db ran UPDATE every open and wiped inline raw_output
            # that was not yet rewritten as a /path → get_full_state lost artifacts.
            try:
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS pipeline_schema_meta ("
                    "key TEXT PRIMARY KEY, value TEXT NOT NULL DEFAULT '')"
                )
                _v34 = conn.execute(
                    "SELECT 1 FROM pipeline_schema_meta WHERE key='v34_inline_cleared'"
                ).fetchone()
                if not _v34:
                    conn.execute(
                        "UPDATE pipeline_stages SET artifact_output = '' "
                        "WHERE LENGTH(artifact_output) > 200 "
                        "AND artifact_output NOT LIKE '/%'"
                    )
                    conn.execute(
                        "INSERT OR REPLACE INTO pipeline_schema_meta(key, value) "
                        "VALUES ('v34_inline_cleared', '1')"
                    )
            except Exception:
                pass  # noqa: schema-idempotent
            # ── v3.5: _progress persistence for frontend stage tracking ──
            try:
                conn.execute("ALTER TABLE pipeline_runs ADD COLUMN _progress_json TEXT DEFAULT ''")
            except Exception:
                pass  # noqa: schema-idempotent
            # ── v3.6: output_dir persistence (survive restart → artifact file paths) ──
            try:
                conn.execute("ALTER TABLE pipeline_runs ADD COLUMN output_dir TEXT DEFAULT ''")
            except Exception:
                pass  # noqa: schema-idempotent
            # ── v3.7: project display fields for test reports / UI ──
            for col, col_type in [
                ("app_name", "TEXT DEFAULT ''"),
                ("description", "TEXT DEFAULT ''"),
                ("tokens_json", "TEXT DEFAULT ''"),
                ("cost_used_usd", "REAL DEFAULT 0"),
            ]:
                try:
                    conn.execute(f"ALTER TABLE pipeline_runs ADD COLUMN {col} {col_type}")
                except Exception:
                    pass  # noqa: schema-idempotent
            # ── v3.8: stage config_json — coding closed-loop / refactor_sop on resume ──
            try:
                conn.execute(
                    "ALTER TABLE pipeline_stages ADD COLUMN config_json TEXT DEFAULT ''"
                )
            except Exception:
                pass  # noqa: schema-idempotent
            conn.commit()
        finally:
            conn.close()

    # ── Run-level operations ─────────────────────────────────────

    @_retry_on_busy(max_attempts=3, wait_ms=100)
    def _execute(self, sql: str, params: tuple = ()) -> None:
        conn = self._get_conn()
        try:
            conn.execute(sql, params)
            conn.commit()
        finally:
            conn.close()

    def create_run(
        self,
        run_id: str,
        project_id: str,
        total_stages: int = 0,
        tokens_budget: int = 0,
    ) -> None:
        """创建 run。

        Args:
            run_id: 运行 ID。
            project_id: project 标识。
            total_stages: total_stages 参数。
            tokens_budget: tokens_budget 参数。
        """
        now = _time.strftime("%Y-%m-%dT%H:%M:%S")
        self._execute(
            """INSERT OR REPLACE INTO pipeline_runs
               (run_id, project_id, phase, current_stage_idx, total_stages,
                tokens_budget, started_at, updated_at)
               VALUES (?, ?, 'executing', 0, ?, ?, ?, ?)""",
            (run_id, project_id, total_stages, tokens_budget, now, now),
        )

    def update_run_phase(self, run_id: str, phase: str, error: str = "") -> None:
        """更新 run_phase。

        Args:
            run_id: 运行 ID。
            phase: phase 参数。
            error: error 参数。
        """
        now = _time.strftime("%Y-%m-%dT%H:%M:%S")
        finished = now if phase in ("done", "failed", "cancelled") else ""
        self._execute(
            """UPDATE pipeline_runs
               SET phase = ?, error_message = ?, finished_at = ?,
                   updated_at = ?
               WHERE run_id = ?""",
            (phase, error, finished, now, run_id),
        )

    # ── P2-A1: append-only event log (event-sourced complement) ──

    def append_run_event(self, run_id: str, event_type: str, stage_id: str = "",
                         payload: Optional[Dict[str, Any]] = None) -> None:
        """Append an event to the run's append-only log (P2-A1).

        生产进度写入请走 ``emit_session_event``（Phase B 门面）；本方法为门面适配后端。
        B6 守卫禁止在 session_events 外对新的 positional 调用点加旁路。

        Args:
            run_id: 运行 ID。
            event_type: event_type 参数。
            stage_id: stage 标识。
            payload: 载荷 dict。
        """
        import json as _json
        self._execute(
            """INSERT INTO pipeline_run_events
               (run_id, event_type, stage_id, payload, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            (run_id, event_type, stage_id,
             _json.dumps(payload or {}, ensure_ascii=False),
             _time.time()),
        )

    def list_run_events(self, run_id: str, limit: int = 500) -> List[Dict[str, Any]]:
        """Read back events in append order (for replay / UI timeline).

        Args:
            run_id: 运行 ID。
            limit: 返回条数上限。
        """
        import json as _json
        conn = self._get_conn()
        try:
            rows = conn.execute(
                """SELECT seq, run_id, event_type, stage_id, payload, created_at
                   FROM pipeline_run_events WHERE run_id = ?
                   ORDER BY seq ASC LIMIT ?""",
                (run_id, int(limit)),
            ).fetchall()
        finally:
            conn.close()
        out = []
        for r in rows or []:
            try:
                payload = _json.loads(r[4]) if r[4] else {}
            except Exception:  # noqa: BLE001
                payload = {}
            out.append({
                "seq": r[0], "run_id": r[1], "event_type": r[2],
                "stage_id": r[3], "payload": payload, "created_at": r[5],
            })
        return out

    def replay_run_events(self, run_id: str) -> Optional[Dict[str, Any]]:
        """P2-A1 phase 2: fold the append-only event log into a run state snapshot.

        Args:
            run_id: 运行 ID。
        """
        evs = self.list_run_events(run_id, limit=5000)
        if not evs:
            return None

        phase = "executing"
        current_stage_idx = 0
        pass_rate = 0.0
        stage_ids: List[str] = []
        terminal = {"pipeline_finished", "pipeline_failed", "pipeline_cancelled", "pipeline_paused"}
        terminal_phase = {"pipeline_finished": "done", "pipeline_failed": "failed",
                          "pipeline_cancelled": "cancelled", "pipeline_paused": "paused"}
        hitl_state_name = "review"  # mapped state for pipeline_hitl (not a business concept)
        last_terminal = ""

        for e in evs:
            evt = e.get("event_type", "")
            payload = e.get("payload") or {}
            if evt == "pipeline_started":
                phase = "executing"
            elif evt == "pipeline_forked":
                # Fork 会话：继承分叉点状态（事件源纯度——子 run 状态可从自身事件重建）
                phase = "executing"
                current_stage_idx = int(payload.get("current_stage_idx") or current_stage_idx)
                try:
                    pass_rate = float(payload.get("pass_rate") or pass_rate)
                except (TypeError, ValueError):
                    pass  # noqa: schema-idempotent
            elif evt in terminal:
                last_terminal = evt
                phase = terminal_phase[evt]
                # Terminal events carry the final progress too
                current_stage_idx = int(payload.get("current_stage_idx") or current_stage_idx)
                try:
                    pass_rate = float(payload.get("pass_rate") or pass_rate)
                except (TypeError, ValueError):
                    pass  # noqa: schema-idempotent
            elif evt == "pipeline_hitl":
                phase = hitl_state_name
            elif evt == "pipeline_progress":
                phase = payload.get("phase") or phase
                current_stage_idx = int(payload.get("current_stage_idx") or current_stage_idx)
                try:
                    pass_rate = float(payload.get("pass_rate") or pass_rate)
                except (TypeError, ValueError):
                    pass  # noqa: schema-idempotent
            if e.get("stage_id"):
                if e["stage_id"] not in stage_ids:
                    stage_ids.append(e["stage_id"])

        return {
            "run_id": run_id,
            "phase": phase,
            "current_stage_idx": current_stage_idx,
            "pass_rate": pass_rate,
            "stages_visited": stage_ids,
            "event_count": len(evs),
            "last_terminal_event": last_terminal or None,
            "derived": True,  # marker: this is the event-sourced view
        }

    def fork_run_from_events(
        self,
        source_run_id: str,
        new_run_id: str,
        project_id: str = "",
        *,
        note: str = "",
    ) -> Optional[Dict[str, Any]]:
        """Fork a new run from an existing run's event log (DSH fork / Codex thread/fork aligned).

        Args:
            source_run_id: source_run 标识。
            new_run_id: new_run 标识。
            project_id: project 标识。
            note: note 参数。
        """
        folded = self.replay_run_events(source_run_id)
        if folded is None:
            return None
        import json as _json
        import time as _time_fork
        # 新 run 记录：继承源 run 的进度/通过率，phase 归位 executing（从分叉点继续）
        now = str(_time_fork.time())
        self._execute(
            """INSERT OR REPLACE INTO pipeline_runs
               (run_id, project_id, phase, current_stage_idx, total_stages,
                tokens_used, tokens_budget, pass_rate, error_message,
                started_at, finished_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                new_run_id, project_id or "", "executing",
                int(folded.get("current_stage_idx") or 0),
                int(folded.get("stages_visited") and len(folded["stages_visited"]) or 0),
                int(folded.get("tokens_used") or 0),
                int(folded.get("tokens_budget") or 0),
                float(folded.get("pass_rate") or 0.0),
                "", now, "", now,
            ),
        )
        # 事件溯源：fork 血缘写入新 run 的事件日志（append-only，不污染源）。
        # pipeline_forked 携带继承的分叉点状态（current_stage_idx / pass_rate），
        # 使新 run 的状态可纯从自身事件日志重建（replay_run_events 会折叠该事件）。
        # B5：进度写入经 Session 门面（禁止旁路 self.append_run_event）。
        from core.harness.execution.session_events import emit_session_event

        emit_session_event(
            session_id=project_id or "",
            run_id=new_run_id,
            event_type="pipeline_forked",
            payload={
                "parent_run_id": source_run_id,
                "note": note or "forked from event replay",
                "source_event_count": int(folded.get("event_count") or 0),
                "current_stage_idx": int(folded.get("current_stage_idx") or 0),
                "pass_rate": float(folded.get("pass_rate") or 0.0),
            },
        )
        return folded

    def list_forked_runs(self, parent_run_id: str, limit: int = 50) -> List[str]:
        """List run_ids forked from a given parent (fork lineage query).

        Args:
            parent_run_id: parent_run 标识。
            limit: 返回条数上限。
        """
        rows = self._get_conn().execute(
            """SELECT run_id FROM pipeline_run_events
               WHERE event_type = 'pipeline_forked'
                 AND json_extract(payload, '$.parent_run_id') = ?
               ORDER BY seq DESC LIMIT ?""",
            (parent_run_id, limit),
        ).fetchall()
        return [r[0] for r in rows]

    def update_run_progress(
        self,
        run_id: str,
        current_stage_idx: int,
        tokens_used: int = 0,
        pass_rate: float = 0.0,
    ) -> None:
        """更新 run_progress。

        Args:
            run_id: 运行 ID。
            current_stage_idx: current_stage_idx 参数。
            tokens_used: tokens_used 参数。
            pass_rate: pass_rate 参数。
        """
        now = _time.strftime("%Y-%m-%dT%H:%M:%S")
        self._execute(
            """UPDATE pipeline_runs
               SET current_stage_idx = ?, tokens_used = tokens_used + ?,
                   pass_rate = ?, updated_at = ?
               WHERE run_id = ?""",
            (current_stage_idx, tokens_used, pass_rate, now, run_id),
        )

    def update_tokens_budget(
        self,
        run_id: str,
        tokens_budget: int,
        *,
        tokens_used: int = -1,
    ) -> None:
        """续跑/提预算时写回 ``tokens_budget``（及可选的绝对 ``tokens_used``）。

        Args:
            run_id: 运行 ID。
            tokens_budget: 新上限。
            tokens_used: ``>=0`` 时覆盖累计用量；``<0`` 不改。
        """
        now = _time.strftime("%Y-%m-%dT%H:%M:%S")
        self._execute(
            """UPDATE pipeline_runs
               SET tokens_budget = ?,
                   tokens_used = CASE WHEN ? >= 0 THEN ? ELSE tokens_used END,
                   updated_at = ?
               WHERE run_id = ?""",
            (
                int(tokens_budget or 0),
                int(tokens_used),
                int(tokens_used),
                now,
                run_id,
            ),
        )

    # ── v3.2: Atomic phase + HITL update (single SQL transaction) ──────

    def atomic_update_phase_and_hitl(
        self,
        run_id: str,
        phase: str,
        current_stage_idx: int = 0,
        pass_rate: float = 0.0,
        hitl_stage_id: str = "",
        hitl_phase_name: str = "",
        hitl_output_artifact: str = "",
        error: str = "",
        _progress_json: str = "",
        output_dir: str = "",
        app_name: str = "",
        description: str = "",
        tokens_used: int = -1,
        tokens_json: str = "",
        cost_used_usd: float = -1.0,
        tokens_budget: int = -1,
    ) -> None:
        """Update phase + HITL fields + progress + pipeline run in a single atomic SQL statement.

        Args:
            run_id: 运行 ID。
            phase: phase 参数。
            current_stage_idx: current_stage_idx 参数。
            pass_rate: pass_rate 参数。
            hitl_stage_id: hitl_stage 标识。
            hitl_phase_name: hitl_phase_name 参数。
            hitl_output_artifact: hitl_output_artifact 参数。
            error: error 参数。
            _progress_json: _progress_json 参数。
            output_dir: output_dir 参数。
            app_name: app_name 参数。
            description: description 参数。
            tokens_used: run 累计 tokens；``<0`` 表示不改原值。
            tokens_json: 分阶段 token 表 JSON；空串表示不改。
            cost_used_usd: 估算 USD；``<0`` 表示不改。
            tokens_budget: 预算上限；``<0`` 表示不改（续跑提预算须写回）。
        """
        now = _time.strftime("%Y-%m-%dT%H:%M:%S")
        # 为什么：陈旧 worker 的 done（更低 tokens、空 HITL）不得盖掉进行中的 HITL 暂停
        if str(phase or "") == "done" and not str(hitl_stage_id or hitl_output_artifact or "").strip():
            row = None
            try:
                conn = sqlite3.connect(self._db_path, timeout=10)
                try:
                    conn.execute(f"PRAGMA busy_timeout={_BUSY_TIMEOUT_MS}")
                    row = conn.execute(
                        """SELECT phase, tokens_used, _hitl_stage_id, _hitl_output_artifact
                           FROM pipeline_runs WHERE run_id = ?""",
                        (run_id,),
                    ).fetchone()
                finally:
                    conn.close()
            except Exception:
                _log.debug("stale-done guard read failed", exc_info=True)
                row = None
            if row:
                cur_phase = str(row[0] or "")
                cur_tok = int(row[1] or 0)
                cur_hitl = str(row[2] or "").strip() or str(row[3] or "").strip()
                incoming_tok = int(tokens_used) if int(tokens_used) >= 0 else -1
                if (
                    cur_phase in ("paused", "awaiting_approval")
                    and cur_hitl
                    and (incoming_tok < 0 or incoming_tok < cur_tok)
                ):
                    _log.warning(
                        "refuse stale done overwrite of HITL pause run=%s cur_tok=%s in_tok=%s hitl=%s",
                        run_id,
                        cur_tok,
                        incoming_tok,
                        cur_hitl,
                    )
                    return
        finished = now if phase in ("done", "failed", "cancelled", "expired") else ""
        self._execute(
            """UPDATE pipeline_runs
               SET phase = ?, error_message = ?, finished_at = ?,
                   current_stage_idx = ?, pass_rate = ?,
                   _hitl_stage_id = ?, _hitl_phase_name = ?,
                   _hitl_output_artifact = ?, _progress_json = ?,
                   output_dir = CASE WHEN ? != '' THEN ? ELSE output_dir END,
                   app_name = CASE WHEN ? != '' THEN ? ELSE app_name END,
                   description = CASE WHEN ? != '' THEN ? ELSE description END,
                   tokens_used = CASE WHEN ? >= 0 THEN ? ELSE tokens_used END,
                   tokens_json = CASE WHEN ? != '' THEN ? ELSE tokens_json END,
                   cost_used_usd = CASE WHEN ? >= 0 THEN ? ELSE cost_used_usd END,
                   tokens_budget = CASE WHEN ? >= 0 THEN ? ELSE tokens_budget END,
                   updated_at = ?
               WHERE run_id = ?""",
            (phase, error, finished, current_stage_idx, pass_rate,
             hitl_stage_id, hitl_phase_name, hitl_output_artifact, _progress_json,
             output_dir, output_dir,
             app_name, app_name,
             description, description,
             int(tokens_used), int(tokens_used),
             tokens_json or "", tokens_json or "",
             float(cost_used_usd), float(cost_used_usd),
             int(tokens_budget), int(tokens_budget),
             now, run_id),
        )

    # ── v3.1: HITL field writers ───────────────────────────────────

    def update_hitl_fields(
        self,
        run_id: str,
        hitl_stage_id: str = "",
        hitl_phase_name: str = "",
        hitl_output_artifact: str = "",
    ) -> None:
        """Write precise HITL pause location for frontend visibility.

        Args:
            run_id: 运行 ID。
            hitl_stage_id: hitl_stage 标识。
            hitl_phase_name: hitl_phase_name 参数。
            hitl_output_artifact: hitl_output_artifact 参数。
        """
        now = _time.strftime("%Y-%m-%dT%H:%M:%S")
        self._execute(
            """UPDATE pipeline_runs
               SET _hitl_stage_id = ?, _hitl_phase_name = ?,
                   _hitl_output_artifact = ?, updated_at = ?
               WHERE run_id = ?""",
            (hitl_stage_id, hitl_phase_name, hitl_output_artifact, now, run_id),
        )

    def clear_hitl_fields(self, run_id: str) -> None:
        """Clear HITL fields when pipeline resumes.

        Args:
            run_id: 运行 ID。
        """
        now = _time.strftime("%Y-%m-%dT%H:%M:%S")
        self._execute(
            """UPDATE pipeline_runs
               SET _hitl_stage_id = '', _hitl_phase_name = '',
                   _hitl_output_artifact = '', _hitl_action = '',
                   updated_at = ?
               WHERE run_id = ?""",
            (now, run_id),
        )

    # ── v3.3: Cross-worker HITL (DB-signalled approve/reject) ──

    def write_hitl_action(
        self, project_id: str, action: str, feedback: str = ""
    ) -> bool:
        """Write a HITL action to the latest paused pipeline for a project.

        Args:
            project_id: project 标识。
            action: ``approve`` / ``reject``。
            feedback: 驳回意见；跨 worker 时编码进 ``_hitl_action``，避免丢反馈。
        """
        now = _time.strftime("%Y-%m-%dT%H:%M:%S")
        payload = str(action or "").strip().lower()
        fb = str(feedback or "").strip()
        # 编码：reject\\x1f{feedback}；approve 不带正文
        if payload == "reject" and fb:
            payload = f"reject\x1f{fb[:8000]}"
        conn = self._get_conn()
        try:
            conn.execute(
                """UPDATE pipeline_runs
                   SET _hitl_action = ?, updated_at = ?
                   WHERE run_id = (
                       SELECT run_id FROM pipeline_runs
                       WHERE project_id = ? AND phase = 'paused'
                       ORDER BY updated_at DESC LIMIT 1
                   )""",
                (payload, now, project_id),
            )
            conn.commit()
            return conn.total_changes > 0
        finally:
            conn.close()

    def poll_hitl_action(self, run_id: str) -> str:
        """Check for a pending HITL action on a specific run.

        Args:
            run_id: 运行 ID。

        Returns:
            原始 ``_hitl_action`` 字符串（可能含 ``reject\\x1f…`` 反馈编码）。
        """
        conn = self._get_conn()
        try:
            row = conn.execute(
                "SELECT _hitl_action FROM pipeline_runs WHERE run_id = ?",
                (run_id,),
            ).fetchone()
            return (row["_hitl_action"] or "") if row else ""
        finally:
            conn.close()

    @staticmethod
    def parse_hitl_action(raw: str) -> Tuple[str, str]:
        """解析 ``poll_hitl_action`` 原始值。

        Args:
            raw: DB 中的 ``_hitl_action``。

        Returns:
            ``(action, feedback)``；action 为 ``approve``/``reject``/``""``。
        """
        s = str(raw or "")
        if not s:
            return "", ""
        if s.startswith("reject\x1f"):
            return "reject", s.split("\x1f", 1)[1]
        if s == "reject" or s.startswith("reject"):
            # 兼容旧值或误拼
            if "\x1f" in s:
                return "reject", s.split("\x1f", 1)[1]
            return "reject", ""
        if s == "approve" or s.startswith("approve"):
            return "approve", ""
        return s, ""

    def clear_hitl_action(self, run_id: str) -> None:
        """Clear the HITL action flag after processing.

        Args:
            run_id: 运行 ID。
        """
        self._execute(
            "UPDATE pipeline_runs SET _hitl_action = '' WHERE run_id = ?",
            (run_id,),
        )

    # ── Stage-level operations ───────────────────────────────────

    def upsert_stage(
        self,
        run_id: str,
        stage_id: str,
        *,
        stage_idx: int = 0,
        agent_id: str = "",
        skill_name: str = "",
        status: str = "pending",
        progress: Optional[Dict[str, Any]] = None,
        artifact_key: str = "",
        artifact_output: str = "",
        elapsed_sec: float = 0.0,
        error_message: str = "",
        output_artifact: str = "",
        hitl: bool = False,
        hitl_phase: str = "",
        agent_name: str = "",
        input_artifacts: str = "",
        config: Optional[Dict[str, Any]] = None,
    ) -> None:
        """upsert_stage。

        Args:
            run_id: 运行 ID。
            stage_id: stage 标识。
            stage_idx: stage_idx 参数。
            agent_id: Agent ID。
            skill_name: skill_name 参数。
            status: status 参数。
            progress: progress 参数。
            artifact_key: artifact_key 参数。
            artifact_output: artifact_output 参数。
            elapsed_sec: elapsed_sec 参数。
            error_message: error_message 参数。
            output_artifact: output_artifact 参数。
            hitl: hitl 参数。
            hitl_phase: hitl_phase 参数。
            agent_name: agent_name 参数。
            input_artifacts: input_artifacts 参数。
            config: config 参数。
        """
        progress_str = json.dumps(progress) if progress else ""
        config_str = ""
        if isinstance(config, dict) and config:
            try:
                config_str = json.dumps(config, ensure_ascii=False)
            except Exception:
                config_str = ""
        now = _time.strftime("%Y-%m-%dT%H:%M:%S")
        started = now if status in ("running",) else ""
        finished = now if status in ("completed", "failed", "skipped") else ""

        self._execute(
            """INSERT INTO pipeline_stages
               (run_id, stage_id, stage_idx, agent_id, skill_name,
                status, progress_json, artifact_key, artifact_output,
                elapsed_sec, error_message, started_at, finished_at,
                output_artifact, hitl, hitl_phase, agent_name, input_artifacts,
                config_json)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                       ?, ?, ?, ?, ?, ?)
               ON CONFLICT(run_id, stage_id) DO UPDATE SET
                stage_idx = excluded.stage_idx,
                agent_id = CASE
                    WHEN excluded.agent_id <> '' THEN excluded.agent_id
                    ELSE pipeline_stages.agent_id
                END,
                skill_name = CASE
                    WHEN excluded.skill_name != '' THEN excluded.skill_name
                    ELSE pipeline_stages.skill_name
                END,
                status = excluded.status,
                progress_json = CASE
                    WHEN excluded.progress_json != '' THEN excluded.progress_json
                    ELSE pipeline_stages.progress_json
                END,
                -- Why: progress-only upsert defaults artifact_*='' and would wipe
                -- persisted agent_app/frontend_pages (HITL preview shows unloaded).
                artifact_key = CASE
                    WHEN excluded.artifact_key != '' THEN excluded.artifact_key
                    ELSE pipeline_stages.artifact_key
                END,
                artifact_output = CASE
                    WHEN excluded.artifact_output != '' THEN excluded.artifact_output
                    ELSE pipeline_stages.artifact_output
                END,
                elapsed_sec = excluded.elapsed_sec,
                error_message = excluded.error_message,
                started_at = CASE
                    WHEN excluded.started_at != '' THEN excluded.started_at
                    ELSE pipeline_stages.started_at
                END,
                finished_at = CASE
                    WHEN excluded.finished_at != '' THEN excluded.finished_at
                    ELSE pipeline_stages.finished_at
                END,
                output_artifact = CASE
                    WHEN excluded.output_artifact != '' THEN excluded.output_artifact
                    ELSE pipeline_stages.output_artifact
                END,
                hitl = excluded.hitl,
                hitl_phase = CASE
                    WHEN excluded.hitl_phase != '' THEN excluded.hitl_phase
                    ELSE pipeline_stages.hitl_phase
                END,
                agent_name = CASE
                    WHEN excluded.agent_name != '' THEN excluded.agent_name
                    ELSE pipeline_stages.agent_name
                END,
                input_artifacts = CASE
                    WHEN excluded.input_artifacts != '' THEN excluded.input_artifacts
                    ELSE pipeline_stages.input_artifacts
                END,
                config_json = CASE
                    WHEN excluded.config_json != '' THEN excluded.config_json
                    ELSE pipeline_stages.config_json
                END""",
            (
                run_id, stage_id, stage_idx, agent_id, skill_name,
                status, progress_str, artifact_key, artifact_output,
                elapsed_sec, error_message, started, finished,
                output_artifact, 1 if hitl else 0, hitl_phase, agent_name, input_artifacts,
                config_str,
            ),
        )

    # ── Query operations ─────────────────────────────────────────

    def get_run(self, run_id: str) -> Optional[Dict[str, Any]]:
        """获取 run。

        Args:
            run_id: 运行 ID。
        """
        conn = self._get_conn()
        try:
            row = conn.execute(
                "SELECT * FROM pipeline_runs WHERE run_id = ?", (run_id,)
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    def get_run_by_project(self, project_id: str) -> Optional[Dict[str, Any]]:
        """获取该项目「当前」run：优先非终态，避免 cancel→新 run 空窗读到旧 cancelled。

        Args:
            project_id: project 标识。
        """
        conn = self._get_conn()
        try:
            # 为什么：ORDER BY updated_at  alone 会在强制重建空窗把刚 cancel 的旧 run
            # 排在新 run 前面 → Factory 第一次点重建显示「已取消」。
            row = conn.execute(
                """SELECT * FROM pipeline_runs
                   WHERE project_id = ?
                   ORDER BY
                     CASE
                       WHEN phase IN ('done', 'failed', 'cancelled', 'expired') THEN 1
                       ELSE 0
                     END ASC,
                     updated_at DESC
                   LIMIT 1""",
                (project_id,),
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    def get_run_by_id(self, run_id: str) -> Optional[Dict[str, Any]]:
        """获取 run_by_id。

        Args:
            run_id: 运行 ID。
        """
        conn = self._get_conn()
        try:
            row = conn.execute(
                "SELECT * FROM pipeline_runs WHERE run_id = ?",
                (run_id,),
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    def get_stages(self, run_id: str) -> List[Dict[str, Any]]:
        """获取 stages。

        Args:
            run_id: 运行 ID。
        """
        conn = self._get_conn()
        try:
            rows = conn.execute(
                """SELECT * FROM pipeline_stages
                   WHERE run_id = ? ORDER BY stage_idx""",
                (run_id,),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def get_full_state(self, project_id: str) -> Dict[str, Any]:
        """Return aggregated state for frontend polling.

        Args:
            project_id: project 标识。
        """
        run = self.get_run_by_project(project_id)
        if not run:
            return {"phase": "idle"}

        stages = self.get_stages(run["run_id"])

        # Build state: run-level fields + per-stage artifacts
        state: Dict[str, Any] = {
            "phase": run["phase"],
            "_current_stage_idx": run["current_stage_idx"],
            **_token_fields_from_run(run),
            "pass_rate": run["pass_rate"],
            "error": run["error_message"],
            "session_id": run["run_id"],
            # ── v3.6: output_dir (persisted so artifact file paths survive restart) ──
            "output_dir": run.get("output_dir", "") or "",
            # ── v3.7: project label fields for test reports ──
            "app_name": run.get("app_name", "") or "",
            "description": run.get("description", "") or "",
            # ── v3.1: HITL precise pause location ──
            "_hitl_stage_id": run.get("_hitl_stage_id", "") or "",
            "_hitl_phase_name": run.get("_hitl_phase_name", "") or "",
            "_hitl_output_artifact": run.get("_hitl_output_artifact", "") or "",
        }
        # 为什么：tokens_used 列可能滞后于 tokens_json；精确键未命中时再模糊匹配 skill 名
        # （如 app_page_generation 仅入账 skill 键，阶段 id=canvas_node_4）。
        # 同阶段多别名取 max，禁止先命中镜像键就 break（否则 15.7k skill 被 8.4k id 盖掉）。
        try:
            _cfg = self.load_stages_config(run["run_id"]) or []
            _bucket = state.get("stage_tokens")
            if _cfg and isinstance(_bucket, dict) and _bucket:
                _sum = 0
                for _stg in _cfg:
                    _hit = 0
                    _hints = []
                    for _alias in (
                        _stg.get("stage_id") or _stg.get("id"),
                        _stg.get("output_artifact") or _stg.get("artifact_key"),
                        _stg.get("skill_name"),
                        _stg.get("agent_id"),
                    ):
                        _ak = str(_alias or "").strip()
                        if not _ak:
                            continue
                        _hints.append(_ak.lower())
                        _ent = _bucket.get(_ak)
                        if isinstance(_ent, dict):
                            _hit = max(_hit, int(_ent.get("tokens") or 0))
                        elif isinstance(_ent, (int, float)):
                            _hit = max(_hit, int(_ent))
                    if _hints:
                        for _bk, _bv in _bucket.items():
                            _low = str(_bk or "").lower()
                            if not _low:
                                continue
                            if not any(h == _low or h in _low or _low in h for h in _hints):
                                continue
                            if isinstance(_bv, dict):
                                _hit = max(_hit, int(_bv.get("tokens") or 0))
                            elif isinstance(_bv, (int, float)):
                                _hit = max(_hit, int(_bv))
                    if _hit > 0:
                        _sum += _hit
                # 有阶段配置时始终用去重合计覆盖——纠正别名键全加虚高的 tokens_used 列
                if _sum > 0:
                    state["tokens_used"] = _sum
        except Exception:
            pass  # noqa: schema-idempotent

        # Merge stage artifacts + progress into state
        import os as _os_fs
        _progress = None
        _out_dir = run.get("output_dir", "") or ""
        for s in stages:
            if s["artifact_key"]:
                # Read from filesystem if artifact_output is a file path
                _content = s["artifact_output"]
                if _content and _os_fs.path.isfile(_content):
                    try:
                        with open(_content, "r", encoding="utf-8") as _f:
                            _content = _f.read()
                    except Exception:
                        logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)  # fallback: use raw path string
                elif _content and _looks_like_artifact_path(_content):
                    # 路径失效时先试 output_dir/<artifact_key>.json，仍无才清空
                    # （HITL 待审若直接清空 → 工厂「阶段产出」看不到测试经理）
                    _recovered = ""
                    if _out_dir and s.get("artifact_key"):
                        _fb = _os_fs.path.join(_out_dir, f"{s['artifact_key']}.json")
                        if _os_fs.path.isfile(_fb):
                            try:
                                with open(_fb, "r", encoding="utf-8") as _f:
                                    _recovered = _f.read()
                            except Exception:
                                logging.getLogger(__name__).debug(
                                    "artifact fallback read failed", exc_info=True
                                )
                    _content = _recovered
                if not _content and _out_dir:
                    # Fallback: artifact_output lost (e.g. broken recovery) — read from output dir file
                    _fallback = _os_fs.path.join(_out_dir, f"{s['artifact_key']}.json")
                    if _os_fs.path.isfile(_fallback):
                        try:
                            with open(_fallback, "r", encoding="utf-8") as _f:
                                _content = _f.read()
                        except Exception:
                            logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)
                if _content:
                    state[s["artifact_key"]] = {
                        "raw_output": _content,
                        "elapsed_sec": s["elapsed_sec"],
                    }
                elif s.get("artifact_key") and (
                    s.get("status") == "completed"
                    or (run.get("_hitl_output_artifact") or "") == s.get("artifact_key")
                ):
                    # 路径失效且无正文：占位，避免 HITL「待审」在阶段产出整行消失
                    _miss = str(s.get("artifact_output") or "").strip()
                    state[s["artifact_key"]] = {
                        "raw_output": (
                            f"[missing artifact file: {_miss or s['artifact_key']}]"
                        ),
                        "elapsed_sec": s.get("elapsed_sec") or 0,
                        "status": "missing_file",
                    }
            # Restore health reports from progress_json
            if s["artifact_key"] and s["artifact_key"].startswith("_health_report_"):
                if s["progress_json"]:
                    try:
                        state[s["artifact_key"]] = json.loads(s["progress_json"])
                    except json.JSONDecodeError:  # noqa: best-effort-parse
                        pass
            if s["progress_json"]:
                try:
                    p = json.loads(s["progress_json"])
                    if p and p.get("status") in ("running",):
                        _progress = p  # running stage wins
                    elif p and _progress is None:
                        _progress = p  # first non-running as fallback
                except json.JSONDecodeError:  # noqa: best-effort-parse
                    pass

        # Restore _progress from runs table (v3.5 — persisted per stage start)
        _run_progress = run.get("_progress_json", "")
        if _run_progress and not _progress:
            try:
                _progress = json.loads(_run_progress)
            except json.JSONDecodeError:  # noqa: best-effort-parse
                pass

        if _progress:
            state["_progress"] = _progress

        # 为什么：SQLite 重建只有 raw_output，预审在内存/sidecar；读时补齐给工厂卡
        # 确认基线 prd_data 不在 runs 表：先从 output_dir/prd_data.json 回填再 hydrate
        try:
            from core.harness.execution.prd_quality_gate import restore_prd_data_baseline

            restore_prd_data_baseline(state)
        except Exception:
            logging.getLogger(__name__).debug(
                "restore_prd_data_baseline skipped", exc_info=True
            )
        try:
            from core.harness.execution.factory_hitl_prereview import (
                hydrate_artifact_prereviews,
            )

            # 缺 Ollaya 时补跑并写 sidecar；已有 L1 只读盘，不反复打网
            # 传 stages：空 input_artifacts 可回退 Agent 契约（如 prd_data）
            hydrate_artifact_prereviews(
                state,
                skip_l1=False,
                fill_missing_l1=True,
                stages=self.load_stages_config(run["run_id"]) or [],
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "hydrate_artifact_prereviews skipped", exc_info=True
            )

        return state

    def get_full_state_from_run_id(self, run_id: str) -> Dict[str, Any]:
        """Return aggregated state for a specific run_id (not project_id).

        Args:
            run_id: 运行 ID。
        """
        run = self._get_conn().execute(
            "SELECT * FROM pipeline_runs WHERE run_id = ?", (run_id,)
        ).fetchone()
        if not run:
            return {"phase": "idle"}
        run = dict(run)  # sqlite3.Row → dict so .get() works below

        stages = self.get_stages(run_id)
        import os as _os_fs2
        _output_dir = run.get("output_dir", "") or ""
        state: Dict[str, Any] = {
            "phase": run["phase"],
            "_current_stage_idx": run["current_stage_idx"],
            **_token_fields_from_run(run),
            "pass_rate": run["pass_rate"],
            "error": run["error_message"],
            "session_id": run["run_id"],
            # ── v3.6: output_dir persisted to run record (engine._output_root wrote it) ──
            "output_dir": _output_dir,
            # ── v3.7: project label fields ──
            "app_name": run.get("app_name", "") or "",
            "description": run.get("description", "") or "",
            # ── v3.1: HITL precise pause location (must survive restart) ──
            "_hitl_stage_id": run.get("_hitl_stage_id", "") or "",
            "_hitl_phase_name": run.get("_hitl_phase_name", "") or "",
            "_hitl_output_artifact": run.get("_hitl_output_artifact", "") or "",
        }
        _progress = None
        for s in stages:
            if s["artifact_key"]:
                _content = s["artifact_output"]
                if _content and _os_fs2.path.isfile(_content):
                    try:
                        with open(_content, "r", encoding="utf-8") as _f:
                            _content = _f.read()
                    except Exception:
                        logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)
                elif _content and _looks_like_artifact_path(_content):
                    # 路径失效时先试 output_dir/<artifact_key>.json，仍无才清空
                    _recovered = ""
                    if _output_dir and s.get("artifact_key"):
                        _fb = _os_fs2.path.join(_output_dir, f"{s['artifact_key']}.json")
                        if _os_fs2.path.isfile(_fb):
                            try:
                                with open(_fb, "r", encoding="utf-8") as _f:
                                    _recovered = _f.read()
                            except Exception:
                                logging.getLogger(__name__).debug(
                                    "artifact fallback read failed", exc_info=True
                                )
                    _content = _recovered
                if not _content and _output_dir:
                    # Fallback: artifact_output lost — read from output dir file
                    _fallback = _os_fs2.path.join(_output_dir, f"{s['artifact_key']}.json")
                    if _os_fs2.path.isfile(_fallback):
                        try:
                            with open(_fallback, "r", encoding="utf-8") as _f:
                                _content = _f.read()
                        except Exception:
                            logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)
                if _content:
                    state[s["artifact_key"]] = {
                        "raw_output": _content,
                        "elapsed_sec": s["elapsed_sec"],
                    }
            if s["progress_json"]:
                try:
                    p = json.loads(s["progress_json"])
                    if p and p.get("status") in ("running",):
                        _progress = p
                    elif p and _progress is None:
                        _progress = p
                except json.JSONDecodeError:  # noqa: best-effort-parse
                    pass

        _run_progress = run.get("_progress_json", "")
        if _run_progress and not _progress:
            try:
                _progress = json.loads(_run_progress)
            except json.JSONDecodeError:  # noqa: best-effort-parse
                pass

        if _progress:
            state["_progress"] = _progress
        # ── P2-A1 phase 3: event-sourced cross-check (state ↔ event consistency) ──
        try:
            derived = self.replay_run_events(run_id)
            if derived:
                state["event_derived"] = derived
                # Consistency: snapshot phase should match folded event phase
                _consistent = (state.get("phase") == derived.get("phase"))
                state["state_event_consistent"] = _consistent
                if not _consistent:
                    # P3-1: dual-track drift must be visible (upgraded from debug-only).
                    # Read path stays side-effect free (no event-table write here);
                    # a transient write-order window can produce this, so it is a
                    # WARNING (not an error) — visible to diagnostics, never blocks.
                    logging.getLogger(__name__).warning(
                        "run state/event drift: run_id=%s snapshot_phase=%r event_phase=%r",
                        run_id, state.get("phase"), derived.get("phase"),
                    )
        except Exception as _e:  # noqa: BLE001
            logging.getLogger(__name__).debug("replay cross-check failed: %s", _e)
        try:
            from core.harness.execution.prd_quality_gate import restore_prd_data_baseline

            restore_prd_data_baseline(state)
        except Exception:
            logging.getLogger(__name__).debug(
                "restore_prd_data_baseline skipped", exc_info=True
            )
        try:
            from core.harness.execution.factory_hitl_prereview import (
                hydrate_artifact_prereviews,
            )

            hydrate_artifact_prereviews(
                state,
                skip_l1=False,
                fill_missing_l1=True,
                stages=self.load_stages_config(run_id) or [],
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "hydrate_artifact_prereviews skipped", exc_info=True
            )
        return state

    # ── Recovery ─────────────────────────────────────────────────

    def list_paused_runs(self) -> List[Dict[str, Any]]:
        """Return runs stuck in paused/HITL state (for restart recovery)."""
        conn = self._get_conn()
        try:
            rows = conn.execute(
                """SELECT * FROM pipeline_runs
                   WHERE phase = 'paused'"""
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def list_recent_runs(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Recent pipeline runs (org-harness / ops dashboards).

        Args:
            limit: 返回条数上限。
        """
        conn = self._get_conn()
        try:
            rows = conn.execute(
                """SELECT * FROM pipeline_runs
                   ORDER BY updated_at DESC
                   LIMIT ?""",
                (max(1, int(limit or 10)),),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def load_stages_config(self, run_id: str) -> List[Dict[str, Any]]:
        """Load team stage config rows for engine reconstruction / token 去重。

        ``pipeline_stages`` 混有配置行与进度行（如 ``prd`` / ``requirement_analysis``
        无 ``skill_name``）。进度行若参与 ``_sum_tokens_from_stage_map``，会把
        别名键再加一遍（本 run 曾把 ~29k 虚报成 95k+）。

        Args:
            run_id: 运行 ID。
        """
        rows = self.get_stages(run_id)
        cfg = [r for r in rows if str(r.get("skill_name") or "").strip()]
        if not cfg:
            return rows
        # 按 stage_idx 去重，保留带 skill 的配置行
        by_idx: Dict[Any, Dict[str, Any]] = {}
        for r in cfg:
            idx = r.get("stage_idx")
            key = idx if idx is not None else r.get("stage_id")
            by_idx[key] = r
        return [by_idx[k] for k in sorted(by_idx.keys(), key=lambda x: (x is None, x))]

    def list_orphan_runs(self) -> List[str]:
        """Return run_ids stuck in non-terminal phases (for crash recovery)."""
        conn = self._get_conn()
        try:
            rows = conn.execute(
                """SELECT run_id FROM pipeline_runs
                   WHERE phase IN ('executing', 'pending')"""
            ).fetchall()
            return [r["run_id"] for r in rows]
        finally:
            conn.close()

    def mark_orphan_for_retry(self, run_id: str) -> None:
        """Reset run phase from 'executing' to allow retry after crash.

        Args:
            run_id: 运行 ID。
        """
        now = _time.strftime("%Y-%m-%dT%H:%M:%S")
        self._execute(
            """UPDATE pipeline_runs
               SET phase = 'pending', updated_at = ?
               WHERE run_id = ? AND phase = 'executing'""",
            (now, run_id),
        )

    # ── Cleanup ──────────────────────────────────────────────────

    def delete_run(self, run_id: str) -> None:
        """删除 run。

        Args:
            run_id: 运行 ID。
        """
        self._execute("DELETE FROM pipeline_stages WHERE run_id = ?", (run_id,))
        self._execute("DELETE FROM pipeline_runs WHERE run_id = ?", (run_id,))


# ── Module-level singleton ───────────────────────────────────────

_store: Optional[PipelineRunStore] = None


def get_pipeline_run_store() -> PipelineRunStore:
    """获取 pipeline_run_store。
    """
    global _store
    if _store is None:
        _store = PipelineRunStore()
    return _store
