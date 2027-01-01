"""
Hooks System Module
"""

from core.utils.paths import get_aiplat_home, get_aiplat_data_dir
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Callable, Optional
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class HookPhase(Enum):
    """Hook execution phases"""
    # Execution hooks
    PRE_LOOP = "pre_loop"
    POST_LOOP = "post_loop"
    PRE_REASONING = "pre_reasoning"
    POST_REASONING = "post_reasoning"
    PRE_ACT = "pre_act"
    POST_ACT = "post_act"
    PRE_OBSERVE = "pre_observe"
    POST_OBSERVE = "post_observe"
    
    # Session hooks
    SESSION_START = "session_start"
    SESSION_END = "session_end"
    
    # Tool hooks
    PRE_TOOL_RATIONALE = "pre_tool_rationale"  # v3.0: require rationale before tool call
    PRE_TOOL_USE = "pre_tool_use"
    POST_TOOL_USE = "post_tool_use"
    
    # Skill hooks
    PRE_SKILL_USE = "pre_skill_use"
    POST_SKILL_USE = "post_skill_use"
    
    # Control hooks
    STOP = "stop"
    
    # Contract hooks (Sprint Contract)
    PRE_CONTRACT_CHECK = "pre_contract_check"
    POST_CONTRACT_CHECK = "post_contract_check"
    SCOPE_REVIEW = "scope_review"
    
    # Approval hooks (Human-in-the-Loop)
    PRE_APPROVAL_CHECK = "pre_approval_check"
    POST_APPROVAL_CHECK = "post_approval_check"


@dataclass
class HookContext:
    """Hook execution context"""
    phase: HookPhase
    state: Optional[Dict[str, Any]] = None
    result: Optional[Any] = None
    error: Optional[Exception] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


class Hook(Callable):
    """Hook definition"""
    
    def __init__(
        self,
        name: str,
        callback: Callable,
        phase: HookPhase,
        priority: int = 0
    ):
        """初始化。

        Args:
            name: name 参数。
            callback: callback 参数。
            phase: phase 参数。
            priority: priority 参数。
        """
        self.name = name
        self.callback = callback
        self.phase = phase
        self.priority = priority
    
    async def __call__(self, context: HookContext) -> Any:
        """__call__。

        Args:
            context: context 参数。
        """
        import asyncio
        if asyncio.iscoroutinefunction(self.callback):
            return await self.callback(context)
        return self.callback(context)


class IHookManager(ABC):
    """
    Hook manager interface
    """
    
    @abstractmethod
    def register(self, hook: Hook) -> None:
        """Register a hook。

        Args:
            hook: hook 参数。
        """
        pass
    
    @abstractmethod
    def unregister(self, name: str) -> None:
        """Unregister a hook。

        Args:
            name: name 参数。
        """
        pass
    
    @abstractmethod
    async def trigger(self, phase: HookPhase, context: HookContext) -> List[Any]:
        """Trigger hooks for a phase。

        Args:
            phase: phase 参数。
            context: context 参数。
        """
        pass
    
    @abstractmethod
    def get_hooks(self, phase: HookPhase) -> List[Hook]:
        """Get hooks for a phase。

        Args:
            phase: phase 参数。
        """
        pass


class HookManager(IHookManager):
    """
    Default hook manager implementation
    """
    
    def __init__(self):
        """初始化。
        """
        self._hooks: Dict[HookPhase, List[Hook]] = {phase: [] for phase in HookPhase}
        # Register default hooks
        try:
            for hook in get_default_hooks().values():
                self.register(hook)
        except Exception as e:
            logging.debug(str(e), exc_info=True)
        # Optional: load workspace hooks (Claude Code-style extension point)
        try:
            from .workspace_loader import load_workspace_hooks

            load_workspace_hooks(hook_manager=self)
        except Exception as e:
            logging.debug(str(e), exc_info=True)
        # Optional: CC/Codex hooks.json protocol bridge (G6, 配置存在时装载)
        try:
            from .cc_bridge import load_cc_hooks_if_configured

            load_cc_hooks_if_configured(self)
        except Exception as e:
            logging.debug(str(e), exc_info=True)
    
    def register(self, hook: Hook) -> None:
        """Register a hook。

        Args:
            hook: hook 参数。
        """
        self._hooks[hook.phase].append(hook)
        self._hooks[hook.phase].sort(key=lambda h: h.priority, reverse=True)
    
    def unregister(self, name: str) -> None:
        """Unregister a hook by name。

        Args:
            name: name 参数。
        """
        for hooks in self._hooks.values():
            for i, hook in enumerate(hooks):
                if hook.name == name:
                    hooks.pop(i)
                    return
    
    async def trigger(self, phase: HookPhase, context: HookContext) -> List[Any]:
        """Trigger hooks for a phase。

        Args:
            phase: phase 参数。
            context: context 参数。
        """
        results = []
        
        for hook in self._hooks[phase]:
            try:
                result = await hook(context)
                results.append(result)
            except Exception as e:
                # 生产环境可观测：保留堆栈信息
                logger.exception("Hook %s failed (phase=%s)", hook.name, phase.value)
        
        return results
    
    def get_hooks(self, phase: HookPhase) -> List[Hook]:
        """Get hooks for a phase。

        Args:
            phase: phase 参数。
        """
        return self._hooks[phase].copy()


def create_hook(
    name: str,
    callback: Callable,
    phase: HookPhase,
    priority: int = 0
) -> Hook:
    """Create a hook。

    Args:
        name: name 参数。
        callback: callback 参数。
        phase: phase 参数。
        priority: priority 参数。
    """
    return Hook(name=name, callback=callback, phase=phase, priority=priority)


def get_default_hooks() -> Dict[str, Hook]:
    """Get default system hooks"""
    hooks = {}
    
    # Pre-loop hook
    async def pre_loop_hook(context: HookContext):
        context.state = context.state or {}
        context.state["step_count"] = 0
    
    hooks["pre_loop"] = create_hook(
        name="pre_loop",
        callback=pre_loop_hook,
        phase=HookPhase.PRE_LOOP,
        priority=100
    )
    
    # Post-loop hook
    async def post_loop_hook(context: HookContext):
        logger.info("Loop completed: %s", context.state)
    
    hooks["post_loop"] = create_hook(
        name="post_loop",
        callback=post_loop_hook,
        phase=HookPhase.POST_LOOP,
        priority=100
    )
    
    # Pre-tool-use hook
    async def pre_tool_use_hook(context: HookContext):
        logger.info("Tool call: %s", context.metadata.get("tool_name"))
    
    hooks["pre_tool_use"] = create_hook(
        name="pre_tool_use",
        callback=pre_tool_use_hook,
        phase=HookPhase.PRE_TOOL_USE,
        priority=50
    )

    # Pre-reasoning repo inference: try to pick correct CLAUDE.md BEFORE LLM reasoning.
    # This helps the model plan/think under the right project guidelines, not only at tool time.
    async def repo_root_from_messages_hook(context: HookContext):
        import os
        from pathlib import Path

        meta = context.state or {}
        # Only do best-effort inference; never hard-fail here.
        try:
            from core.harness.context.claude_md import infer_claude_md_files_from_text
            from core.harness.kernel.execution_context import get_active_workspace_context, set_active_workspace_context, ActiveWorkspaceContext
        except Exception:
            return {"allow": True}

        # Already has multi files -> nothing to do
        wctx0 = get_active_workspace_context()
        if wctx0 and getattr(wctx0, "claude_md_files", None):
            return {"allow": True}

        task = str(meta.get("task") or "")
        msgs = meta.get("messages") if isinstance(meta.get("messages"), list) else []
        tail = []
        for m in msgs[-8:]:
            if isinstance(m, dict):
                tail.append(str(m.get("content") or ""))
        text = "\n".join([task] + tail).strip()
        if not text:
            return {"allow": True}

        files = infer_claude_md_files_from_text(text)
        if not files:
            return {"allow": True}

        # Choose a base repo_root for context engine; keep existing repo_root if set.
        repo_root = getattr(wctx0, "repo_root", None) if wctx0 else None
        if not (isinstance(repo_root, str) and repo_root.strip()):
            # best-effort: common parent of all CLAUDE.md files if it has CLAUDE.md, else use first file parent
            try:
                parents = [Path(f).resolve().parent for f in files]
                common = parents[0]
                for p in parents[1:]:
                    while common not in p.parents and common != p:
                        common = common.parent
                repo_root = str(common)
            except Exception:
                repo_root = str(Path(files[0]).resolve().parent)

        set_active_workspace_context(
            ActiveWorkspaceContext(
                repo_root=str(repo_root) if repo_root else None,
                toolset=getattr(wctx0, "toolset", None) if wctx0 else None,
                claude_md_files=list(files),
            )
        )
        return {"allow": True, "claude_md_files": list(files), "repo_root_selected": repo_root}

    hooks["pre_reasoning_repo_root_from_messages"] = create_hook(
        name="pre_reasoning_repo_root_from_messages",
        callback=repo_root_from_messages_hook,
        phase=HookPhase.PRE_REASONING,
        priority=90,
    )

    # Repo-aware CLAUDE.md selection (per-file nearest ancestor)
    # - Updates active workspace context repo_root (and optional claude_md_files)
    # - Optionally enforces presence of CLAUDE.md for write/edit operations
    async def repo_root_from_tool_args_hook(context: HookContext):
        import os
        from pathlib import Path

        meta = context.state or {}
        tool_name = meta.get("tool_name") or meta.get("tool")
        tool_args = meta.get("tool_args") or {}

        # Only try when args looks like a dict
        if not isinstance(tool_args, dict):
            return {"allow": True}

        try:
            from core.harness.context.claude_md import find_nearest_claude_md_root, load_claude_md
            from core.harness.kernel.execution_context import get_active_workspace_context, set_active_workspace_context, ActiveWorkspaceContext
        except Exception:
            return {"allow": True}

        # Extract likely file paths from tool args
        PATH_KEYS = {"path", "file", "file_path", "filepath", "filename", "target_path", "dest_path", "src_path"}
        LIST_KEYS = {"paths", "file_paths", "files"}

        candidates = []
        for k, v in list(tool_args.items()):
            kk = str(k or "").strip().lower()
            if kk in PATH_KEYS and isinstance(v, str):
                candidates.append(v)
            elif kk in LIST_KEYS and isinstance(v, list):
                for x in v:
                    if isinstance(x, str):
                        candidates.append(x)

        # If repo_root is already explicitly provided, prefer it.
        explicit_repo_root = None
        for k in ("repo_root", "directory", "workspace_root"):
            if isinstance(tool_args.get(k), str) and str(tool_args.get(k)).strip():
                explicit_repo_root = str(tool_args.get(k)).strip()
                break

        roots = []
        for p in candidates:
            p0 = str(p or "").strip()
            if not p0.startswith("/"):
                continue
            r = find_nearest_claude_md_root(p0)
            if r:
                roots.append(r)

        roots = list(dict.fromkeys([r for r in roots if r]))  # dedup preserve order

        # Nothing to do
        if explicit_repo_root or not roots:
            return {"allow": True, "repo_root_selected": explicit_repo_root or None}

        # Choose: single root => use it; multiple => use workspace root if present, and pass all CLAUDE.md files
        selected_root = roots[0] if len(roots) == 1 else None
        claude_files = []
        for r in roots:
            try:
                p = str(Path(r) / "CLAUDE.md")
                if Path(p).is_file():
                    claude_files.append(p)
            except Exception:
                continue

        if not selected_root:
            # best-effort workspace fallback: first common parent that has CLAUDE.md, else keep current repo_root
            try:
                # simplest: use common parent of all roots
                parents = [Path(r).resolve() for r in roots]
                common = parents[0]
                for p in parents[1:]:
                    while common not in p.parents and common != p:
                        common = common.parent
                if (common / "CLAUDE.md").is_file():
                    selected_root = str(common)
            except Exception:
                selected_root = None

        wctx = get_active_workspace_context()
        # If we have CLAUDE.md files, persist them for downstream prompt assembly even if selected_root is None.
        if claude_files:
            selected_root = selected_root or (getattr(wctx, "repo_root", None) if wctx else None) or roots[0]
            set_active_workspace_context(
                ActiveWorkspaceContext(
                    repo_root=str(selected_root) if selected_root else None,
                    toolset=getattr(wctx, "toolset", None) if wctx else None,
                    claude_md_files=claude_files or None,
                )
            )

        # Optional enforcement: require all touched paths to have a nearest CLAUDE.md root
        enforce = os.getenv("AIPLAT_ENFORCE_CLAUDE_MD", "false").strip().lower() in ("1", "true", "yes", "y", "on")
        if enforce:
            # If multiple roots and no CLAUDE.md found for some path, deny.
            missing = []
            for p in candidates:
                p0 = str(p or "").strip()
                if not p0.startswith("/"):
                    continue
                if not find_nearest_claude_md_root(p0):
                    missing.append(p0)
            if missing:
                return {"allow": False, "reason": f"CLAUDE.md is required for touched paths but not found: {missing[:3]}"}

            # Also block if selected repo_root's CLAUDE.md is blocked by policy
            try:
                if selected_root:
                    _c, _p, d = load_claude_md(str(selected_root))
                    if getattr(d, "action", "none") in {"block", "approval_required"}:
                        return {"allow": False, "reason": f"CLAUDE.md blocked by policy under {selected_root}"}
            except Exception:
                return {"allow": False, "reason": "CLAUDE.md enforcement failed during tool selection"}

        return {"allow": True, "repo_root_selected": selected_root, "claude_md_files": claude_files}

    hooks["pre_approval_check_repo_root_from_tool_args"] = create_hook(
        name="pre_approval_check_repo_root_from_tool_args",
        callback=repo_root_from_tool_args_hook,
        phase=HookPhase.PRE_APPROVAL_CHECK,
        priority=90,
    )

    # Secret scan on write/edit tool args (PRE_APPROVAL). Env:
    #   AIPLAT_SECURITY_SCAN_TOOLS=write,edit
    #   AIPLAT_SECURITY_SCAN_TOOL_ALLOWLIST=write   (only these tools scanned)
    #   AIPLAT_SECURITY_SCAN_TOOL_DENYLIST=write    (skip scan for these)
    async def _security_scan_tool_args_hook(context: HookContext):
        import json
        import re

        meta = context.state or {}
        tool_name = str(meta.get("tool_name") or meta.get("tool") or "").strip()
        tool_l = tool_name.lower()
        if not tool_l:
            return {"allow": True}

        allow_raw = (os.getenv("AIPLAT_SECURITY_SCAN_TOOL_ALLOWLIST") or "").strip()
        deny_raw = (os.getenv("AIPLAT_SECURITY_SCAN_TOOL_DENYLIST") or "").strip()
        tools_raw = (os.getenv("AIPLAT_SECURITY_SCAN_TOOLS") or "write,edit,WRITE,EDIT").strip()
        allow = {t.strip().lower() for t in allow_raw.split(",") if t.strip()} if allow_raw else set()
        deny = {t.strip().lower() for t in deny_raw.split(",") if t.strip()} if deny_raw else set()
        scan_tools = {t.strip().lower() for t in tools_raw.split(",") if t.strip()} or {"write", "edit"}

        if tool_l in deny:
            return {"allow": True, "security_scan": "skipped_denylist"}
        if allow and tool_l not in allow:
            return {"allow": True, "security_scan": "skipped_not_allowlisted"}
        if tool_l not in scan_tools and tool_l not in allow:
            return {"allow": True, "security_scan": "skipped_not_in_tools"}

        args = meta.get("tool_args") or {}
        try:
            blob = json.dumps(args, ensure_ascii=False) if not isinstance(args, str) else args
        except Exception:
            blob = str(args)
        # OpenAI-style keys and common credential shapes
        secret_re = re.compile(
            r"(sk-[A-Za-z0-9]{16,}|api[_-]?key\s*[:=]\s*['\"]?[A-Za-z0-9_\-]{16,})",
            re.I,
        )
        hit = secret_re.search(blob or "")
        if hit:
            events = None
            ctx = meta.get("context")
            if isinstance(ctx, dict):
                events = ctx.setdefault("audit_events", [])
                if isinstance(events, list):
                    events.append(
                        {
                            "event": "security_scan",
                            "tool_name": tool_name,
                            "reason": "secret_pattern",
                            "match": hit.group(0)[:12] + "…",
                        }
                    )
            return {
                "allow": False,
                "reason": f"security_scan: secret-like content blocked for tool {tool_name}",
            }
        return {"allow": True, "security_scan": "clean"}

    hooks["pre_approval_security_scan"] = create_hook(
        name="pre_approval_security_scan",
        callback=_security_scan_tool_args_hook,
        phase=HookPhase.PRE_APPROVAL_CHECK,
        priority=95,
    )

    # Session hooks (lightweight defaults)
    async def session_start_hook(context: HookContext):
        context.state = context.state or {}
        context.state.setdefault("session_started", True)

    hooks["session_start"] = create_hook(
        name="session_start",
        callback=session_start_hook,
        phase=HookPhase.SESSION_START,
        priority=100,
    )

    # T1b: optional team harness autosync (default off). Fire-and-forget; never blocks.
    async def _team_harness_autosync_hook(context: HookContext):
        try:
            from core.harness.team.harness import maybe_autosync_team_harness

            maybe_autosync_team_harness(background=True)
        except Exception:
            logger.debug("team_harness autosync hook skipped", exc_info=True)
        return {"allow": True}

    hooks["team_harness_autosync"] = create_hook(
        name="team_harness_autosync",
        callback=_team_harness_autosync_hook,
        phase=HookPhase.SESSION_START,
        priority=20,
    )

    async def session_end_hook(context: HookContext):
        return {"ended": True, "reason": context.state.get("reason")}

    hooks["session_end"] = create_hook(
        name="session_end",
        callback=session_end_hook,
        phase=HookPhase.SESSION_END,
        priority=100,
    )

    # Hivemind Session→Wiki：opt-in via AIPLAT_SESSION_WIKI=true
    try:
        from core.harness.memory.session_wiki import session_wiki_worker_hook

        hooks["session_wiki_worker"] = create_hook(
            name="session_wiki_worker",
            callback=session_wiki_worker_hook,
            phase=HookPhase.SESSION_END,
            priority=40,
        )
    except Exception:
        logging.getLogger(__name__).debug("session_wiki_worker hook skip", exc_info=True)

    # Contract enforcement: require project-level CLAUDE.md (server-side).
    # This makes project guidelines effective in the execution chain, not just in IDEs.
    async def enforce_claude_md_hook(context: HookContext):
        import os
        from pathlib import Path

        enforce = os.getenv("AIPLAT_ENFORCE_CLAUDE_MD", "false").strip().lower() in ("1", "true", "yes", "y", "on")
        if not enforce:
            return {"allow": True}

        try:
            from core.harness.kernel.execution_context import get_active_workspace_context
            from core.harness.kernel.execution_context import set_active_workspace_context, ActiveWorkspaceContext
            from core.harness.context.claude_md import load_claude_md, infer_claude_md_files_from_text

            wctx = get_active_workspace_context()
            repo_root = getattr(wctx, "repo_root", None) if wctx else None
            # If no repo_root is provided, try infer from loop state/task/messages (best-effort).
            if not (isinstance(repo_root, str) and repo_root.strip()):
                try:
                    st = (context.state or {}).get("state")  # LoopState (best-effort)
                    ctx = getattr(st, "context", None) if st is not None else None
                    task = str((ctx or {}).get("task") or "") if isinstance(ctx, dict) else ""
                    msgs = (ctx or {}).get("messages") if isinstance(ctx, dict) else []
                    tail = []
                    if isinstance(msgs, list):
                        for m in msgs[-8:]:
                            if isinstance(m, dict):
                                tail.append(str(m.get("content") or ""))
                    text = "\n".join([task] + tail).strip()
                    files = infer_claude_md_files_from_text(text) if text else []
                    if files:
                        # use common parent as repo_root
                        try:
                            import pathlib

                            parents = [pathlib.Path(f).resolve().parent for f in files]
                            common = parents[0]
                            for p in parents[1:]:
                                while common not in p.parents and common != p:
                                    common = common.parent
                            repo_root = str(common)
                        except Exception:
                            repo_root = str(Path(files[0]).resolve().parent)
                        set_active_workspace_context(
                            ActiveWorkspaceContext(
                                repo_root=str(repo_root),
                                toolset=getattr(wctx, "toolset", None) if wctx else None,
                                claude_md_files=list(files),
                            )
                        )
                except Exception as e:
                    logging.debug(str(e), exc_info=True)
            # Still no repo_root -> allow (backward compatible) but record
            if not (isinstance(repo_root, str) and repo_root.strip()):
                return {"allow": True, "claude_md": {"enforced": True, "skipped": "no_repo_root"}}

            content, used_path, decision = load_claude_md(str(repo_root))
            if not used_path or not Path(used_path).is_file():
                return {"allow": False, "reason": f"CLAUDE.md is required but not found under repo_root={repo_root}"}
            if not (content or "").strip():
                return {"allow": False, "reason": f"CLAUDE.md is required but empty: {used_path}"}
            action = getattr(decision, "action", "none")
            if action in {"block", "approval_required"}:
                pol = getattr(decision, "policy", None)
                findings = getattr(decision, "findings", None) or []
                return {"allow": False, "reason": f"CLAUDE.md blocked by policy={pol}, findings={findings}", "metadata": {"file": used_path}}
            return {"allow": True, "claude_md": {"enforced": True, "file": used_path, "sha256": getattr(decision, 'sha256', None)}}
        except Exception as e:
            # Fail closed when enforcement is enabled (safer default).
            return {"allow": False, "reason": f"CLAUDE.md enforcement failed: {e}"}


    # ── Auto-evaluation hook ──────────────────────────────────────────
    async def auto_eval_session_end_hook(context: HookContext):
        u"""Automatically evaluate agent execution quality at session end.
        
        Opt-in via AIPLAT_ENABLE_AUTO_EVAL=true.
        Captures basic task completion, step count, error count, and tool call stats.
        Saves to ~/.aiplat/eval_results/ for the evaluation dashboard.
        """
        import os as _os, json as _json, time as _time
        if _os.getenv("AIPLAT_ENABLE_AUTO_EVAL", "").lower() not in ("1", "true", "yes"):
            return {"continue": True}
        
        try:
            loop_state = context.state.get("state") if isinstance(context.state, dict) else None
            if not loop_state:
                return {"continue": True}
            
            ctx = getattr(loop_state, "context", {}) or {}
            run_id = ctx.get("_run_id", "") or ""
            agent_id = ctx.get("_agent_id", "") or "unknown"
            output = ctx.get("output", "") or ""
            stop_reason = ctx.get("_stop_reason", "unknown")
            error = ctx.get("error", None) or ctx.get("_error", None)
            
            messages = getattr(loop_state, "messages", None) or []
            steps = len(messages) if messages else 0
            
            # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
            from core.api.core_facade import TaskResultLevel
            if error:
                level = TaskResultLevel.ERROR_FAILURE
            elif str(stop_reason).lower() in ("finished", "max_steps", "stop", "done") and output:
                level = TaskResultLevel.COMPLETE
            elif stop_reason == "PAUSED":
                level = TaskResultLevel.PARTIAL
            else:
                level = TaskResultLevel.CORRECT_FAILURE if output else TaskResultLevel.ERROR_FAILURE
            
            tool_calls, tool_errors, tokens_est = 0, 0, 0
            try:
                history = getattr(loop_state, "history", None) or []
                for entry in history:
                    if isinstance(entry, dict):
                        kind = entry.get("kind", "")
                        if kind in ("tool_call", "tool"):
                            tool_calls += 1
                            if entry.get("error") or entry.get("status") == "error":
                                tool_errors += 1
                msg_text = ""
                for m in messages:
                    msg_text += str(getattr(m, "content", m)) if not isinstance(m, str) else m
                tokens_est = len(msg_text) // 4 if msg_text else 0
            except Exception as e:
                logging.debug(str(e), exc_info=True)
            
            result = {
                "agent_id": agent_id, "eval_set_id": "auto_session", "eval_time": _time.time(),
                "total_tasks": 1,
                "composite_score": {"complete": 100, "partial": 70, "correct_failure": 40, "error_failure": 0}[level.value],
                "grade": {"complete": "A", "partial": "B", "correct_failure": "C", "error_failure": "F"}[level.value],
                "task_completion": {"level": level.value,
                    "complete": 1 if level == TaskResultLevel.COMPLETE else 0,
                    "partial": 1 if level == TaskResultLevel.PARTIAL else 0,
                    "error_failure": 1 if level == TaskResultLevel.ERROR_FAILURE else 0,
                    "reliability": 100.0 if level != TaskResultLevel.ERROR_FAILURE else 0.0},
                "tool_quality": {"overall": 100.0 if tool_calls == 0 else round((1 - tool_errors/max(tool_calls,1))*100,1)},
                "step_efficiency": {"avg_steps": steps},
                "safety": {"violations": 0}, "cost": {"tokens_per_task": tokens_est, "calls_per_task": tool_calls},
                "run_id": run_id, "stop_reason": stop_reason,
            }
            
            from pathlib import Path as _Path
            results_dir = _Path(get_aiplat_home()) / "eval_results"
            results_dir.mkdir(parents=True, exist_ok=True)
            out_path = results_dir / f"{agent_id}_{int(_time.time())}_auto.json"
            out_path.write_text(_json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            
        except Exception:
            import logging as _logging
            _logging.getLogger("auto_eval").warning("auto_eval_session_end failed", exc_info=True)
        
        return {"continue": True}
    
    hooks["auto_eval_session_end"] = create_hook(
        name="auto_eval_session_end",
        callback=auto_eval_session_end_hook,
        phase=HookPhase.SESSION_END,
        priority=50,
    )

    hooks["pre_contract_check_claude_md"] = create_hook(
        name="pre_contract_check_claude_md",
        callback=enforce_claude_md_hook,
        phase=HookPhase.PRE_CONTRACT_CHECK,
        priority=95,
    )

    # ── OnErrorReflector: consecutive tool_call failure → LLM reflection ──
    async def on_error_reflector_hook(context: HookContext):
        u"""Phase 4.1: If >=2 consecutive tool_call failures, inject reasoning hint."""
        try:
            ctx = context.state or {}
            observations = ctx.get("_observations") or []
            if len(observations) < 2:
                return {"continue": True}

            recent = observations[-3:]
            error_count = sum(1 for o in recent if isinstance(o, str) and any(
                kw in o.lower() for kw in ("error:", "failed", "exception", "tool_error", "traceback")))
            if error_count < 2:
                return {"continue": True}

            from core.harness.infrastructure.hooks.on_error_reflector import create_on_error_reflector
            reflector = create_on_error_reflector()
            hint = await reflector.on_post_observe(context)
            if hint and isinstance(hint, dict) and hint.get("reasoning_hint"):
                ctx["_reflection_hint"] = str(hint["reasoning_hint"])
                logging.getLogger("aiplat.hooks").info(
                    f"OnErrorReflector: injected reasoning hint after {error_count} consecutive errors"
                )
        except Exception as e:
            logging.debug(str(e), exc_info=True)
        return {"continue": True}

    hooks["on_error_reflector"] = create_hook(
        name="on_error_reflector",
        callback=on_error_reflector_hook,
        phase=HookPhase.POST_OBSERVE,
        priority=45,
    )

    # ── LearnNudge: 会话内实时学习触发 (P1-A1) ──
    try:
        # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
        from core.api.core_facade import create_learn_nudge_hook
        hooks["learn_nudge"] = create_learn_nudge_hook()
    except Exception as e:
        logging.debug("learn_nudge hook not registered: %s", e, exc_info=True)

    # ── DevilAdvocate: pre-execution risk simulation ──
    async def devil_advocate_hook(context: HookContext):
        """Phase 8: Before high-risk tool execution, run failure simulation.

        If the planned action matches a high-risk tool (file_write, code_exec,
        database, shell_exec, browser), calls a lightweight LLM to analyze:
          1. Most likely failure mode
          2. Irreversible side effects
          3. Safer alternative approach

        Warning is injected into state.context["_devil_hint"] for the agent.
        Never blocks — low-risk actions pass through immediately.
        """
        try:
            ctx = context.state or {}
            tool_name = str(ctx.get("tool_name", ctx.get("_current_tool", "")))
            if not tool_name:
                return {"continue": True}

            from core.harness.infrastructure.hooks.devil_advocate import get_devil_advocate
            da = get_devil_advocate()
            if not da.enabled:
                return {"continue": True}

            hint = await da.on_pre_act(tool_name=tool_name, state=ctx)
            if hint.get("warning"):
                ctx["_devil_hint"] = hint["warning"]
                ctx["_devil_mitigation"] = hint.get("mitigation", "")
                ctx["_devil_risk_level"] = hint.get("risk_level", 0)
                logging.info(f"DevilAdvocate: risk{hint.get('risk_level',0)} — {tool_name}")
        except Exception as e:
            logging.debug(str(e), exc_info=True)
        return {"continue": True}

    hooks["devil_advocate"] = create_hook(
        name="devil_advocate",
        callback=devil_advocate_hook,
        phase=HookPhase.PRE_ACT,
        priority=20,
    )

    # ── OntologyValidator hooks (Phase 51) ───────────────────────────────

    async def ontology_pre_tool_use_hook(context: HookContext):
        """PreToolUse: ontology-level legality check (best-effort)."""
        try:
            ctx = context.state or {}
            tool_name = str(ctx.get("tool_name", ctx.get("_current_tool", "")))
            state = ctx.get("_pipeline_state", ctx)
            domain_id = str(state.get("domain_id", state.get("domain", {}).get("id", "")))
            if not domain_id or not tool_name:
                return {"continue": True}

            from core.harness.infrastructure.gates.ontology_validator import OntologyValidator
            validator = OntologyValidator()
            result = validator.pre_check(domain_id, tool_name, state, tool_name=tool_name)
            if not result.passed and result.block:
                logging.warning("OntologyValidator PRE blocked: %s → %s", tool_name, result.reason)
                ctx["_onto_validation_blocked"] = result.reason
                return {"continue": False, "reason": result.reason}
            if result.warnings:
                ctx["_onto_warnings"] = result.warnings
        except Exception:
            logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)
        return {"continue": True}

    hooks["ontology_pre_tool_use"] = create_hook(
        name="ontology_pre_tool_use",
        callback=ontology_pre_tool_use_hook,
        phase=HookPhase.PRE_TOOL_USE,
        priority=65,  # After PolicyGate (70) but before execution
    )

    async def ontology_stop_hook(context: HookContext):
        """Stop: ontology closure check."""
        try:
            ctx = context.state or {}
            state = ctx.get("_pipeline_state", ctx)
            domain_id = str(state.get("domain_id", state.get("domain", {}).get("id", "")))
            if not domain_id:
                return {"continue": True}

            from core.harness.infrastructure.gates.ontology_validator import OntologyValidator
            validator = OntologyValidator()
            result = validator.final_check(domain_id, state)
            if not result.passed:
                logging.warning("OntologyValidator STOP: %s", result.reason)
                ctx["_onto_closure_failed"] = result.reason
                return {"continue": False, "reason": result.reason}
        except Exception:
            logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)
        return {"continue": True}

    hooks["ontology_stop_hook"] = create_hook(
        name="ontology_stop_hook",
        callback=ontology_stop_hook,
        phase=HookPhase.STOP,
        priority=60,
    )

    return hooks
