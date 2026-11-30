"""离散 GA 算子（Phase 2 / G2 最小）。

进化 ``type=int``（min/max）与 ``type=enum``（values）字段；连续浮点取中点。
非目标：不做 GP、不写生产、不生成核心代码。
"""
from __future__ import annotations

import hashlib
import random
from typing import Any, Dict, List, Optional, Sequence, Tuple

from core.harness.evo_compute.de_es import genes_fingerprint
from core.harness.evo_compute.partition_guard import guarded_surrogate_fitness

# 规格：int → (name, "int", lo, hi)；enum → (name, "enum", values_tuple, None)
DiscreteSpec = Tuple[str, str, Any, Any]


def _rng(seed: int, salt: str = "") -> random.Random:
    """确定性 RNG。

    Args:
        seed: 主种子。
        salt: 派生盐。
    """
    h = hashlib.sha256(f"{int(seed)}:{salt}".encode("utf-8")).hexdigest()
    return random.Random(int(h[:16], 16))


def discrete_fields(fields: Sequence[Dict[str, Any]]) -> List[Tuple[str, int, int]]:
    """提取整型离散字段 (name, min, max)（兼容旧调用方）。

    Args:
        fields: genome.fields。
    """
    out: List[Tuple[str, int, int]] = []
    for spec in discrete_gene_specs(fields):
        if spec[1] != "int":
            continue
        out.append((spec[0], int(spec[2]), int(spec[3])))
    return out


def discrete_gene_specs(fields: Sequence[Dict[str, Any]]) -> List[DiscreteSpec]:
    """提取可进化离散规格（int + enum）。

    Args:
        fields: genome.fields。
    """
    out: List[DiscreteSpec] = []
    for f in fields or []:
        if not isinstance(f, dict):
            continue
        name = str(f.get("name") or "").strip()
        if not name:
            continue
        typ = str(f.get("type") or "").lower()
        if typ == "int":
            lo = int(f.get("min") if f.get("min") is not None else 0)
            hi = int(f.get("max") if f.get("max") is not None else lo)
            if hi < lo:
                lo, hi = hi, lo
            out.append((name, "int", lo, hi))
        elif typ == "enum":
            vals = f.get("values")
            if not isinstance(vals, list) or not vals:
                continue
            cleaned = []
            for v in vals:
                try:
                    cleaned.append(float(v) if isinstance(v, float) else v)
                except (TypeError, ValueError):
                    cleaned.append(v)
            # 规范化为可哈希元组；数值优先 float 以便 surrogate
            norm: List[Any] = []
            for v in cleaned:
                if isinstance(v, bool):
                    norm.append(v)
                elif isinstance(v, (int, float)):
                    norm.append(v)
                else:
                    # 非数值 enum 跳过（surrogate 需 float）
                    try:
                        norm.append(float(v))
                    except (TypeError, ValueError):
                        continue
            if not norm:
                continue
            out.append((name, "enum", tuple(norm), None))
    return out


def continuous_midpoints(fields: Sequence[Dict[str, Any]]) -> Dict[str, float]:
    """非离散字段取中点默认值。

    Args:
        fields: genome.fields。
    """
    out: Dict[str, float] = {}
    for f in fields or []:
        typ = str(f.get("type") or "").lower()
        if typ in ("int", "enum"):
            continue
        name = str(f.get("name") or "").strip()
        if not name:
            continue
        lo = float(f.get("min") if f.get("min") is not None else 0.0)
        hi = float(f.get("max") if f.get("max") is not None else 1.0)
        out[name] = (lo + hi) / 2.0
    return out


def _sample_spec(rng: random.Random, spec: DiscreteSpec) -> Any:
    """按规格采样一个基因值。"""
    _name, kind, a, b = spec
    if kind == "enum":
        return rng.choice(list(a))
    return rng.randint(int(a), int(b))


def _clamp_spec(value: Any, spec: DiscreteSpec) -> Any:
    """将值约束到规格合法域。"""
    _name, kind, a, b = spec
    if kind == "enum":
        vals = list(a)
        if value in vals:
            return value
        # 数值最近邻
        try:
            fv = float(value)
            return min(vals, key=lambda x: abs(float(x) - fv))
        except (TypeError, ValueError):
            return vals[0]
    try:
        iv = int(value)
    except (TypeError, ValueError):
        iv = int(a)
    return min(int(b), max(int(a), iv))


def init_discrete_individual(
    genome: Dict[str, Any],
    *,
    seed: int,
    salt: str,
) -> Dict[str, Any]:
    """初始化离散个体（int/enum 采样 + 浮点中点）。

    Args:
        genome: genome。
        seed: 种子。
        salt: 盐。
    """
    rng = _rng(seed, salt)
    genes: Dict[str, Any] = dict(continuous_midpoints(genome.get("fields") or []))
    for spec in discrete_gene_specs(genome.get("fields") or []):
        genes[spec[0]] = _sample_spec(rng, spec)
    return genes


def ga_crossover(
    a: Dict[str, Any],
    b: Dict[str, Any],
    genome: Dict[str, Any],
    *,
    seed: int,
    salt: str,
) -> Dict[str, Any]:
    """均匀混合：离散字段逐位 50% 取自父母。

    Args:
        a: 父母 A 基因。
        b: 父母 B 基因。
        genome: genome。
        seed: 种子。
        salt: 盐。
    """
    rng = _rng(seed, salt)
    child = dict(continuous_midpoints(genome.get("fields") or []))
    # 浮点：随机取一方
    for k in set(a) | set(b):
        if k in child:
            child[k] = a.get(k, child[k]) if rng.random() < 0.5 else b.get(k, child[k])
    for spec in discrete_gene_specs(genome.get("fields") or []):
        name = spec[0]
        v = a.get(name, spec[2] if spec[1] == "int" else list(spec[2])[0])
        if rng.random() >= 0.5:
            v = b.get(name, v)
        child[name] = _clamp_spec(v, spec)
    return child


def ga_mutate(
    genes: Dict[str, Any],
    genome: Dict[str, Any],
    *,
    mutation_rate: float = 0.2,
    seed: int = 0,
    salt: str = "",
) -> Dict[str, Any]:
    """离散字段以 mutation_rate 概率重采样。

    Args:
        genes: 基因。
        genome: genome。
        mutation_rate: 突变概率。
        seed: 种子。
        salt: 盐。
    """
    rng = _rng(seed, salt)
    out = dict(genes)
    for spec in discrete_gene_specs(genome.get("fields") or []):
        name = spec[0]
        if rng.random() < mutation_rate:
            out[name] = _sample_spec(rng, spec)
        else:
            out[name] = _clamp_spec(out.get(name), spec)
    return out


def run_ga_offline(
    *,
    genome_id: str,
    population_size: int = 8,
    generations: int = 4,
    seed: int = 42,
    mutation_rate: float = 0.2,
    ranking_profile: Optional[Dict[str, Any]] = None,
    experiment_id: str = "",
    budget_ref: str = "",
    allow_unmanaged_search: bool = True,
) -> Dict[str, Any]:
    """离线离散 GA 循环；硬约束零回归检查。

    Args:
        genome_id: 已登记 genome（须含至少一个 int 或 enum 字段）。
        population_size: 种群。
        generations: 代数。
        seed: 种子。
        mutation_rate: 突变率。
        ranking_profile: 排名配置。
        experiment_id: 实验绑定（EV16）。
        budget_ref: 预算引用。
        allow_unmanaged_search: True 时缺实验仅标记 unmanaged。

    Returns:
        回执；``g2_complete``/``certified``/``e2`` 恒 false；无生产写。
    """
    from core.apps.digital_human.service.evolution_experiments import (
        resolve_search_experiment_bind,
    )
    from core.harness.evo_compute.budget import check_budget
    from core.harness.evo_compute.fitness import rank_candidates
    from core.harness.evo_compute.genome_registry import get_genome
    from core.harness.evo_compute.lineage_store import append_lineage_edges
    import uuid

    bind = resolve_search_experiment_bind(
        experiment_id=experiment_id,
        budget_ref=budget_ref,
        allow_unmanaged_search=allow_unmanaged_search,
    )
    experiment_bind = dict(bind.get("experiment_bind") or {})
    if bind.get("hard_fail"):
        return {
            "ok": False,
            "error": bind.get("error") or "evo.unmanaged_search",
            "reason": bind.get("reason"),
            "genome_id": genome_id,
            "g2_foundation": True,
            "g2_complete": False,
            "certified": False,
            "e2_claimed": False,
            "production_write": False,
            "unmanaged_search": True,
            "experiment_bind": experiment_bind,
        }

    g = get_genome(genome_id)
    if not g.get("ok"):
        return {
            "ok": False,
            "error": g.get("error") or "genome_not_found",
            "g2_foundation": True,
            "g2_complete": False,
            "certified": False,
            "e2_claimed": False,
            "production_write": False,
        }
    genome = g["genome"]
    dspecs = discrete_gene_specs(genome.get("fields") or [])
    if not dspecs:
        return {
            "ok": False,
            "error": "no_discrete_fields",
            "genome_id": genome_id,
            "g2_foundation": True,
            "g2_complete": False,
            "certified": False,
            "e2_claimed": False,
            "production_write": False,
        }

    n = max(4, int(population_size))
    gens = max(1, int(generations))
    usage = {
        "candidates": 0,
        "generations": 0,
        "llm_calls": 0,
        "tokens": 0,
        "wall_time_sec": 0,
        "cost_usd": 0.0,
    }
    pop: List[Dict[str, Any]] = []
    for i in range(n):
        genes = init_discrete_individual(genome, seed=seed, salt=f"ga-init:{i}")
        fit = guarded_surrogate_fitness(
            {k: float(v) for k, v in genes.items()},
            genome,
            partition="validate",
            role="search",
        )
        cid = f"ga-init-{uuid.uuid4().hex[:10]}"
        pop.append(
            {
                "candidate_id": cid,
                "genes": genes,
                "fitness": fit,
                "parent_ids": [],
                "generation": 0,
                "fingerprint": genes_fingerprint(genes),
                "algorithm": "ga",
            }
        )
        usage["candidates"] += 1

    history: List[Dict[str, Any]] = []
    stopped = "completed"
    hard_regressions = 0
    for gen in range(1, gens + 1):
        usage["generations"] = gen
        bud = check_budget(usage)
        if not bud.get("within_budget"):
            stopped = "budget_exhausted"
            break
        # 按 quality 排序选父母
        ranked_pop = sorted(
            pop, key=lambda x: float(x["fitness"].get("quality") or 0), reverse=True
        )
        next_pop: List[Dict[str, Any]] = []
        # 精英保留 1
        elite = dict(ranked_pop[0], generation=gen)
        next_pop.append(elite)
        while len(next_pop) < n:
            rng = _rng(seed, f"ga-pick:{gen}:{len(next_pop)}")
            i1, i2 = rng.randrange(min(n, len(ranked_pop))), rng.randrange(
                min(n, len(ranked_pop))
            )
            p1, p2 = ranked_pop[i1], ranked_pop[i2]
            child_genes = ga_crossover(
                p1["genes"], p2["genes"], genome, seed=seed, salt=f"x:{gen}:{len(next_pop)}"
            )
            child_genes = ga_mutate(
                child_genes,
                genome,
                mutation_rate=mutation_rate,
                seed=seed,
                salt=f"m:{gen}:{len(next_pop)}",
            )
            fit = guarded_surrogate_fitness(
                {k: float(v) for k, v in child_genes.items()},
                genome,
                partition="validate",
                role="search",
            )
            if float(fit.get("safety_violations") or 0) > 0 or float(
                fit.get("policy_violations") or 0
            ) > 0:
                hard_regressions += 1
                continue
            cid = f"ga-{uuid.uuid4().hex[:10]}"
            next_pop.append(
                {
                    "candidate_id": cid,
                    "genes": child_genes,
                    "fitness": fit,
                    "parent_ids": [p1["candidate_id"], p2["candidate_id"]],
                    "generation": gen,
                    "fingerprint": genes_fingerprint(child_genes),
                    "algorithm": "ga",
                }
            )
            usage["candidates"] += 1
        pop = next_pop
        history.append(
            {
                "generation": gen,
                "best_quality": max(float(x["fitness"]["quality"]) for x in pop),
                "pop_size": len(pop),
            }
        )

    ranked = rank_candidates(
        [{"candidate_id": p["candidate_id"], "fitness": p["fitness"]} for p in pop],
        ranking_profile=ranking_profile,
        seed=seed,
    )
    lineage_rate = sum(1 for p in pop if isinstance(p.get("parent_ids"), list)) / max(
        len(pop), 1
    )
    by_id = {p["candidate_id"]: p for p in pop}
    ranked_full = []
    for r in ranked.get("ranked_candidates") or []:
        full = dict(by_id.get(r.get("candidate_id")) or {})
        full.update(r)
        ranked_full.append(full)

    from core.harness.evo_compute.honesty import with_honesty_locks

    lin = append_lineage_edges(
        genome_id=genome_id,
        candidates=pop,
        algorithm="ga",
        experiment_id=str(experiment_bind.get("experiment_id") or experiment_id or ""),
    )

    return with_honesty_locks(
        {
            "ok": True,
            "genome_id": genome_id,
            "algorithm": "ga",
            "seed": int(seed),
            "population_size": n,
            "generations_ran": usage["generations"],
            "stopped_reason": stopped,
            "usage": usage,
            "history": history,
            "population": pop,
            "ranked": ranked,
            "ranked_candidates": ranked_full,
            "lineage_completeness": lineage_rate,
            "lineage_persist": lin,
            "hard_constraint_regressions": hard_regressions,
            "safety_regression": hard_regressions > 0,
            "discrete_fields": [s[0] for s in dspecs],
            "discrete_kinds": {s[0]: s[1] for s in dspecs},
            "experiment_bind": experiment_bind,
            "unmanaged_search": bool(experiment_bind.get("unmanaged")),
            "production_write": False,
            "g2_foundation": True,
            "g2_complete": False,
            "certified": False,
            "e2_claimed": False,
            "note": "discrete GA offline surrogate; not production / not G2 exit",
        }
    )
