"""
Agent Manager - Manages Agent instances

Provides CRUD operations for agents and skill/tool bindings.
"""

from core.utils.paths import get_aiplat_home, get_aiplat_data_dir
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
import json
import hashlib
import logging
from datetime import datetime, timezone
import uuid
import os
from pathlib import Path

import yaml

from core.harness.state import AgentStateEnum


@dataclass
class AgentInfo:
    """Agent information"""
    id: str
    name: str
    type: str  # ReAct, RAG, Plan, Conversational, Tool-Using, Multi-Agent
    # Governance lifecycle status (draft, ready, published, listed, deprecated)
    status: str
    # Runtime execution state (initializing, running, stopped, error)
    runtime_state: str = "stopped"
    config: Dict[str, Any] = field(default_factory=dict)
    skills: List[str] = field(default_factory=list)
    tools: List[str] = field(default_factory=list)
    memory_config: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    version: str = "1.0.0"
    metadata: Dict[str, Any] = field(default_factory=dict)
    mcp_ids: List[str] = field(default_factory=list)
    workflow_ids: List[str] = field(default_factory=list)
    agent_ids: List[str] = field(default_factory=list)
    category: str = ""
    tags: List[str] = field(default_factory=list)
    phase: str = ""
    enabled: bool = True


@dataclass
class AgentStats:
    """Agent execution statistics"""
    total_executions: int = 0
    success_count: int = 0
    failed_count: int = 0
    avg_duration_ms: float =0.0
    success_rate: float = 0.0


@dataclass
class SkillBinding:
    """Skill binding to agent"""
    skill_id: str
    skill_name: str
    skill_type: str
    call_count: int = 0
    success_rate: float = 0.0
    last_called: Optional[datetime] = None


@dataclass
class ToolBinding:
    """Tool binding to agent"""
    tool_id: str
    tool_name: str
    tool_type: str
    call_count: int = 0
    success_rate: float = 0.0
    last_called: Optional[datetime] = None


@dataclass
class AgentVersion:
    """Agent version"""
    version: str
    status: str
    created_at: datetime
    changes: str


def _notify_resource_mutated(resource_type: str, action: str, resource_id: str) -> None:
    """Fire-and-forget publish to EventBus so graph caches know to invalidate."""
    try:
        from core.harness.observability.events import EventBus, EventType
        EventBus.get_instance().emit(
            event_type=EventType.RESOURCE_MUTATED,
            source="AgentManager",
            data={"resource_type": resource_type, "action": action, "resource_id": resource_id},
        )
    except Exception as e:
        logging.debug(str(e), exc_info=True)


class AgentManager:
    """
    Agent Manager - Manages Agent instances
    
    Provides:
    - Agent CRUD operations
    - Agent skill/tool bindings
    - Agent execution history
    - Agent statistics
    """
    
    def __init__(
        self,
        seed: bool = True,
        *,
        scope: str = "engine",
        reserved_ids: Optional[set] = None,
    ):
        """初始化。

        Args:
            seed: seed 参数。
            scope: scope 参数。
            reserved_ids: reserved_ids 参数。
        """
        self._agents: Dict[str, AgentInfo] = {}
        self._stats: Dict[str, AgentStats] = {}
        self._skill_bindings: Dict[str, List[SkillBinding]] = {}
        self._tool_bindings: Dict[str, List[ToolBinding]] = {}
        self._execution_history: Dict[str, List[Dict]] = {}
        self._versions: Dict[str, List[AgentVersion]] = {}
        self._scope = scope  # "engine" | "workspace"
        self._reserved_ids = reserved_ids or set()
        if seed:
            self._seed_data()
        else:
            self._load_directory_agents()

    def _resolve_agents_paths(self) -> List[Path]:
        """Resolve all agents paths in increasing priority order (low -> high)."""
        repo_root = Path(__file__).resolve().parents[2]  # aiPlat-core/
        engine_default = repo_root / "core" / "engine" / "agents"
        from core.utils.paths import get_agents_dir

        workspace_default = Path(get_agents_dir())

        scope = (self._scope or "engine").strip().lower()
        if scope not in {"engine", "workspace"}:
            scope = "engine"

        paths_env = os.environ.get(f"AIPLAT_{scope.upper()}_AGENTS_PATHS")
        if paths_env:
            parts = [p.strip() for p in paths_env.split(os.pathsep) if p.strip()]
            out = [Path(p).expanduser() for p in parts]
            return [p.resolve() for p in out]

        single = os.environ.get(f"AIPLAT_{scope.upper()}_AGENTS_PATH")
        if single:
            return [Path(single).expanduser().resolve()]

        return [engine_default.resolve()] if scope == "engine" else [workspace_default.resolve()]

    def _resolve_agents_base_path(self) -> Path:
        """Primary write target for directory-based agents (highest priority path)."""
        paths = self._resolve_agents_paths()
        return paths[-1] if paths else (Path(__file__).resolve().parents[2] / "agents")

    def _load_directory_agents(self) -> None:
        """Load directory-based agents from filesystem into management plane."""
        from core.harness.utils.model_injection import best_model_for_purpose
        now = datetime.now(timezone.utc)
        # low -> high, high overrides
        for base_dir in self._resolve_agents_paths():
            if not base_dir.exists():
                continue
            for item in base_dir.iterdir():
                try:
                    if not item.is_dir():
                        continue
                    if item.name.startswith(".") or item.name in ["__pycache__"]:
                        continue
                    agent_md = item / "AGENT.md"
                    if not agent_md.exists():
                        continue

                    raw = agent_md.read_text(encoding="utf-8")
                    fm = None
                    if raw.startswith("---"):
                        # naive split
                        parts = raw.split("---", 2)
                        if len(parts) > 1:
                            try:
                                fm = yaml.safe_load(parts[1]) or {}
                            except Exception:
                                fm = {}
                    if not isinstance(fm, dict):
                        fm = {}

                    agent_id = str(fm.get("name") or item.name)
                    display_name = str(fm.get("display_name") or agent_id)
                    description = str(fm.get("description") or "")
                    agent_type = str(fm.get("agent_type") or "react")
                    version = str(fm.get("version") or "1.0.0")
                    status = str(fm.get("status") or AgentStateEnum.READY.value)
                    status = self._normalize_status(status)

                    required_skills = fm.get("required_skills") or fm.get("skills") or []
                    required_tools = fm.get("required_tools") or fm.get("tools") or []
                    if not isinstance(required_skills, list):
                        required_skills = []
                    if not isinstance(required_tools, list):
                        required_tools = []

                    config = fm.get("config") or {}
                    if not isinstance(config, dict):
                        config = {}
                    # Keep ``auto`` unresolved until execute — purpose comes from
                    # skill_model_purpose / loop_type (see resolve_workspace_agent_model_purpose).
                    if not config.get("model"):
                        config["model"] = fm.get("model") or "auto"
                    # Object-contract: top-level AGENT.md eval_profile → config (explicit wins).
                    if "eval_profile" not in config and isinstance(fm.get("eval_profile"), dict):
                        config["eval_profile"] = dict(fm["eval_profile"])

                    category = str(fm.get("category") or "")
                    tags = fm.get("tags") or []
                    if not isinstance(tags, list):
                        tags = []
                    phase = str(fm.get("phase") or "")

                    metadata = dict(fm)
                    metadata.setdefault("filesystem", {})
                    if isinstance(metadata["filesystem"], dict):
                        metadata["filesystem"]["agent_dir"] = str(item)
                        metadata["filesystem"]["agent_md"] = str(agent_md)
                        metadata["filesystem"]["source"] = str(base_dir)

                    enabled_val = fm.get("enabled", True) if isinstance(fm, dict) else True
                    if isinstance(enabled_val, str):
                        enabled_val = enabled_val.lower() in ("1", "true", "yes", "y")

                    self._agents[agent_id] = AgentInfo(
                        id=agent_id,
                        name=display_name,
                        type=agent_type,
                        status=status,
                        config=config,
                        skills=list(required_skills),
                        tools=list(required_tools),
                        mcp_ids=fm.get("mcp_servers", []) if isinstance(fm.get("mcp_servers"), list) else [],
                        workflow_ids=fm.get("workflows", []) if isinstance(fm.get("workflows"), list) else [],
                        agent_ids=fm.get("agent_ids", []) if isinstance(fm.get("agent_ids"), list) else [],
                        memory_config=metadata.get("memory_config") or {"type": "short_term", "recall_count": 5},
                        created_at=now,
                        updated_at=now,
                        version=version,
                        metadata=metadata,
                        enabled=enabled_val,
                        category=category,
                        tags=tags,
                        phase=phase,
                    )
                    # Enrich with provenance and integrity
                    self._enrich_agent_provenance_and_integrity(metadata, agent_dir=item)
                    self._stats.setdefault(agent_id, AgentStats())
                    self._skill_bindings.setdefault(agent_id, [])
                    self._tool_bindings.setdefault(agent_id, [])
                    self._execution_history.setdefault(agent_id, [])
                    self._versions.setdefault(agent_id, [AgentVersion(version=version, status="current", created_at=now, changes="Loaded from filesystem")])
                except Exception:
                    import logging
                    logging.getLogger(__name__).warning(
                        f"Failed to load agent directory {item}: continuing to next agent", exc_info=True
                    )
                    continue

        for agent_id, agent_info in self._agents.items():
            self._bridge_to_registry(agent_info)

    def _normalize_status(self, status: str) -> str:
        """Normalize status to governance lifecycle values."""
        s = (status or "").strip().lower()
        if s in ("draft", "ready", "published", "listed", "deprecated"):
            return s
        # Legacy runtime states → governance statuses
        # Agents that were running/had been started are functionally ready
        if s in ("running", "active", "initializing", "pending", "idle"):
            return "ready"
        if s in ("stopped", "error", "terminated", "paused"):
            return "draft"
        if s in ("enabled",):
            return "ready"  # already enabled = functionally ready for review
        return "draft"

    # ==================== Provenance & Integrity ====================

    def _sha256_file(self, p: Path) -> str:
        h = hashlib.sha256()
        with p.open("rb") as f:
            while True:
                b = f.read(1024 * 1024)
                if not b:
                    break
                h.update(b)
        return h.hexdigest()

    def _read_agent_manifest_json(self, agent_dir: Path) -> Dict[str, Any]:
        p = agent_dir / "AGENT.manifest.json"
        if not p.exists():
            return {}
        try:
            raw = p.read_text(encoding="utf-8")
            data = json.loads(raw or "{}")
            return data if isinstance(data, dict) else {}
        except Exception:
            import logging
            logging.getLogger(__name__).error("Failed to parse manifest %s", p, exc_info=True)
            return {}

    def _compute_agent_bundle_integrity(self, agent_dir: Path) -> Dict[str, Any]:
        entries: List[str] = []
        total_bytes = 0
        file_count = 0
        files_sample: List[str] = []
        try:
            for p in sorted(agent_dir.rglob("*")):
                try:
                    if p.is_dir():
                        continue
                    rel = str(p.relative_to(agent_dir))
                    if rel.startswith("__pycache__/") or rel.endswith(".pyc"):
                        continue
                    if rel.startswith(".revisions/"):
                        continue
                    if rel.startswith(".git/"):
                        continue
                    if rel.startswith("node_modules/"):
                        continue
                    size = int(p.stat().st_size)
                    sha = self._sha256_file(p)
                    entries.append(f"{rel}\t{size}\t{sha}")
                    total_bytes += size
                    file_count += 1
                    if len(files_sample) < 20:
                        files_sample.append(rel)
                except Exception:
                    continue
        except Exception as e:
            logging.debug(str(e), exc_info=True)
        bundle_sha256 = hashlib.sha256(("\n".join(entries)).encode("utf-8")).hexdigest()
        return {
            "bundle_sha256": bundle_sha256,
            "file_count": int(file_count),
            "total_bytes": int(total_bytes),
            "files_sample": files_sample,
        }

    def _enrich_agent_provenance_and_integrity(self, metadata: Dict[str, Any], *, agent_dir: Path) -> None:
        if not isinstance(metadata, dict):
            return
        prov = metadata.get("provenance") if isinstance(metadata.get("provenance"), dict) else {}
        prov.setdefault("source_type", "filesystem")
        prov.setdefault("scope", (self._scope or "engine"))
        prov.setdefault("agent_dir", str(agent_dir))

        manifest = self._read_agent_manifest_json(agent_dir)
        if not manifest and (self._scope or "").strip().lower() != "engine":
            manifest = {"version": "1.0.0"}
            try:
                (agent_dir / "AGENT.manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
            except Exception as e:
                logging.debug(str(e), exc_info=True)
        if manifest:
            prov.setdefault("publisher", manifest.get("publisher"))
            prov.setdefault("source", manifest.get("source"))
            prov.setdefault("version", manifest.get("version"))
            if manifest.get("signature") is not None:
                prov.setdefault("signature", manifest.get("signature"))
            try:
                mpath = agent_dir / "AGENT.manifest.json"
                if mpath.exists():
                    prov.setdefault("manifest_sha256", self._sha256_file(mpath))
            except Exception as e:
                logging.debug(str(e), exc_info=True)
        # Workspace items without external source → mark as locally created
        if (self._scope or "").strip().lower() == "workspace" and not prov.get("source"):
            prov["source"] = "local"
        metadata["provenance"] = prov

        integ = metadata.get("integrity") if isinstance(metadata.get("integrity"), dict) else {}
        try:
            integ.update(self._compute_agent_bundle_integrity(agent_dir))
        except Exception as e:
            logging.debug(str(e), exc_info=True)
        metadata["integrity"] = integ

    def compute_agent_signature_verification(self, agent: "AgentInfo", trusted_keys: Dict[str, str]) -> Dict[str, Any]:
        """compute_agent_signature_verification。

        Args:
            agent: agent 参数。
            trusted_keys: trusted_keys 参数。
        """
        if not isinstance(getattr(agent, "metadata", None), dict):
            return {}
        prov = dict(agent.metadata.get("provenance") or {}) if isinstance(agent.metadata.get("provenance"), dict) else {}
        integ = agent.metadata.get("integrity") if isinstance(agent.metadata, dict) else {}
        sig = prov.get("signature")
        bundle_sha = integ.get("bundle_sha256") if isinstance(integ, dict) else None
        if not sig or not bundle_sha:
            return prov
        prov = dict(prov)
        prov["signature_verified"] = False
        prov["signature_verified_reason"] = ""
        prov["signature_verified_key_id"] = ""
        try:
            from core.harness.infrastructure.crypto.signature import verify_skill_signature
            version = str(getattr(agent, "version", "0.1.0") or "0.1.0")
            r = verify_skill_signature(
                skill_id=str(getattr(agent, "id", "")),
                version=version,
                bundle_sha256=str(bundle_sha),
                signature=str(sig),
                trusted_keys=trusted_keys,
            )
            prov["signature_verified"] = bool(r.get("verified"))
            prov["signature_verified_key_id"] = r.get("key_id") or ""
            prov["signature_verified_reason"] = (r.get("error") or "") if not r.get("verified") else ""
        except Exception as e:
            prov["signature_verified_reason"] = str(e)
        return prov

    # ================================================================

    def _seed_data(self):
        import os as _os
        import yaml as _yaml
        from core.harness.utils.model_injection import best_model_for_purpose

        now = datetime.now(timezone.utc)

        engine_agents_root = _os.path.join(
            _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))),
            "engine", "agents"
        )

        if not _os.path.isdir(engine_agents_root):
            return

        for dirname in sorted(_os.listdir(engine_agents_root)):
            agent_dir = _os.path.join(engine_agents_root, dirname)
            agent_md = _os.path.join(agent_dir, "AGENT.md")
            if not _os.path.isfile(agent_md):
                continue
            try:
                with open(agent_md, "r", encoding="utf-8") as f:
                    raw = f.read()
            except Exception:
                continue

            name = dirname
            display_name = name.replace("_", " ").title()
            agent_type = "react"
            status = "ready"
            config = {}
            skills = []
            tools = []
            category = ""
            tags: list = []
            phase = ""
            fm: dict = {}

            if raw.startswith("---"):
                parts = raw.split("---", 2)
                if len(parts) >= 3:
                    try:
                        fm = _yaml.safe_load(parts[1]) or {}
                        if not isinstance(fm, dict):
                            fm = {}
                        name = str(fm.get("name", dirname))
                        display_name = str(fm.get("display_name", display_name))
                        agent_type = str(fm.get("agent_type", "react"))
                        status = str(fm.get("status", "ready"))
                        config = fm.get("config", {})
                        if not isinstance(config, dict):
                            config = {}
                        if not config.get("model"):
                            config["model"] = fm.get("model") or best_model_for_purpose("chat")
                        skills = fm.get("skills") or fm.get("required_skills") or []
                        skills = skills if isinstance(skills, list) else []
                        tools = fm.get("tools") or fm.get("required_tools") or []
                        tools = tools if isinstance(tools, list) else []
                        category = str(fm.get("category") or "")
                        tags = fm.get("tags") or []
                        tags = tags if isinstance(tags, list) else []
                        phase = str(fm.get("phase") or "")
                    except Exception as e:
                        logging.debug(str(e), exc_info=True)
                        fm = {}

            if name in self._agents:
                continue

            self._agents[name] = AgentInfo(
                id=name, name=display_name, type=agent_type, status=self._normalize_status(status),
                config=config, skills=skills, tools=tools,
                mcp_ids=fm.get("mcp_servers", []) if isinstance(fm.get("mcp_servers"), list) else [],
                workflow_ids=fm.get("workflows", []) if isinstance(fm.get("workflows"), list) else [],
                agent_ids=fm.get("agent_ids", []) if isinstance(fm.get("agent_ids"), list) else [],
                memory_config={"type": "short_term", "recall_count": 5},
                created_at=now, updated_at=now,
                metadata={
                    "version": "1.0.0",
                    "display_name": display_name,
                    "description": str(fm.get("description") or "") if isinstance(fm, dict) else "",
                    "output_artifact": str(fm.get("output_artifact") or "") if isinstance(fm, dict) else "",
                    "input_artifacts": fm.get("input_artifacts")
                    if isinstance(fm.get("input_artifacts"), list)
                    else [],
                    "depends_on": fm.get("depends_on")
                    if isinstance(fm.get("depends_on"), list)
                    else [],
                },
                category=category,
                tags=tags,
                phase=phase,
                enabled=True,
            )
            self._stats[name] = AgentStats(
                total_executions=0, success_count=0, failed_count=0, avg_duration_ms=0.0, success_rate=0.0
            )
            self._skill_bindings[name] = []
            self._tool_bindings[name] = []
            self._execution_history[name] = []
            self._versions[name] = [AgentVersion(version="v1.0.0", status="current", created_at=now, changes="Initial version")]
        
        for agent_id, agent_info in self._agents.items():
            self._bridge_to_registry(agent_info)
    
    @staticmethod
    def _display_name_of(agent: "AgentInfo") -> str:
        meta = agent.metadata if isinstance(getattr(agent, "metadata", None), dict) else {}
        return str(meta.get("display_name") or getattr(agent, "name", "") or "").strip()

    @staticmethod
    def _content_fingerprint(
        skills: Optional[List[str]] = None,
        tools: Optional[List[str]] = None,
        agent_type: str = "",
    ) -> tuple:
        """Identity for equivalent agents: type + sorted skill/tool bindings."""
        sk = tuple(sorted(str(s).strip() for s in (skills or []) if str(s).strip()))
        tl = tuple(sorted(str(t).strip() for t in (tools or []) if str(t).strip()))
        at = str(agent_type or "").strip().lower()
        return (at, sk, tl)

    def find_equivalent(
        self,
        display_name: str,
        skills: Optional[List[str]] = None,
        tools: Optional[List[str]] = None,
        agent_type: str = "",
    ) -> Optional[AgentInfo]:
        """find_equivalent。

        Args:
            display_name: display_name 参数。
            skills: skills 参数。
            tools: tools 参数。
            agent_type: agent_type 参数。
        """
        want_name = (display_name or "").strip()
        if not want_name:
            return None
        want_fp = self._content_fingerprint(skills, tools, agent_type)
        for agent in self._agents.values():
            if self._display_name_of(agent) != want_name:
                continue
            if self._content_fingerprint(agent.skills, agent.tools, agent.type) == want_fp:
                return agent
        return None

    async def dedupe_agents(self) -> Dict[str, Any]:
        """Keep newest agent per (display_name, content fingerprint); delete the rest.

        Chat-create used to mint ``agent_${Date.now()}`` ids for CJK labels, flooding
        ~/.aiplat/agents with near-identical display_name copies.
        """
        groups: Dict[tuple, List[AgentInfo]] = {}
        for agent in self._agents.values():
            key = (
                self._display_name_of(agent),
                self._content_fingerprint(agent.skills, agent.tools, agent.type),
            )
            groups.setdefault(key, []).append(agent)

        removed: List[str] = []
        kept = 0
        for key, items in groups.items():
            if not key[0] or len(items) <= 1:
                kept += len(items) if not key[0] else 1
                continue
            items_sorted = sorted(
                items,
                key=lambda a: (
                    a.updated_at
                    or a.created_at
                    or datetime.min.replace(tzinfo=timezone.utc)
                ),
                reverse=True,
            )
            kept += 1
            for dup in items_sorted[1:]:
                try:
                    if await self.delete_agent(dup.id):
                        removed.append(dup.id)
                except PermissionError:
                    # Protected engine agents stay; skip from removed list.
                    kept += 1
        return {
            "ok": True,
            "kept": kept,
            "removed": removed,
            "removed_count": len(removed),
            "remaining": len(self._agents),
        }

    async def create_agent(
        self,
        name: str,
        agent_type: str,
        config: Dict[str, Any],
        skills: Optional[List[str]] = None,
        tools: Optional[List[str]] = None,
        mcp_ids: Optional[List[str]] = None,
        workflow_ids: Optional[List[str]] = None,
        agent_ids: Optional[List[str]] = None,
        memory_config: Optional[Dict[str, Any]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        *,
        reuse_equivalent: bool = True,
    ) -> AgentInfo:
        """Create a new agent.

        Args:
            name: name 参数。
            agent_type: agent_type 参数。
            config: config 参数。
            skills: skills 参数。
            tools: tools 参数。
            mcp_ids: mcp_ids 参数。
            workflow_ids: workflow_ids 参数。
            agent_ids: agent_ids 参数。
            memory_config: memory_config 参数。
            metadata: metadata 参数。
            reuse_equivalent: reuse_equivalent 参数。
        """
        meta = dict(metadata or {})
        try:
            from core.apps.common.boundary_hints import normalize_raci

            _raci_meta = normalize_raci(meta.get("raci"))
            if _raci_meta:
                meta["raci"] = _raci_meta
            else:
                meta.pop("raci", None)
        except Exception:
            pass  # noqa: soft — RACI advisory metadata
        display_name = str(meta.get("display_name") or name or "").strip() or str(name).strip()
        agent_id = self._slugify_agent_id(str(name or ""), fallback_display=display_name)
        if self._reserved_ids and agent_id in self._reserved_ids:
            raise ValueError(f"Agent id '{agent_id}' is reserved by engine scope and cannot be created in workspace.")
        if reuse_equivalent:
            eq = self.find_equivalent(display_name, skills or [], tools or [], agent_type)
            if eq is not None:
                return eq
        # Same slug → reuse (prevents silent overwrite / duplicate flood from factory retries).
        existing = self._agents.get(agent_id)
        if existing is not None:
            return existing
        # Keep human label in metadata; id stays ASCII slug.
        meta["display_name"] = display_name
        now = datetime.now(timezone.utc)
        
        agent = AgentInfo(
            id=agent_id,
            name=display_name,
            type=agent_type,
            status="ready",  # ready by default — auto-smoke gates verify before execute
            runtime_state=AgentStateEnum.INITIALIZING.value,
            config=config,
            skills=skills or [],
            tools=tools or [],
            mcp_ids=mcp_ids or [],
            workflow_ids=workflow_ids or [],
            agent_ids=agent_ids or [],
            memory_config=memory_config or {"type": "short_term", "recall_count": 5},
            created_at=now,
            updated_at=now,
            metadata=meta
        )
        
        self._agents[agent_id] = agent
        self._stats[agent_id] = AgentStats()
        self._skill_bindings[agent_id] = []
        self._tool_bindings[agent_id] = []
        self._execution_history[agent_id] = []
        self._versions[agent_id] = [
            AgentVersion(version="v1.0.0", status="current", created_at=now, changes="Initial version")
        ]
        
        self._bridge_to_registry(agent)

        # Auto-grant EXECUTE permission for system/admin on newly created workspace agents
        try:
            from core.apps.tools.permission import get_permission_manager, Permission
            pm = get_permission_manager()
            for uid in ("system", "admin"):
                pm.grant_permission(uid, agent_id, Permission.EXECUTE, granted_by="auto_create")
        except Exception as e:
            logging.debug(str(e), exc_info=True)

        # Materialize directory-based agent on filesystem (AGENT.md + skeleton).
        try:
            base_dir = self._resolve_agents_base_path()
            agent_dir = base_dir / agent_id
            agent_dir.mkdir(parents=True, exist_ok=True)
            agent_md_path = agent_dir / "AGENT.md"
            if not agent_md_path.exists():
                manifest = {
                    "name": agent_id,
                    "display_name": display_name,
                    "description": meta.get("description") if isinstance(meta, dict) else "",
                    "agent_type": agent_type,
                    "version": "1.0.0",
                    "status": agent.status,
                    "required_skills": skills or [],
                    "required_tools": tools or [],
                    "mcp_servers": mcp_ids or [],
                    "workflows": workflow_ids or [],
                    "agent_ids": agent_ids or [],
                    "config": config or {},
                    "toolset": (meta.get("toolset") if isinstance(meta, dict) else "workspace_default") or "workspace_default",
                    "loop_type": (agent_type if agent_type == "react" else (meta.get("loop_type") if isinstance(meta, dict) else "react")) or "react",
                    "memory_config": memory_config or {"type": "short_term", "recall_count": 5},
                    "knowledge_bases": meta.get("knowledge_bases") if isinstance(meta, dict) else [],
                    "trigger_conditions": meta.get("trigger_conditions") if isinstance(meta, dict) else [],
                    "permissions": meta.get("permissions") if isinstance(meta, dict) else [],
                }
                # Optional RACI responsibility boundary (create-time; not a runtime gate).
                try:
                    from core.apps.common.boundary_hints import normalize_raci

                    _raci = normalize_raci(meta.get("raci") if isinstance(meta, dict) else None)
                    if _raci:
                        manifest["raci"] = _raci
                except Exception:
                    pass  # noqa: soft — RACI is advisory metadata
                header = yaml.safe_dump(manifest, sort_keys=False, allow_unicode=True).strip()
                body = f"""

# {display_name}

## 目标
说明该 Agent 的职责边界与适用场景。

## 工作流程（SOP）
1. 第一步……
2. 第二步……
3. 第三步……

## 权限与工具
- required_tools：{tools or []}
- required_skills：{skills or []}
- mcp_servers：{mcp_ids or []}
- workflows：{workflow_ids or []}
- agent_ids：{agent_ids or []}
"""
                agent_md_path.write_text(f"---\n{header}\n---\n{body.lstrip()}", encoding="utf-8")

            if isinstance(agent.metadata, dict):
                agent.metadata.setdefault("filesystem", {})
                if isinstance(agent.metadata["filesystem"], dict):
                    agent.metadata["filesystem"]["agent_dir"] = str(agent_dir)
                    agent.metadata["filesystem"]["agent_md"] = str(agent_md_path)
            # Enrich with provenance and integrity
            self._enrich_agent_provenance_and_integrity(agent.metadata, agent_dir=agent_dir)
        except Exception as e:
            logging.debug(str(e), exc_info=True)
        
        _notify_resource_mutated("agent", "created", agent.id)
        return agent

    @staticmethod
    def _slugify_agent_id(name: str, *, fallback_display: str = "") -> str:
        """ASCII agent id: prefer english snake_case; never keep CJK in id."""
        import re
        import hashlib

        raw = str(name or "").strip()
        # Already a good id
        if re.fullmatch(r"[a-z][a-z0-9_]{2,63}", raw.lower().replace("-", "_")):
            return raw.lower().replace("-", "_")
        blob = f"{raw} {fallback_display}"
        # Hint from display (e.g. PPT → ppt_maker) before short ascii leftovers
        if re.search(r"ppt|pptx|演示文稿|幻灯片", blob, flags=re.I):
            return "ppt_maker"
        # Strip to ascii tokens
        lowered = raw.lower().replace("-", "_").replace(" ", "_")
        ascii_only = re.sub(r"[^a-z0-9_]+", "", lowered)
        ascii_only = re.sub(r"_+", "_", ascii_only).strip("_")
        if re.fullmatch(r"[a-z][a-z0-9_]{2,63}", ascii_only or ""):
            return ascii_only[:64]
        digest = hashlib.md5(f"{raw}|{fallback_display}".encode("utf-8")).hexdigest()[:8]
        return f"agent_{digest}"

    def _bridge_to_registry(self, agent_info: AgentInfo) -> None:
        """Bridge: register agent in execution-layer AgentRegistry."""
        try:
            from core.apps.agents import get_agent_registry, create_agent
            from core.harness.interfaces import AgentConfig
            
            registry = get_agent_registry()
            agent_id = agent_info.id
            agent_type = agent_info.type
            
            from core.harness.utils.model_injection import best_model_for_agent_type
            agent_config = AgentConfig(
                name=agent_info.name,
                model=agent_info.config.get("model") or best_model_for_agent_type(agent_info.type),
                temperature=agent_info.config.get("temperature", 0.7),
                max_tokens=agent_info.config.get("max_tokens", 4096),
                timeout=agent_info.config.get("timeout", 30),
                max_retries=agent_info.config.get("max_retries", 3),
                metadata=agent_info.config
            )

            from core.apps.tools.base import get_tool_registry

            tool_reg = get_tool_registry()
            resolved_tools = []
            for tn in (agent_info.tools or []):
                t = tool_reg.get(tn)
                if t:
                    resolved_tools.append(t)

            try:
                agent_instance = create_agent(
                    agent_type=agent_type,
                    config=agent_config,
                    tools=resolved_tools if resolved_tools else None
                )
            except TypeError:
                agent_instance = create_agent(
                    agent_type=agent_type,
                    config=agent_config,
                )
            
            registry.register(agent_id, agent_instance, config=agent_info.config, metadata=agent_info.metadata, tools=agent_info.tools)
        except Exception as e:
            import logging
            logging.getLogger("agent_manager").warning(
                "_bridge_to_registry failed for %s (%s): %s", agent_info.id, agent_info.type, e
            )
    
    async def get_agent(self, agent_id: str) -> Optional[AgentInfo]:
        """Get agent by ID。

        Args:
            agent_id: Agent ID。
        """
        return self._agents.get(agent_id)
    
    async def list_agents(
        self,
        agent_type: Optional[str] = None,
        status: Optional[str] = None,
        category: Optional[str] = None,
        tags: Optional[List[str]] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[AgentInfo]:
        """List agents with filters。

        Args:
            agent_type: agent_type 参数。
            status: status 参数。
            category: category 参数。
            tags: tags 参数。
            limit: 返回条数上限。
            offset: 分页偏移。
        """
        agents = list(self._agents.values())

        if agent_type:
            agents = [a for a in agents if a.type == agent_type]
        if status:
            agents = [a for a in agents if a.status == status]
        if category:
            agents = [a for a in agents if a.category == category]
        if tags:
            agents = [a for a in agents if any(t in a.tags for t in tags)]

        agents.sort(key=lambda a: a.created_at, reverse=True)
        return agents[offset:offset + limit]

    def get_agent_ids(self) -> List[str]:
        """Get all agent ids currently loaded."""
        return list(self._agents.keys())
    
    async def update_agent(
        self,
        agent_id: str,
        name: Optional[str] = None,
        status: Optional[str] = None,
        config: Optional[Dict[str, Any]] = None,
        skills: Optional[List[str]] = None,
        tools: Optional[List[str]] = None,
        mcp_ids: Optional[List[str]] = None,
        workflow_ids: Optional[List[str]] = None,
        agent_ids: Optional[List[str]] = None,
        memory_config: Optional[Dict[str, Any]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Optional[AgentInfo]:
        """Update agent configuration。

        Args:
            agent_id: Agent ID。
            name: name 参数。
            status: status 参数。
            config: config 参数。
            skills: skills 参数。
            tools: tools 参数。
            mcp_ids: mcp_ids 参数。
            workflow_ids: workflow_ids 参数。
            agent_ids: agent_ids 参数。
            memory_config: memory_config 参数。
            metadata: metadata 参数。
        """
        agent = self._agents.get(agent_id)
        if not agent:
            return None
        prev_status = str(getattr(agent, "status", "") or "").strip().lower()

        # Engine agents marked as protected are core capabilities and should not be edited via API.
        if (self._scope or "engine").strip().lower() == "engine":
            if isinstance(getattr(agent, "metadata", None), dict) and agent.metadata.get("protected") is True:
                raise PermissionError("Protected engine agent cannot be edited")
        
        if name:
            agent.name = name
        if status:
            _status_map = {"enabled": "ready", "active": "ready", "ok": "ready", "online": "ready"}
            status = _status_map.get(status, status)
            if status in ("draft", "ready", "running", "stopped", "error", "published", "listed", "deprecated", "disabled"):
                agent.status = status
        if config:
            agent.config.update(config)
        if skills is not None:
            agent.skills = skills
        if tools is not None:
            agent.tools = tools
        if mcp_ids is not None:
            agent.mcp_ids = mcp_ids
        if workflow_ids is not None:
            agent.workflow_ids = workflow_ids
        if agent_ids is not None:
            agent.agent_ids = agent_ids
        if memory_config:
            agent.memory_config.update(memory_config)
        if metadata:
            agent.metadata.update(metadata)
        if not str(getattr(agent, "type", "") or "").strip():
            lt = str((agent.metadata or {}).get("loop_type") or "").strip()
            at = str((agent.metadata or {}).get("agent_type") or "").strip()
            agent.type = at or lt or "react"

        agent.updated_at = datetime.now(timezone.utc)

        # Best-effort: persist updates back to directory-based AGENT.md (keep body unchanged).
        try:
            base_dir = self._resolve_agents_base_path()
            agent_dir = base_dir / agent.id
            agent_dir.mkdir(parents=True, exist_ok=True)
            agent_md_path = agent_dir / "AGENT.md"
            if agent_md_path.exists():
                raw = agent_md_path.read_text(encoding="utf-8")
                fm = None
                body = raw
                if raw.startswith("---"):
                    parts = raw.split("---", 2)
                    if len(parts) >= 3:
                        try:
                            fm = yaml.safe_load(parts[1]) or {}
                        except Exception:
                            fm = {}
                        body = parts[2]
                if not isinstance(fm, dict):
                    fm = {}
                fm.update({
                    "name": agent.id,
                    "display_name": agent.name,
                    "description": str((agent.metadata or {}).get("description") or fm.get("description") or ""),
                    "agent_type": agent.type,
                    "version": agent.version,
                    "status": agent.status,
                    "required_skills": agent.skills or [],
                    "required_tools": agent.tools or [],
                    "mcp_servers": agent.mcp_ids or [],
                    "workflows": agent.workflow_ids or [],
                    "agent_ids": agent.agent_ids or [],
                    "config": agent.config or {},
                    "protected": (agent.metadata or {}).get("protected", fm.get("protected", False)),
                    "category": agent.category or fm.get("category", ""),
                    "tags": agent.tags or fm.get("tags", []),
                    "phase": agent.phase or fm.get("phase", ""),
                    "output_artifact": (agent.metadata or {}).get("output_artifact") or fm.get("output_artifact", ""),
                    "input_artifacts": (
                        (agent.metadata or {}).get("input_artifacts")
                        if isinstance((agent.metadata or {}).get("input_artifacts"), list)
                        else (fm.get("input_artifacts") if isinstance(fm.get("input_artifacts"), list) else [])
                    ),
                    "depends_on": (
                        (agent.metadata or {}).get("depends_on")
                        if isinstance((agent.metadata or {}).get("depends_on"), list)
                        else (fm.get("depends_on") if isinstance(fm.get("depends_on"), list) else [])
                    ),
                    "generate_test_plan": (agent.metadata or {}).get("generate_test_plan", fm.get("generate_test_plan", False)),
                    "test_result_key": (agent.metadata or {}).get("test_result_key") or fm.get("test_result_key") or "test_report",  # default: PipelineStageConfig.test_result_key
                    "uses_file_output": (agent.metadata or {}).get("uses_file_output") or (agent.metadata or {}).get("uses_code_skill") or fm.get("uses_file_output") or fm.get("uses_code_skill", False),
                    "code_target": (agent.metadata or {}).get("code_target") or fm.get("code_target") or "",
                    "prompt_extra": (agent.metadata or {}).get("prompt_extra") or fm.get("prompt_extra") or "",
                    "eval_model": (agent.metadata or {}).get("eval_model") or fm.get("eval_model", ""),
                    "deviation_tolerance": (agent.metadata or {}).get("deviation_tolerance") if (agent.metadata or {}).get("deviation_tolerance") is not None else fm.get("deviation_tolerance", 0.0),
                    "failure_mode_constraints": (agent.metadata or {}).get("failure_mode_constraints") or fm.get("failure_mode_constraints", []),
                    "enable_query_rewrite": (agent.metadata or {}).get("enable_query_rewrite") if "enable_query_rewrite" in (agent.metadata or {}) else fm.get("enable_query_rewrite", False),
                    "failure_strategy": (agent.metadata or {}).get("failure_strategy") or fm.get("failure_strategy") or "fail_pipeline",
                    "fallback_result_key": (agent.metadata or {}).get("fallback_result_key") or fm.get("fallback_result_key", ""),
                    "retry_llm_on_rate_limit": (agent.metadata or {}).get("retry_llm_on_rate_limit", fm.get("retry_llm_on_rate_limit", True)),
                    "max_consecutive_llm_failures": (agent.metadata or {}).get("max_consecutive_llm_failures") or fm.get("max_consecutive_llm_failures", 3),
                    "trigger_conditions": (agent.metadata or {}).get("trigger_conditions") or fm.get("trigger_conditions", []),
                    "permissions": (
                        (agent.metadata or {}).get("permissions")
                        if isinstance((agent.metadata or {}).get("permissions"), list)
                        else (fm.get("permissions") if isinstance(fm.get("permissions"), list) else ["llm:generate"])
                    ),
                    "auto_hitl": (agent.metadata or {}).get("auto_hitl", fm.get("auto_hitl", False)),
                    "phase_description": (agent.metadata or {}).get("phase_description") or fm.get("phase_description", ""),
                    "hitl_after_execute": (agent.metadata or {}).get("hitl_after_execute", fm.get("hitl_after_execute", False)),
                    "hitl_after_phase": (agent.metadata or {}).get("hitl_after_phase") or fm.get("hitl_after_phase", ""),
                    "loop_type": (agent.metadata or {}).get("loop_type") or fm.get("loop_type") or "react",
                    "toolset": (agent.metadata or {}).get("toolset") or fm.get("toolset", "workspace_default"),
                    "preferred_language": (
                        (agent.metadata or {}).get("preferred_language")
                        or fm.get("preferred_language")
                        or (agent.config or {}).get("preferred_language")
                        or ""
                    ),
                    "skill_model_purpose": (
                        (agent.metadata or {}).get("skill_model_purpose")
                        or fm.get("skill_model_purpose")
                        or ""
                    ),
                    "memory_config": agent.memory_config or fm.get("memory_config", {"type": "short_term", "recall_count": 5}),
                    "knowledge_bases": (agent.metadata or {}).get("knowledge_bases") or fm.get("knowledge_bases", []),
                })
                try:
                    from core.apps.common.boundary_hints import normalize_raci

                    _raci_u = normalize_raci((agent.metadata or {}).get("raci"))
                    if _raci_u:
                        fm["raci"] = _raci_u
                    else:
                        fm.pop("raci", None)
                except Exception:
                    pass  # noqa: soft — RACI advisory
                # Drop empty skill_model_purpose so YAML stays clean
                if not fm.get("skill_model_purpose"):
                    fm.pop("skill_model_purpose", None)
                # Prefer required_* ; drop legacy keys so audit won't keep warning.
                fm.pop("tools", None)
                fm.pop("skills", None)
                if str(fm.get("status") or "") in ("enabled", "active", "ok", "online"):
                    fm["status"] = "ready"
                header = yaml.safe_dump(fm, sort_keys=False, allow_unicode=True).strip()
                agent_md_path.write_text(f"---\n{header}\n---\n{body.lstrip()}", encoding="utf-8")
        except Exception as e:
            logging.debug(str(e), exc_info=True)

        if str(getattr(agent, "status", "") or "").strip().lower() == "listed" and prev_status != "listed":
            try:
                from core.api.core_facade import enqueue_listed_agent_eval

                enqueue_listed_agent_eval(agent.id)
            except Exception:
                logging.debug("enqueue listed agent eval skipped id=%s", agent.id, exc_info=True)
        
        _notify_resource_mutated("agent", "updated", agent.id)
        return agent

    # ==================== SOP (AGENT.md body section) ====================

    def _read_agent_md(self, agent_id: str) -> Optional[Dict[str, Any]]:
        """Best-effort read AGENT.md and split into frontmatter/body."""
        agent = self._agents.get(agent_id)
        if not agent or not isinstance(getattr(agent, "metadata", None), dict):
            return None
        fs = (agent.metadata or {}).get("filesystem") if isinstance(agent.metadata, dict) else None
        agent_md = None
        if isinstance(fs, dict):
            agent_md = fs.get("agent_md")
        if not agent_md:
            # fallback to expected path
            try:
                base_dir = self._resolve_agents_base_path()
                agent_md = str((base_dir / agent.id / "AGENT.md"))
            except Exception:
                agent_md = None
        if not agent_md:
            return None
        try:
            from pathlib import Path
            p = Path(agent_md)
            if not p.exists():
                return None
            raw = p.read_text(encoding="utf-8")
            fm = {}
            body = raw
            if raw.startswith("---"):
                parts = raw.split("---", 2)
                if len(parts) >= 3:
                    try:
                        fm = yaml.safe_load(parts[1]) or {}
                    except Exception:
                        fm = {}
                    body = parts[2]
            if not isinstance(fm, dict):
                fm = {}
            return {"path": str(p), "raw": raw, "frontmatter": fm, "body": body}
        except Exception:
            return None

    @staticmethod
    def _extract_sop_from_body(body: str) -> str:
        """Return the full AGENT.md markdown body (after frontmatter).

        Edit/audit/one-click-fix must see 角色/成功标准/交接附录, not only the
        ``## SOP`` slice. Slicing until the next ``##`` dropped 审核附录
        (inner ``## 目标``) so save+re-audit resurrected sop_missing_goal.
        """
        return str(body or "").strip("\n").strip()

    @staticmethod
    def _replace_sop_in_body(body: str, sop_markdown: str) -> str:
        """Replace the entire markdown body after frontmatter."""
        return (sop_markdown or "").strip("\n").rstrip() + "\n"

    async def get_agent_sop(self, agent_id: str) -> Optional[Dict[str, Any]]:
        """Get SOP markdown for agent (workspace-friendly).

        Args:
            agent_id: Agent ID。
        """
        info = self._read_agent_md(agent_id)
        if not info:
            return None
        sop = self._extract_sop_from_body(str(info.get("body") or ""))
        return {"agent_id": agent_id, "agent_md": info.get("path"), "sop": sop}

    async def update_agent_sop(self, agent_id: str, sop_markdown: str) -> bool:
        """Update SOP section in AGENT.md (best-effort).

        Args:
            agent_id: Agent ID。
            sop_markdown: sop_markdown 参数。
        """
        agent = self._agents.get(agent_id)
        if not agent:
            return False
        info = self._read_agent_md(agent_id)
        if not info:
            return False
        body = info.get("body") or ""
        try:
            from core.management.asset_audit import _collapse_audit_appendices

            sop_markdown = _collapse_audit_appendices(sop_markdown)
        except Exception:
            pass  # noqa: cleanup-best-effort
        new_body = self._replace_sop_in_body(str(body), sop_markdown)
        try:
            p = Path(info["path"])
            fm = info.get("frontmatter") or {}
            fm_text = yaml.safe_dump(fm, sort_keys=False, allow_unicode=True).rstrip("\n")
            p.write_text(f"---\n{fm_text}\n---\n{new_body}", encoding="utf-8")
            return True
        except Exception:
            return False

    async def get_agent_execution_help(self, agent_id: str) -> Optional[Dict[str, Any]]:
        """Get execution input help/examples/schema for an agent.

        Args:
            agent_id: Agent ID。
        """
        from core.management.execution_examples import (
            build_agent_task_examples,
            build_examples_from_input_schema,
            examples_are_generic,
            sanitize_execution_examples,
        )

        agent = self._agents.get(agent_id)
        if not agent:
            return None
        info = self._read_agent_md(agent_id)
        fm = (info or {}).get("frontmatter") if isinstance(info, dict) else {}
        if not isinstance(fm, dict):
            fm = {}

        help_md = fm.get("execution_help")
        examples = fm.get("execution_examples")
        schema = fm.get("execution_input_schema")

        if not help_md and isinstance(getattr(agent, "metadata", None), dict):
            help_md = agent.metadata.get("execution_help")
        if not examples and isinstance(getattr(agent, "metadata", None), dict):
            examples = agent.metadata.get("execution_examples")
        if not schema and isinstance(getattr(agent, "metadata", None), dict):
            schema = agent.metadata.get("execution_input_schema")

        norm_examples: list[dict] = []
        if isinstance(examples, list):
            for e in examples:
                if isinstance(e, dict) and e.get("title") and e.get("content") is not None:
                    norm_examples.append({"title": str(e["title"]), "content": str(e["content"])})

        skill_ids = list(getattr(agent, "skills", []) or [])
        # Prefer required_skills from frontmatter when skills list is thin (e.g. only chitchat).
        req_skills = fm.get("required_skills") if isinstance(fm.get("required_skills"), list) else []
        for s in req_skills:
            sid = str(s).strip()
            if sid and sid not in skill_ids:
                skill_ids.append(sid)
        tool_ids = list(getattr(agent, "tools", []) or [])
        display = str(
            (agent.metadata or {}).get("display_name")
            or getattr(agent, "name", None)
            or agent_id
        )
        desc = str((agent.metadata or {}).get("description") or "")

        effective_schema = schema if isinstance(schema, dict) and schema else None
        if effective_schema:
            norm_examples = sanitize_execution_examples(
                norm_examples, effective_schema, skill_hint=f"{agent_id} {display}",
            )
        if (not norm_examples or examples_are_generic(norm_examples, effective_schema)) and effective_schema:
            norm_examples = build_examples_from_input_schema(
                effective_schema, skill_id=agent_id, skill_name=display
            )
        if not norm_examples or examples_are_generic(norm_examples, effective_schema):
            norm_examples = build_agent_task_examples(
                display_name=display,
                description=desc,
                skill_ids=skill_ids,
                tool_ids=tool_ids,
            )

        default_input = str(norm_examples[0]["content"]) if norm_examples else ""

        has_file_ops = "file_operations" in tool_ids
        has_browser = "browser" in skill_ids or any("browser" in str(s) for s in skill_ids)
        category = (agent.metadata or {}).get("category", "")

        if isinstance(help_md, str) and help_md.strip():
            return {
                "agent_id": agent_id,
                "help_markdown": help_md.strip(),
                "examples": norm_examples,
                "input_schema": effective_schema,
                "default_input": default_input,
            }

        help_parts = [
            "### 如何填写输入\n"
            "- 你可以输入 **文本** 或 **JSON**。\n"
            "- 如果输入不是合法 JSON，系统会自动封装为：`{\"message\": \"...\"}`。\n"
            "- 请优先点右侧「填入」使用系统/已保存的测试用例（按技能角色写的冒烟）。\n"
            "- 「✨ LLM 生成」是可选草稿：生成后请先核对测试用例正文再点「填入」；"
            "「生成并保存」会覆盖 AGENT.md 里的用例，编码/脚手架 Agent 请慎用。\n",
        ]
        field_lines = ["\n### 推荐输入字段\n", "- `message`：任务描述（最通用）\n"]
        if has_file_ops:
            field_lines.append("- `directory`：仅当确实要落盘时填写（绝对路径，须在白名单内）\n")
        if has_browser:
            field_lines.append("- `url`：要操作的页面地址\n")
        if category:
            field_lines.append(f"- `category`：任务分类（当前 agent 类别: {category}）\n")
        if skill_ids:
            field_lines.append(
                f"- 已绑定技能：`{', '.join(str(s) for s in skill_ids[:8])}`\n"
            )
        help_parts.extend(field_lines)

        skill_l = {str(s).strip().lower().replace("-", "_") for s in skill_ids}
        if "code_generation" in skill_l:
            help_parts.append(
                "\n### 编码/脚手架单独测\n"
                "- 单独测切片：成功标准是 `## FILE:` 是否交齐，不是本机 `npm run dev`。\n"
                "- 可启动脚手架：`## FILE:` 交齐后由 Harness 写入 "
                "`$AIPLAT_HOME/run_workspaces/{run_id}/`（须在 "
                "`AIPLAT_FILE_OPERATIONS_ALLOWED_ROOTS` 内），再用该目录启动 uvicorn / npm。\n"
                "- 请直接调用 `code_generation` 交付；不要把「先澄清」写进冒烟，"
                "也不要让模型用 `file_operations` 往仓库根落盘。\n"
                "- 脚手架只测可启动空壳（禁止业务 CRUD）；业务页/API 切片用 frontend_engineer / backend_developer 的用例。\n"
            )

        if has_file_ops:
            help_parts.append(
                "\n### 文件/目录操作说明\n"
                "- 已绑定 `file_operations`：需要写到磁盘时才用，且路径必须在 "
                "`AIPLAT_FILE_OPERATIONS_ALLOWED_ROOTS` 白名单内。\n"
                "- 未配置白名单或未填 `directory` 时，以执行结果中的 `## FILE:` 正文为准即可。\n"
            )

        return {
            "agent_id": agent_id,
            "help_markdown": "".join(help_parts),
            "examples": norm_examples,
            "input_schema": effective_schema,
            "default_input": default_input,
        }

    def persist_execution_examples(
        self,
        agent_id: str,
        examples: List[Dict[str, Any]],
    ) -> bool:
        """Write execution_examples into AGENT.md frontmatter (best-effort).

        Args:
            agent_id: Agent ID。
            examples: examples 参数。
        """
        agent = self._agents.get(agent_id)
        if not agent:
            return False
        cleaned: List[Dict[str, str]] = []
        for e in examples or []:
            if not isinstance(e, dict):
                continue
            title = str(e.get("title") or "").strip()
            content = e.get("content")
            if content is None:
                continue
            if isinstance(content, (dict, list)):
                content = json.dumps(content, ensure_ascii=False, indent=2)
            else:
                content = str(content).strip()
            if title and content:
                cleaned.append({"title": title[:80], "content": content[:8000]})
        info = self._read_agent_md(agent_id)
        if not info:
            return False
        try:
            p = Path(info["path"])
            fm = info.get("frontmatter") or {}
            if not isinstance(fm, dict):
                fm = {}
            schema = fm.get("execution_input_schema")
            if not isinstance(schema, dict) or not schema:
                schema = agent.metadata.get("execution_input_schema") if isinstance(agent.metadata, dict) else None
            if isinstance(schema, dict) and schema:
                from core.management.execution_examples import sanitize_execution_examples
                cleaned = sanitize_execution_examples(cleaned, schema, skill_hint=str(agent_id))
            if not cleaned:
                return False
            fm["execution_examples"] = cleaned
            body = info.get("body") or ""
            fm_text = yaml.safe_dump(fm, sort_keys=False, allow_unicode=True).rstrip("\n")
            p.write_text(f"---\n{fm_text}\n---\n{body}", encoding="utf-8")
            if not isinstance(agent.metadata, dict):
                agent.metadata = {}
            agent.metadata["execution_examples"] = cleaned
            return True
        except Exception as e:
            logging.warning("persist agent execution examples failed: %s", e, exc_info=True)
            return False

    async def delete_agent(self, agent_id: str) -> bool:
        """Delete agent。

        Args:
            agent_id: Agent ID。
        """
        if agent_id not in self._agents:
            return False

        agent = self._agents.get(agent_id)
        if (self._scope or "engine").strip().lower() == "engine":
            if isinstance(getattr(agent, "metadata", None), dict) and agent.metadata.get("protected") is True:
                raise PermissionError("Protected engine agent cannot be deleted")
        
        del self._agents[agent_id]
        del self._stats[agent_id]
        del self._skill_bindings[agent_id]
        del self._tool_bindings[agent_id]
        del self._execution_history[agent_id]

        # filesystem cleanup: remove agent directory from disk
        try:
            import shutil
            base_dir = self._resolve_agents_base_path()
            agent_dir = base_dir / agent_id
            if agent_dir.exists():
                shutil.rmtree(str(agent_dir), ignore_errors=True)
        except Exception as e:
            logging.debug(str(e), exc_info=True)

        _notify_resource_mutated("agent", "deleted", agent_id)
        return True
    
    async def toggle_enabled(self, agent_id: str) -> Optional[bool]:
        """toggle_enabled。

        Args:
            agent_id: Agent ID。
        """
        agent = self._agents.get(agent_id)
        if not agent:
            return None
        agent.enabled = not agent.enabled
        agent.updated_at = datetime.now(timezone.utc)
        return agent.enabled
    
    async def start_agent(self, agent_id: str) -> bool:
        """Start agent。

        Args:
            agent_id: Agent ID。
        """
        agent = self._agents.get(agent_id)
        if not agent:
            return False
        agent.runtime_state = AgentStateEnum.RUNNING.value
        agent.updated_at = datetime.now(timezone.utc)
        return True
    
    async def stop_agent(self, agent_id: str) -> bool:
        """Stop agent。

        Args:
            agent_id: Agent ID。
        """
        agent = self._agents.get(agent_id)
        if not agent:
            return False
        agent.runtime_state = AgentStateEnum.STOPPED.value
        agent.updated_at = datetime.now(timezone.utc)
        return True
    
    async def bind_skills(self, agent_id: str, skill_ids: List[str]) -> bool:
        """Bind skills to agent。

        Args:
            agent_id: Agent ID。
            skill_ids: skill_ids 参数。
        """
        agent = self._agents.get(agent_id)
        if not agent:
            return False
        
        # Add new skills
        for skill_id in skill_ids:
            if skill_id not in agent.skills:
                agent.skills.append(skill_id)
                self._skill_bindings[agent_id].append(SkillBinding(
                    skill_id=skill_id,
                    skill_name=f"skill-{skill_id}",
                    skill_type="unknown"
                ))
        
        agent.updated_at = datetime.now(timezone.utc)
        return True
    
    async def unbind_skill(self, agent_id: str, skill_id: str) -> bool:
        """Unbind skill from agent。

        Args:
            agent_id: Agent ID。
            skill_id: Skill ID。
        """
        agent = self._agents.get(agent_id)
        if not agent:
            return False
        
        if skill_id in agent.skills:
            agent.skills.remove(skill_id)
            self._skill_bindings[agent_id] = [
                b for b in self._skill_bindings[agent_id] if b.skill_id != skill_id
            ]
            agent.updated_at = datetime.now(timezone.utc)
        
        return True
    
    async def get_skill_bindings(self, agent_id: str) -> List[SkillBinding]:
        """Get skill bindings for agent。

        Args:
            agent_id: Agent ID。
        """
        return self._skill_bindings.get(agent_id, [])
    
    async def bind_tools(self, agent_id: str, tool_ids: List[str]) -> bool:
        """Bind tools to agent。

        Args:
            agent_id: Agent ID。
            tool_ids: tool_ids 参数。
        """
        agent = self._agents.get(agent_id)
        if not agent:
            return False
        
        # Add new tools
        for tool_id in tool_ids:
            if tool_id not in agent.tools:
                agent.tools.append(tool_id)
                self._tool_bindings[agent_id].append(ToolBinding(
                    tool_id=tool_id,
                    tool_name=f"tool-{tool_id}",
                    tool_type="unknown"
                ))
        
        agent.updated_at = datetime.now(timezone.utc)
        return True
    
    async def unbind_tool(self, agent_id: str, tool_id: str) -> bool:
        """Unbind tool from agent。

        Args:
            agent_id: Agent ID。
            tool_id: tool 标识。
        """
        agent = self._agents.get(agent_id)
        if not agent:
            return False
        
        if tool_id in agent.tools:
            agent.tools.remove(tool_id)
            self._tool_bindings[agent_id] = [
                b for b in self._tool_bindings[agent_id] if b.tool_id != tool_id
            ]
            agent.updated_at = datetime.now(timezone.utc)
        
        return True
    
    async def get_tool_bindings(self, agent_id: str) -> List[ToolBinding]:
        """Get tool bindings for agent。

        Args:
            agent_id: Agent ID。
        """
        return self._tool_bindings.get(agent_id, [])
    
    async def get_stats(self, agent_id: str) -> Optional[AgentStats]:
        """Get agent statistics。

        Args:
            agent_id: Agent ID。
        """
        return self._stats.get(agent_id)
    
    async def record_execution(
        self,
        agent_id: str,
        execution_id: str,
        status: str,
        duration_ms: float,
        input_data: Any,
        output_data: Optional[Any] = None,
        error: Optional[str] = None
    ) -> bool:
        """Record execution history。

        Args:
            agent_id: Agent ID。
            execution_id: execution 标识。
            status: status 参数。
            duration_ms: duration_ms 参数。
            input_data: input_data 参数。
            output_data: output_data 参数。
            error: error 参数。
        """
        if agent_id not in self._agents:
            return False
        
        self._execution_history[agent_id].append({
            "id": execution_id,
            "status": status,
            "duration_ms": duration_ms,
            "input": input_data,
            "output": output_data,
            "error": error,
            "timestamp": datetime.now(timezone.utc).isoformat()
        })
        
        # Update stats
        stats = self._stats[agent_id]
        stats.total_executions += 1
        if status == "completed":
            stats.success_count += 1
        else:
            stats.failed_count += 1
        stats.success_rate = stats.success_count / stats.total_executions
        
        return True
    
    async def get_execution_history(
        self,
        agent_id: str,
        limit: int = 100,
        offset: int = 0
    ) -> List[Dict]:
        """Get execution history。

        Args:
            agent_id: Agent ID。
            limit: 返回条数上限。
            offset: 分页偏移。
        """
        history = self._execution_history.get(agent_id, [])
        return history[offset:offset + limit]
    
    def get_agent_count(self) -> Dict[str, int]:
        """Get agent count by status"""
        counts = {"total": len(self._agents), "running": 0, "stopped": 0, "error": 0, "pending": 0}
        for agent in self._agents.values():
            if agent.status in counts:
                counts[agent.status] += 1
        return counts

    async def get_versions(self, agent_id: str) -> List[AgentVersion]:
        """Get agent versions。

        Args:
            agent_id: Agent ID。
        """
        return self._versions.get(agent_id, [])

    async def create_version(self, agent_id: str, changes: str) -> Optional[AgentVersion]:
        """Create new version。

        Args:
            agent_id: Agent ID。
            changes: changes 参数。
        """
        agent = self._agents.get(agent_id)
        if not agent:
            return None

        current_version = agent.version
        try:
            major, minor, patch = map(int, current_version.replace("v", "").split("."))
        except (ValueError, AttributeError):
            major, minor, patch = 1, 0, 0

        new_version = f"v{major}.{minor}.{patch + 1}"

        for v in self._versions[agent_id]:
            if v.status == "current":
                v.status = "historical"

        version = AgentVersion(
            version=new_version,
            status="current",
            created_at=datetime.now(timezone.utc),
            changes=changes
        )

        self._versions[agent_id].append(version)
        agent.version = new_version
        agent.updated_at = datetime.now(timezone.utc)

        return version

    async def rollback_version(self, agent_id: str, version: str) -> bool:
        """Rollback to specific version。

        Args:
            agent_id: Agent ID。
            version: version 参数。
        """
        agent = self._agents.get(agent_id)
        if not agent:
            return False

        versions = self._versions.get(agent_id, [])
        target = None
        for v in versions:
            if v.version == version:
                target = v
                break

        if not target:
            return False

        for v in versions:
            v.status = "historical" if v.version != version else "current"

        agent.version = version
        agent.updated_at = datetime.now(timezone.utc)

    # ── Installer methods (workspace scope only) ────────────────────────

    async def installer_install(self, *, source_type: str, url: Optional[str] = None,
                                ref: Optional[str] = None, path: Optional[str] = None,
                                agent_id: Optional[str] = None, subdir: Optional[str] = None,
                                auto_detect_subdir: bool = True, allow_overwrite: bool = False,
                                metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """installer_install。

        Args:
            source_type: source_type 参数。
            url: url 参数。
            ref: ref 参数。
            path: 路径。
            agent_id: Agent ID。
            subdir: subdir 参数。
            auto_detect_subdir: auto_detect_subdir 参数。
            allow_overwrite: allow_overwrite 参数。
            metadata: metadata 参数。
        """
        scope = (self._scope or "engine").strip().lower()
        if scope != "workspace":
            raise PermissionError("installer_install_only_allowed_in_workspace_scope")
        from core.management.asset_installer import AgentInstaller
        base = self._resolve_agents_base_path()
        base.mkdir(parents=True, exist_ok=True)
        inst = AgentInstaller(target_base_dir=base)
        st = str(source_type or "").strip().lower()
        if st == "git":
            res = inst.install_from_git(url=str(url or ""), ref=str(ref or ""),
                asset_id=agent_id, subdir=subdir, auto_detect_subdir=bool(auto_detect_subdir),
                allow_overwrite=bool(allow_overwrite), metadata=metadata)
        elif st == "path":
            res = inst.install_from_path(path=str(path or ""), asset_id=agent_id,
                subdir=subdir, auto_detect_subdir=bool(auto_detect_subdir),
                allow_overwrite=bool(allow_overwrite), metadata=metadata)
        elif st == "zip":
            res = inst.install_from_zip(zip_path=str(path or ""), asset_id=agent_id,
                subdir=subdir, auto_detect_subdir=bool(auto_detect_subdir),
                allow_overwrite=bool(allow_overwrite), metadata=metadata)
        else:
            raise ValueError("invalid_source_type")
        self._load_directory_agents()
        failed = bool(getattr(res, "import_failed", False))
        return {
            "installed": res.installed,
            "skipped": res.skipped,
            "base": str(base),
            "assets": list(getattr(res, "assets", None) or []),
            "warnings": list(getattr(res, "warnings", None) or []),
            "import_failed": failed,
            "status": "import_failed" if failed else "ok",
        }

    async def installer_plan(self, *, source_type: str, url: Optional[str] = None,
                             ref: Optional[str] = None, path: Optional[str] = None,
                             agent_id: Optional[str] = None, subdir: Optional[str] = None,
                             auto_detect_subdir: bool = True,
                             metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """installer_plan。

        Args:
            source_type: source_type 参数。
            url: url 参数。
            ref: ref 参数。
            path: 路径。
            agent_id: Agent ID。
            subdir: subdir 参数。
            auto_detect_subdir: auto_detect_subdir 参数。
            metadata: metadata 参数。
        """
        scope = (self._scope or "engine").strip().lower()
        if scope != "workspace":
            raise PermissionError("installer_plan_only_allowed_in_workspace_scope")
        from core.management.asset_installer import AgentInstaller
        base = self._resolve_agents_base_path()
        inst = AgentInstaller(target_base_dir=base)
        st = str(source_type or "").strip().lower()
        if st == "git":
            plan = inst.plan_from_git(url=str(url or ""), ref=str(ref or ""),
                asset_id=agent_id, subdir=subdir, auto_detect_subdir=bool(auto_detect_subdir),
                metadata=metadata)
        elif st == "path":
            plan = inst.plan_from_path(path=str(path or ""), asset_id=agent_id,
                subdir=subdir, auto_detect_subdir=bool(auto_detect_subdir), metadata=metadata)
        elif st == "zip":
            plan = inst.plan_from_zip(zip_path=str(path or ""), asset_id=agent_id,
                subdir=subdir, auto_detect_subdir=bool(auto_detect_subdir), metadata=metadata)
        else:
            raise ValueError("invalid_source_type")
        return {"source": plan.source, "detected_subdir": plan.detected_subdir,
                "agents": plan.assets, "warnings": plan.warnings,
                "claude_plugin": plan.claude_plugin}

    async def installer_resolve_head(self, *, url: str) -> Dict[str, Any]:
        """installer_resolve_head。

        Args:
            url: url 参数。
        """
        from core.management.asset_installer import resolve_remote_head_sha
        return {"url": url, "sha": resolve_remote_head_sha(url)}

        return True
