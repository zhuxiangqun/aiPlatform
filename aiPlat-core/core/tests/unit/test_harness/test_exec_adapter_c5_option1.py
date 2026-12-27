"""C5① Exec Adapter OS sandbox wrap unit tests (internal symbols)."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from core.harness.execution.exec_adapter import (
    sandbox_required_error_type,
    wrap_os_sandbox_cmd,
)


def test_wrap_returns_list():
    out = wrap_os_sandbox_cmd(["echo", "hi"], workdir="/tmp", network=False)
    assert isinstance(out, list)
    assert len(out) >= 1


def test_sandbox_required_error_type_is_exception():
    cls = sandbox_required_error_type()
    assert issubclass(cls, Exception)


def test_stage_sandbox_has_no_direct_os_sandbox_import():
    path = (
        Path(__file__).resolve().parents[3]
        / "harness"
        / "execution"
        / "sandbox.py"
    )
    src = path.read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and "os_sandbox" in node.module:
            raise AssertionError(f"direct os_sandbox import at line {node.lineno}")
        if isinstance(node, ast.Import):
            for alias in node.names:
                if "os_sandbox" in (alias.name or ""):
                    raise AssertionError(f"direct os_sandbox import at line {node.lineno}")


def test_local_driver_has_no_direct_os_sandbox_import():
    path = (
        Path(__file__).resolve().parents[3]
        / "apps"
        / "exec_drivers"
        / "local.py"
    )
    if not path.is_file():
        pytest.skip("legacy exec_drivers.local removed (infra.exec only)")
    src = path.read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and "os_sandbox" in node.module:
            raise AssertionError(f"direct os_sandbox import at line {node.lineno}")


def _has_docker_subprocess_literal(path: Path) -> bool:
    src = path.read_text(encoding="utf-8")
    tree = ast.parse(src)

    def _const_str(node: ast.AST):
        return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        name = fn.attr if isinstance(fn, ast.Attribute) else (fn.id if isinstance(fn, ast.Name) else "")
        if name != "create_subprocess_exec" or not node.args:
            continue
        if _const_str(node.args[0]) == "docker":
            return True
    return False


def test_stage_sandbox_no_direct_docker_subprocess():
    path = (
        Path(__file__).resolve().parents[3]
        / "harness"
        / "execution"
        / "sandbox.py"
    )
    assert not _has_docker_subprocess_literal(path)


def test_docker_driver_no_direct_docker_subprocess():
    path = (
        Path(__file__).resolve().parents[3]
        / "apps"
        / "exec_drivers"
        / "docker.py"
    )
    if not path.is_file():
        pytest.skip("legacy exec_drivers.docker removed (infra.exec only)")
    assert not _has_docker_subprocess_literal(path)


@pytest.mark.asyncio
async def test_run_docker_cli_missing_binary(monkeypatch):
    import asyncio
    from core.harness.execution import exec_adapter as ea

    async def _boom(*_a, **_k):
        raise FileNotFoundError("docker")

    monkeypatch.setattr(asyncio, "create_subprocess_exec", _boom)
    with pytest.raises(FileNotFoundError):
        await ea.run_docker_cli(["docker", "version"])


def test_skill_simulator_no_direct_docker_subprocess():
    path = (
        Path(__file__).resolve().parents[3]
        / "apps"
        / "learning"
        / "skill_simulator.py"
    )
    assert not _has_docker_subprocess_literal(path)
    # also no subprocess.run(["docker"...]) via AST list first elem
    src = path.read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        name = fn.attr if isinstance(fn, ast.Attribute) else (fn.id if isinstance(fn, ast.Name) else "")
        if name != "run" or not node.args:
            continue
        arg0 = node.args[0]
        if isinstance(arg0, (ast.List, ast.Tuple)) and arg0.elts:
            first = arg0.elts[0]
            if isinstance(first, ast.Constant) and first.value == "docker":
                raise AssertionError(f"direct subprocess.run([docker...]) at {node.lineno}")


def test_git_pusher_no_direct_docker_subprocess():
    path = (
        Path(__file__).resolve().parents[3]
        / "apps"
        / "ops"
        / "deployment"
        / "git_pusher.py"
    )
    assert not _has_docker_subprocess_literal(path)
    src = path.read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        name = fn.attr if isinstance(fn, ast.Attribute) else (fn.id if isinstance(fn, ast.Name) else "")
        if name != "run" or not node.args:
            continue
        arg0 = node.args[0]
        if isinstance(arg0, (ast.List, ast.Tuple)) and arg0.elts:
            first = arg0.elts[0]
            if isinstance(first, ast.Constant) and first.value == "docker":
                raise AssertionError(f"direct subprocess.run([docker...]) at {node.lineno}")


def test_run_docker_cli_sync_invokes_subprocess(monkeypatch):
    import subprocess
    from core.harness.execution.exec_adapter import run_docker_cli_sync

    class _R:
        returncode = 0
        stdout = b"ok"
        stderr = b""

    calls = []

    def _fake_run(argv, **kwargs):
        calls.append(argv)
        return _R()

    monkeypatch.setattr(subprocess, "run", _fake_run)
    rc, out, _err = run_docker_cli_sync(["info"], timeout=1)
    assert rc == 0 and out == b"ok"
    assert calls and calls[0][0] == "docker"
