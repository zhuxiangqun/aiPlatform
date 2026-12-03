"""Exec Adapter — Harness 侧调用 infra Exec 面（Phase C；内部符号）。

非目标：不替代现有 StageSandbox 全量；先提供同构 API + lazy provision。
读序：ensure_exec_handle → infra.create_exec_manager().ensure_handle；
execute_via_handle → manager.execute；sandbox_dead 映射 FailoverReason。
"""

from __future__ import annotations

import asyncio
import logging
import os
import time
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

_log = logging.getLogger("aiplat.exec_adapter")

# session_id → first-token / first-provision markers（Q6 TTFT 夹具）
_session_markers: Dict[str, Dict[str, Any]] = {}


def _manager():
    from infra.exec import create_exec_manager

    return create_exec_manager()


def _ttft_receipt_dir():
    """``$AIPLAT_HOME/session_ttft`` 目录。"""
    from pathlib import Path

    home = (os.getenv("AIPLAT_HOME") or "").strip() or str(Path.home() / ".aiplat")
    d = Path(home) / "session_ttft"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _ttft_host_id() -> str:
    """当前进程 brain ``AIPLAT_HOST_ID``（空则 ``local``）。"""
    return (os.getenv("AIPLAT_HOST_ID") or "").strip() or "local"


def _ttft_apm_dir(host_id: str = ""):
    """``$AIPLAT_HOME/apm/ttft[/{host_id}]`` 目录（APM 级 JSONL）。

    Args:
        host_id: 可选 host 子目录；空则根目录（兼容旧路径）。
    """
    from pathlib import Path

    home = (os.getenv("AIPLAT_HOME") or "").strip() or str(Path.home() / ".aiplat")
    d = Path(home) / "apm" / "ttft"
    hid = (host_id or "").strip()
    if hid:
        d = d / hid
    d.mkdir(parents=True, exist_ok=True)
    return d


def _emit_ttft_apm(session_id: str, payload: Dict[str, Any]) -> None:
    """把 TTFT 标记写入 APM JSONL，并 best-effort 投递 EventBus。

    Args:
        session_id: session id。
        payload: 已序列化友好的 TTFT 快照。
    """
    sid = (session_id or "").strip()
    if not sid:
        return
    try:
        import json
        import time as _time
        from pathlib import Path

        row = dict(payload)
        row["kind"] = "session_ttft"
        row["emitted_at"] = _time.time()
        hid = str(row.get("host_id") or _ttft_host_id())
        row["host_id"] = hid
        path = Path(_ttft_apm_dir(hid)) / f"{sid}.jsonl"
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception:
        _log.debug("ttft apm jsonl failed session=%s", sid, exc_info=True)
    try:
        from core.harness.observation.event_bus import EventBus

        EventBus.publish(sid, {"type": "session_ttft", **dict(payload or {})})
    except Exception:
        _log.debug("ttft EventBus publish failed session=%s", sid, exc_info=True)


def _persist_ttft_receipt(session_id: str) -> None:
    """把当前进程内 TTFT 标记落到文件回执，并发射 APM 级事件。

    Args:
        session_id: session id。
    """
    sid = (session_id or "").strip()
    if not sid:
        return
    try:
        import json
        from pathlib import Path

        raw = dict(_session_markers.get(sid) or {})
        ft = raw.get("first_token_at")
        fp = raw.get("first_provision_at")
        hid = str(raw.get("host_id") or _ttft_host_id())
        payload: Dict[str, Any] = {
            "session_id": sid,
            "host_id": hid,
            "backend": raw.get("backend"),
            "is_remote": raw.get("is_remote"),
            "requested_backend": raw.get("requested_backend"),
            "remapped_from_local": raw.get("remapped_from_local"),
            "first_token_at": ft,
            "first_provision_at": fp,
        }
        if isinstance(ft, (int, float)) and isinstance(fp, (int, float)):
            payload["provision_minus_first_token_s"] = float(fp) - float(ft)
        path = Path(_ttft_receipt_dir()) / f"{sid}.json"
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        _emit_ttft_apm(sid, payload)
    except Exception:
        _log.debug("persist ttft receipt failed session=%s", sid, exc_info=True)

def default_exec_backend() -> str:
    """Resolve default backend for this process.

    Returns:
        Backend id string。生产 / FORBID 默认远程 hand（ssh 或 remote_stub），
        不得静默 ``embedded``/``local``（除非 ``AIPLAT_ALLOW_EMBEDDED_EXEC``）。
    """
    profile = (os.getenv("AIPLAT_PROFILE") or "").strip().lower()
    forbid = (os.getenv("AIPLAT_FORBID_LEGACY_EXEC") or "").strip().lower() in {
        "1",
        "true",
        "yes",
        "y",
    }
    allow_embedded = (os.getenv("AIPLAT_ALLOW_EMBEDDED_EXEC") or "").strip().lower() in {
        "1",
        "true",
        "yes",
        "y",
    }
    env = (os.getenv("AIPLAT_EXEC_BACKEND") or "").strip()
    # 为什么：生产/FORBID 下 EXEC_BACKEND=embedded|local 仍算静默本地 hand，须改远程
    if env and not (
        (profile == "production" or forbid)
        and not allow_embedded
        and env.lower() in {"embedded", "local"}
    ):
        return env
    fixture = (os.getenv("AIPLAT_EXEC_FIXTURE") or "").strip().lower()
    if fixture in {"remote_stub", "1", "true", "yes"}:
        return "remote_stub"
    # 为什么：Q6 生产远程 hand — 本地 embedded 不算远程；SSH 优先否则 stub 夹具
    if profile == "production" or forbid:
        if (os.getenv("AIPLAT_SSH_HOST") or "").strip():
            return "ssh"
        return "remote_stub"
    return env or "embedded"


def mark_session_first_token(session_id: str) -> None:
    """Record first-token wall time for TTFT fixtures (optional call site).

    Args:
        session_id: session id.
    """
    sid = (session_id or "").strip()
    if not sid:
        return
    bucket = _session_markers.setdefault(sid, {})
    bucket.setdefault("first_token_at", time.perf_counter())
    bucket["host_id"] = _ttft_host_id()
    _persist_ttft_receipt(sid)


def _block_local_hand_under_production(backend: str) -> bool:
    """生产 / FORBID 下是否应拒绝 ``embedded``/``local`` hand。

    Args:
        backend: 候选 backend id。

    Returns:
        True 表示须改远程 hand（除非 ``AIPLAT_ALLOW_EMBEDDED_EXEC``）。
    """
    be = (backend or "").strip().lower()
    if be not in {"embedded", "local"}:
        return False
    allow = (os.getenv("AIPLAT_ALLOW_EMBEDDED_EXEC") or "").strip().lower() in {
        "1",
        "true",
        "yes",
        "y",
    }
    if allow:
        return False
    profile = (os.getenv("AIPLAT_PROFILE") or "").strip().lower()
    forbid = (os.getenv("AIPLAT_FORBID_LEGACY_EXEC") or "").strip().lower() in {
        "1",
        "true",
        "yes",
        "y",
    }
    return profile == "production" or forbid


def ensure_exec_handle(
    session_id: str,
    *,
    backend: str = "",
    reason: str = "",
) -> Any:
    """Lazy provision: first need creates handle; conversational path must not call.

    Args:
        session_id: session / project id.
        backend: optional backend override。生产/FORBID 下显式
            ``embedded``/``local`` 仍改远程（除非 ALLOW_EMBEDDED）。
        reason: why provision was triggered (telemetry only).

    Returns:
        infra ExecHandle.
    """
    sid = (session_id or "").strip()
    requested = (backend or "").strip()
    be = (requested or default_exec_backend()).strip()
    remapped = False
    # 为什么：显式 backend=embedded 也不得绕过 production 远程 hand
    if _block_local_hand_under_production(be):
        remapped = True
        be = default_exec_backend()
    mgr = _manager()
    first = not (sid and mgr.has_session_handle(sid))
    handle = mgr.ensure_handle(sid, backend=be, labels={"reason": reason or "ensure"})
    if sid and first:
        _session_markers.setdefault(sid, {})["first_provision_at"] = time.perf_counter()
        _session_markers[sid]["backend"] = handle.backend
        _session_markers[sid]["is_remote"] = bool(handle.is_remote)
        _session_markers[sid]["host_id"] = _ttft_host_id()
        # 为什么：诊断面需看见「请求本地 → 强制远程」的 remap，否则 FORBID 不可审计
        _session_markers[sid]["requested_backend"] = requested or be
        _session_markers[sid]["remapped_from_local"] = bool(remapped)
        _persist_ttft_receipt(sid)
        _log.debug(
            "exec lazy provision session=%s backend=%s remote=%s reason=%s",
            sid,
            handle.backend,
            handle.is_remote,
            reason,
        )
    return handle


def execute_via_handle(
    handle: Any,
    command: str,
    input_data: Optional[Dict[str, Any]] = None,
) -> Any:
    """Execute through infra manager; maps sandbox_dead for callers.

    Args:
        handle: ExecHandle.
        command: command name.
        input_data: payload.

    Returns:
        ExecCommandResult.
    """
    result = _manager().execute(handle, command, input_data)
    dead, reason = map_sandbox_dead(result)
    if dead:
        sid = str(getattr(handle, "session_id", "") or "").strip()
        if sid:
            try:
                from core.harness.observability.failure_attribution import (
                    record_session_failure_attribution,
                )

                record_session_failure_attribution(
                    sid,
                    error_message=str(getattr(result, "error", "") or reason),
                    failover_reason=reason or "sandbox_dead",
                    error_code=str(getattr(result, "error_code", "") or "EXEC002"),
                )
            except Exception:
                _log.debug("record sandbox_dead attribution failed", exc_info=True)
    return result


def teardown_handle(handle: Any) -> None:
    """Teardown handle via infra manager.

    Args:
        handle: ExecHandle or id.
    """
    try:
        _manager().teardown(handle)
    except Exception:
        _log.debug("teardown failed", exc_info=True)


def kill_exec_hand(handle: Any) -> Dict[str, Any]:
    """Q2: force-kill hand for handle; attribute sandbox_dead; brain process stays.

    Args:
        handle: ExecHandle or id.

    Returns:
        Diagnostics from infra ``kill_hand`` (killed_pid / brain_pid / …).
    """
    info: Dict[str, Any] = {}
    try:
        info = dict(_manager().kill_hand(handle) or {})
    except Exception as e:
        _log.debug("kill_exec_hand failed", exc_info=True)
        return {"ok": False, "error": str(e)[:200]}
    try:
        from core.harness.observability.failure_attribution import (
            attribute_failure,
            record_session_failure_attribution,
        )

        attr = attribute_failure(
            "sandbox_dead",
            failover_reason="sandbox_dead",
            error_code="EXEC002",
        )
        info["layer"] = attr.get("layer")
        sid = str(getattr(handle, "session_id", "") or "").strip()
        if sid:
            record_session_failure_attribution(
                sid,
                error_message="sandbox_dead",
                failover_reason="sandbox_dead",
                error_code="EXEC002",
            )
    except Exception:
        _log.debug("kill_exec_hand attribution skipped", exc_info=True)
    return info


def session_ttft_markers(session_id: str) -> Dict[str, Any]:
    """Return TTFT-related markers for a session (Q6 fixture).

    Args:
        session_id: session id.

    Returns:
        Dict with first_token_at / first_provision_at / deltas when available。
        进程内无缓存时可读 ``$AIPLAT_HOME/session_ttft/{sid}.json`` 回执。
    """
    sid = (session_id or "").strip()
    raw = dict(_session_markers.get(sid) or {})
    if not raw and sid:
        try:
            import json
            from pathlib import Path

            path = Path(_ttft_receipt_dir()) / f"{sid}.json"
            if path.is_file():
                disk = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(disk, dict):
                    raw = {k: v for k, v in disk.items() if k != "session_id"}
        except Exception:
            _log.debug("read ttft receipt failed session=%s", sid, exc_info=True)
    ft = raw.get("first_token_at")
    fp = raw.get("first_provision_at")
    hid = str(raw.get("host_id") or _ttft_host_id())
    out: Dict[str, Any] = {
        "backend": raw.get("backend"),
        "is_remote": raw.get("is_remote"),
        "host_id": hid,
        "requested_backend": raw.get("requested_backend"),
        "remapped_from_local": raw.get("remapped_from_local"),
        "first_token_at": ft,
        "first_provision_at": fp,
    }
    if isinstance(ft, (int, float)) and isinstance(fp, (int, float)):
        # positive ⇒ provision after first token (desired lazy path)
        out["provision_minus_first_token_s"] = float(fp) - float(ft)
    receipt = ""
    apm = ""
    try:
        from pathlib import Path

        p = Path(_ttft_receipt_dir()) / f"{sid}.json"
        if sid and p.is_file():
            receipt = str(p)
        ap = Path(_ttft_apm_dir(hid)) / f"{sid}.jsonl"
        if sid and ap.is_file():
            apm = str(ap)
        elif sid:
            legacy = Path(_ttft_apm_dir()) / f"{sid}.jsonl"
            if legacy.is_file():
                apm = str(legacy)
    except Exception:
        receipt = receipt or ""
        apm = apm or ""
    if receipt:
        out["receipt_path"] = receipt
    if apm:
        out["apm_path"] = apm
        out["apm"] = True
    return out


def list_ttft_host_apm(session_id: str) -> List[Dict[str, Any]]:
    """按 host 汇总某 session 的 APM TTFT 行（多机对照）。

    Args:
        session_id: session id。

    Returns:
        每 host 一条摘要：``host_id`` / ``apm_path`` / ``last``（末行 payload）。
    """
    sid = (session_id or "").strip()
    if not sid:
        return []
    out: List[Dict[str, Any]] = []
    try:
        import json
        from pathlib import Path

        root = Path(_ttft_apm_dir())
        if not root.is_dir():
            return []
        # 兼容旧扁平 jsonl + 新 host 子目录
        candidates: List[tuple[str, Path]] = []
        flat = root / f"{sid}.jsonl"
        if flat.is_file():
            candidates.append(("local", flat))
        for child in sorted(root.iterdir()):
            if not child.is_dir():
                continue
            p = child / f"{sid}.jsonl"
            if p.is_file():
                candidates.append((child.name, p))
        for hid, path in candidates:
            lines = [
                json.loads(x)
                for x in path.read_text(encoding="utf-8").splitlines()
                if x.strip()
            ]
            last = lines[-1] if lines else {}
            out.append(
                {
                    "host_id": str(last.get("host_id") or hid),
                    "apm_path": str(path),
                    "rows": len(lines),
                    "last": last,
                }
            )
    except Exception:
        _log.debug("list_ttft_host_apm failed session=%s", sid, exc_info=True)
    return out


def _clear_session_markers(session_id: str = "") -> None:
    """Clear TTFT markers (tests / teardown).

    Args:
        session_id: specific session or empty to clear all.
    """
    if session_id:
        _session_markers.pop(session_id, None)
        try:
            from pathlib import Path

            p = Path(_ttft_receipt_dir()) / f"{session_id}.json"
            p.unlink(missing_ok=True)
        except Exception:
            _log.debug("unlink ttft receipt failed", exc_info=True)
    else:
        _session_markers.clear()


def wrap_os_sandbox_cmd(
    cmd: list,
    *,
    workdir: str = "",
    network: bool = False,
) -> list:
    """C5① sole harness production entry for OS sandbox argv wrap.

    Production paths (StageSandbox / LocalExecDriver) must call this instead of
    importing ``os_sandbox`` directly. Canonical implementation: ``infra.exec.os_sandbox``.

    Args:
        cmd: argv to wrap.
        workdir: working directory for binds.
        network: whether sandbox allows network.

    Returns:
        Wrapped argv, or original ``cmd`` on fail-open.

    Raises:
        Exception: ``SandboxRequiredError`` when production fail-closed requires sandbox.
    """
    try:
        # exec-bypass-ok: c5-1-adapter-wrap
        from infra.exec.os_sandbox import (
            SandboxRequiredError,
            build_os_sandbox_cmd,
            sandbox_fail_closed,
        )
    except ImportError:
        _log.debug("os_sandbox module unavailable, passthrough", exc_info=True)
        return list(cmd)

    try:
        return build_os_sandbox_cmd(
            list(cmd),
            workdir=workdir or "",
            network=bool(network),
        )
    except SandboxRequiredError:
        raise
    except Exception:
        if sandbox_fail_closed():
            raise
        _log.debug("os sandbox wrap failed, fail-open passthrough", exc_info=True)
        return list(cmd)


def sandbox_required_error_type() -> type:
    """Return SandboxRequiredError class for callers (no direct os_sandbox import).

    Returns:
        Exception subclass type (stub if os_sandbox unavailable).
    """
    try:
        # exec-bypass-ok: c5-1-adapter-wrap
        from infra.exec.os_sandbox import SandboxRequiredError

        return SandboxRequiredError
    except ImportError:
        return type("SandboxRequiredError", (Exception,), {})


async def run_docker_cli(
    docker_argv: Sequence[str],
    *,
    env: Optional[Mapping[str, str]] = None,
    timeout: Optional[float] = None,
) -> Tuple[int, bytes, bytes]:
    """C5① sole harness production entry for container CLI subprocess.

    Callers must not spawn the container binary directly; use this helper.

    Args:
        docker_argv: full argv including leading binary name, or args after it.
        env: optional env mapping.
        timeout: optional communicate timeout seconds.

    Returns:
        ``(returncode, stdout, stderr)``.

    Raises:
        asyncio.TimeoutError: when timeout elapses (process killed).
        FileNotFoundError: docker binary missing.
    """
    argv = [str(x) for x in docker_argv]
    if not argv:
        raise ValueError("docker_argv required")
    if argv[0] != "docker":
        argv = ["docker", *argv]

    # exec-bypass-ok: c5-1-adapter-docker
    proc = await asyncio.create_subprocess_exec(
        "docker",
        *argv[1:],
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=dict(env) if env is not None else None,
    )
    try:
        if timeout is not None and float(timeout) > 0:
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(), timeout=float(timeout)
            )
        else:
            stdout, stderr = await proc.communicate()
    except asyncio.TimeoutError:
        try:
            proc.kill()
        except Exception:
            _log.debug("docker kill after timeout failed", exc_info=True)
        try:
            await proc.wait()
        except Exception:
            _log.debug("docker wait after kill failed", exc_info=True)
        raise
    return int(proc.returncode or 0), stdout or b"", stderr or b""


def run_docker_cli_sync(
    docker_argv: Sequence[str],
    *,
    env: Optional[Mapping[str, str]] = None,
    timeout: Optional[float] = None,
    text: bool = False,
) -> Tuple[int, Any, Any]:
    """Sync docker CLI entry for non-async callers (C5①).

    Args:
        docker_argv: full argv including leading ``docker``, or args after it.
        env: optional env mapping.
        timeout: optional timeout seconds.
        text: decode stdout/stderr as str when True.

    Returns:
        ``(returncode, stdout, stderr)``.

    Raises:
        subprocess.TimeoutExpired: on timeout.
        FileNotFoundError: docker binary missing.
    """
    import subprocess

    argv = [str(x) for x in docker_argv]
    if not argv:
        raise ValueError("docker_argv required")
    if argv[0] != "docker":
        argv = ["docker", *argv]

    # exec-bypass-ok: c5-1-adapter-docker
    result = subprocess.run(
        ["docker", *argv[1:]],
        capture_output=True,
        text=bool(text),
        timeout=float(timeout) if timeout is not None and float(timeout) > 0 else None,
        env=dict(env) if env is not None else None,
    )
    return int(result.returncode or 0), result.stdout, result.stderr


def kill_exec_hand(handle: Any) -> Dict[str, Any]:
    """Kill hand for handle without terminating the core/brain process (Q2).

    Args:
        handle: ExecHandle or handle_id.

    Returns:
        Diagnostics from infra manager (``brain_pid``, ``killed_pid``, …).
    """
    mgr = _manager()
    info = dict(mgr.kill_hand(handle) or {})
    # Attribute as hand-layer death even when no execute result is returned.
    try:
        from core.harness.observability.failure_attribution import attribute_failure

        attr = attribute_failure(
            "sandbox_dead",
            failover_reason="sandbox_dead",
            error_code="EXEC002",
        )
        info["attribution_layer"] = attr.get("layer")
    except Exception:
        _log.debug("kill_exec_hand attribution skipped", exc_info=True)
    return info


def map_sandbox_dead(result: Any) -> Tuple[bool, str]:
    """Map execute result to (is_dead, failover_reason_value).

    Args:
        result: ExecCommandResult-like.

    Returns:
        (True, \"sandbox_dead\") if hand died; else (False, \"\").
    """
    err = getattr(result, "error", None) or ""
    code = getattr(result, "error_code", None) or ""
    if err == "sandbox_dead" or code == "EXEC002":
        # Phase G: attribute hand-layer death (session/brain/hand/provider)
        try:
            from core.harness.observability.failure_attribution import attribute_failure

            attr = attribute_failure(
                str(err),
                failover_reason="sandbox_dead",
                error_code=str(code or "EXEC002"),
            )
            _log.debug("sandbox_dead attributed layer=%s", attr.get("layer"))
        except Exception:
            _log.debug("sandbox_dead attribution skipped", exc_info=True)
        return True, "sandbox_dead"
    return False, ""


def kill_exec_hand(handle: Any) -> Dict[str, Any]:
    """Q2: force-kill hand for handle; brain/core process must keep running.

    Args:
        handle: ExecHandle from ensure_exec_handle.

    Returns:
        Diagnostics (killed_pid, brain_pid, attributed layer).
    """
    mgr = _manager()
    info = dict(mgr.kill_hand(handle) or {})
    # Attribute as sandbox_dead / hand so callers share one failure vocabulary.
    try:
        from core.harness.observability.failure_attribution import attribute_failure

        attr = attribute_failure(
            "sandbox_dead",
            failover_reason="sandbox_dead",
            error_code="EXEC002",
        )
        info["layer"] = attr.get("layer")
    except Exception:
        _log.debug("kill_exec_hand attribution skipped", exc_info=True)
    return info
