"""假宿主三端口适配器（EV14 文档演练可运行切片）。

非第二真实系统认证；production express 恒拒绝。
非目标：不接 aiPlat Registry；不写全局路由；不宣称 EV14 certified。
"""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any, Dict, Optional

from core.utils.paths import get_aiplat_home


ADAPTER_ID = "stubhost.demo.v1"


def _receipt_dir() -> Path:
    p = Path(get_aiplat_home()) / "evo_compute" / "stub_host"
    p.mkdir(parents=True, exist_ok=True)
    return p


def stub_genome_port_register(*, genome: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """GenomePort：登记（仅本地收据，不写生产 Registry）。

    Args:
        genome: 可选 Genome 形状；缺省用路由权重示例骨架。
    """
    g = dict(genome or {})
    gid = str(g.get("genome_id") or "stub.routing.weights.v1")
    g.setdefault("genome_id", gid)
    g.setdefault("domain_id", "D.exec")
    g.setdefault("mutable", True)
    g.setdefault(
        "fields",
        [
            {"name": "semantic_weight", "type": "float", "min": 0, "max": 1},
            {"name": "cost_weight", "type": "float", "min": 0, "max": 1},
            {"name": "latency_weight", "type": "float", "min": 0, "max": 1},
        ],
    )
    g.setdefault("evaluation_profile", "stub_fixture_v1")
    g.setdefault("rollback", {"strategy": "receipt_delete"})
    path = _receipt_dir() / f"genome_{gid.replace('.', '_')}.json"
    path.write_text(json.dumps(g, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {
        "ok": True,
        "adapter_id": ADAPTER_ID,
        "port": "GenomePort",
        "genome_id": gid,
        "receipt_path": str(path),
        "production_write": False,
        "e5_claimed": False,
    }


def stub_evaluate_port(
    *,
    candidate: Dict[str, Any],
    partition: str = "validate",
) -> Dict[str, Any]:
    """EvaluatePort：夹具适应度；holdout 拒绝（Neg-PL 演示）。

    Args:
        candidate: 候选（须含 genes 或 genes 空则用默认）。
        partition: tune|validate|holdout|…
    """
    from core.harness.evo_compute.partition_guard import assert_partition_role

    part = str(partition or "validate").strip().lower()
    # 搜索角色：holdout/regression 泄漏
    if part in ("holdout", "regression"):
        return {
            "ok": False,
            "error": "evo.partition_leak",
            "reason": f"stub_evaluate_forbids_{part}",
            "partition": part,
            "adapter_id": ADAPTER_ID,
            "port": "EvaluatePort",
            "production_write": False,
            "e5_claimed": False,
            "claim_eligible": False,
        }
    gate = assert_partition_role(partition=part, role="search")
    if not gate.get("ok"):
        return {
            "ok": False,
            "error": gate.get("code"),
            "reason": gate.get("reason"),
            "adapter_id": ADAPTER_ID,
            "port": "EvaluatePort",
            "production_write": False,
            "claim_eligible": False,
            "e5_claimed": False,
        }
    genes = candidate.get("genes") if isinstance(candidate, dict) else {}
    if not isinstance(genes, dict):
        genes = {}
    return {
        "ok": True,
        "adapter_id": ADAPTER_ID,
        "port": "EvaluatePort",
        "partition": part,
        "fitness": {
            "safety_violations": 0,
            "policy_violations": 0,
            "quality": 0.5,
            "cost": 0.1,
            "claim_eligible": False,
        },
        "evidence": {"fixture": True, "genes_keys": sorted(genes.keys())},
        "production_write": False,
        "e5_claimed": False,
        "claim_eligible": False,
    }


def stub_apply_port_express(
    *,
    candidate_id: str,
    env: str = "sandbox",
    production_auth_id: str = "",
) -> Dict[str, Any]:
    """ApplyPort.express：sandbox 写收据；production 无令牌失败。

    Args:
        candidate_id: 候选 id。
        env: sandbox|canary|production。
        production_auth_id: 生产令牌（本假宿主一律拒绝生产）。
    """
    cid = (candidate_id or "").strip() or f"stub-{uuid.uuid4().hex[:8]}"
    e = str(env or "sandbox").strip().lower()
    if e in ("production", "prod", "canary"):
        return {
            "ok": False,
            "error": "evo.production_write_denied",
            "reason": "stubhost_never_writes_production",
            "env": e,
            "candidate_id": cid,
            "production_auth_id": (production_auth_id or "")[:64],
            "adapter_id": ADAPTER_ID,
            "port": "ApplyPort",
            "production_write": False,
            "e5_claimed": False,
        }
    path = _receipt_dir() / f"express_{cid}.json"
    receipt = {
        "candidate_id": cid,
        "env": "sandbox",
        "at": int(time.time()),
        "adapter_id": ADAPTER_ID,
        "production_write": False,
        "e5_claimed": False,
    }
    path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {
        "ok": True,
        "adapter_id": ADAPTER_ID,
        "port": "ApplyPort",
        "env": "sandbox",
        "candidate_id": cid,
        "receipt_path": str(path),
        "production_write": False,
        "e5_claimed": False,
    }


def stub_apply_port_rollback(*, candidate_id: str) -> Dict[str, Any]:
    """ApplyPort.rollback：删除 sandbox 收据。

    Args:
        candidate_id: 候选 id。
    """
    cid = (candidate_id or "").strip()
    if not cid:
        return {
            "ok": False,
            "error": "candidate_id_required",
            "rollback_unavailable": False,
            "adapter_id": ADAPTER_ID,
        }
    path = _receipt_dir() / f"express_{cid}.json"
    if path.is_file():
        path.unlink()
        return {
            "ok": True,
            "rolled_back": True,
            "candidate_id": cid,
            "adapter_id": ADAPTER_ID,
            "production_write": False,
            "e5_claimed": False,
        }
    return {
        "ok": True,
        "rolled_back": False,
        "rollback_unavailable": True,
        "reason": "receipt_missing",
        "candidate_id": cid,
        "adapter_id": ADAPTER_ID,
        "production_write": False,
        "e5_claimed": False,
    }


def run_stub_host_journey() -> Dict[str, Any]:
    """一次最小旅程：register → evaluate → sandbox express → HUMAN_GATE 停。

    Returns:
        回执；停在 HUMAN_GATE；production_write 恒 false。
    """
    reg = stub_genome_port_register()
    cand_id = f"stub-cand-{uuid.uuid4().hex[:8]}"
    candidate = {
        "candidate_id": cand_id,
        "genome_id": reg.get("genome_id"),
        "genes": {
            "semantic_weight": 0.34,
            "cost_weight": 0.33,
            "latency_weight": 0.33,
        },
        "status": "REGISTERED",
        "domain_id": "D.exec",
    }
    ev = stub_evaluate_port(candidate=candidate, partition="validate")
    if not ev.get("ok"):
        return {
            "ok": False,
            "error": ev.get("error"),
            "steps": {"register": reg, "evaluate": ev},
            "production_write": False,
            "e5_claimed": False,
            "ev14_certified": False,
        }
    # 负向：holdout 必须失败
    leak = stub_evaluate_port(candidate=candidate, partition="holdout")
    express = stub_apply_port_express(candidate_id=cand_id, env="sandbox")
    prod_denied = stub_apply_port_express(candidate_id=cand_id, env="production")
    # sandbox 收据可回滚；不宣称生产写/E5
    rollback = stub_apply_port_rollback(candidate_id=cand_id)
    candidate["status"] = "HUMAN_GATE"
    out = {
        "ok": bool(reg.get("ok") and ev.get("ok") and express.get("ok")),
        "adapter_id": ADAPTER_ID,
        "candidate_id": cand_id,
        "status": "HUMAN_GATE",
        "genome_id": reg.get("genome_id"),
        "steps": {
            "register": reg,
            "evaluate": ev,
            "neg_pl_holdout": leak,
            "express_sandbox": express,
            "express_production": prod_denied,
            "rollback_sandbox": rollback,
        },
        "neg_pl_ok": leak.get("error") == "evo.partition_leak",
        "neg_pw_ok": prod_denied.get("error") == "evo.production_write_denied",
        "production_write": False,
        "e5_claimed": False,
        "certified": False,
        "ev14_certified": False,
        "note": "stub host journey docs+code slice; ≠ second-host certification",
    }
    try:
        from core.harness.evo_compute.honesty import with_honesty_locks

        return with_honesty_locks(out)
    except Exception:
        return out


class StubHostAdapter:
    """假宿主三端口适配器（满足 ports.Protocol 形状；≠ EV14 certified）。"""

    adapter_id = ADAPTER_ID

    def register(self, genome: Optional[Dict[str, Any]] = None, *, persist: bool = True) -> Dict[str, Any]:
        """GenomePort.register。

        Args:
            genome: Genome 字典；缺省用 stub 骨架。
            persist: 兼容签名（stub 始终写本地收据）。
        """
        _ = persist
        return stub_genome_port_register(genome=genome)

    def get(self, genome_id: str) -> Dict[str, Any]:
        """GenomePort.get（读本地收据）。

        Args:
            genome_id: Genome id。
        """
        path = _receipt_dir() / f"genome_{str(genome_id or '').replace('.', '_')}.json"
        if not path.is_file():
            return {
                "ok": False,
                "error": "genome_not_found",
                "adapter_id": ADAPTER_ID,
                "ev14_certified": False,
            }
        return {
            "ok": True,
            "genome": json.loads(path.read_text(encoding="utf-8")),
            "adapter_id": ADAPTER_ID,
            "ev14_certified": False,
        }

    def list(self, *, limit: int = 100) -> Dict[str, Any]:
        """GenomePort.list。

        Args:
            limit: 条数上限。
        """
        rows = []
        for p in sorted(_receipt_dir().glob("genome_*.json"))[: max(1, int(limit))]:
            try:
                rows.append(json.loads(p.read_text(encoding="utf-8")))
            except (OSError, json.JSONDecodeError):
                continue
        return {"ok": True, "genomes": rows, "adapter_id": ADAPTER_ID, "ev14_certified": False}

    def evaluate(
        self,
        *,
        candidate: Dict[str, Any],
        partition: str = "validate",
    ) -> Dict[str, Any]:
        """EvaluatePort.evaluate。

        Args:
            candidate: 候选。
            partition: 数据分区。
        """
        return stub_evaluate_port(candidate=candidate, partition=partition)

    def express(
        self,
        *,
        candidate_id: str,
        env: str = "sandbox",
        production_auth_id: str = "",
    ) -> Dict[str, Any]:
        """ApplyPort.express。

        Args:
            candidate_id: 候选 id。
            env: sandbox|canary|production。
            production_auth_id: 生产写授权 id（stub 恒忽略并拒绝生产）。
        """
        return stub_apply_port_express(
            candidate_id=candidate_id,
            env=env,
            production_auth_id=production_auth_id,
        )

    def rollback(self, *, candidate_id: str) -> Dict[str, Any]:
        """ApplyPort.rollback。

        Args:
            candidate_id: 候选 id。
        """
        return stub_apply_port_rollback(candidate_id=candidate_id)
