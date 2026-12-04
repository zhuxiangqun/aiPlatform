---
doc_type: Report
doc_id: EVO_SYS_V10_CORE_GAP
status: measurement
authority: evidence
created: 2026-11-28
last_reviewed: 2026-11-28
purpose: 进化系统 v1.0 附录 N Core（EV01–EV07）文档盘点；非 certified
---

# 进化系统 v1.0 — Core 差距证据（测量）

> **性质**：测量报告。`exists` / `partial` ≠ `certified`。  
> **标准包**：ADR Accepted（生效 2026-12-12）。  
> **实现 Core**：见 [core-approval-record.md](./core-approval-record.md)（`CORE-EVO-SYS-v1.0-20261128`）。  
> **方法**：对照附录 N + 仓库路径（2026-11-28）。

## 总判定

| 问题 | 结论 |
|---|---|
| 能否宣称 `core_ready`？ | **是**（依据 `core-approval-record.md`；非作者 Security 朱鸿林 + Architecture 朱莹） |
| 能否宣称 `certified`？ | **否** |
| `e5_claimed` | 多处回执恒 false；仍须保持默认 |
| 负向套件回执 `core_ready` 字段 | 仍恒 **false**（不以代码字段冒充批准） |

## EV01–EV06

| ID | 状态 | 证据（路径） | 缺口 / 附条件 |
|---|---|---|---|
| EV01 Genome Registry | **exists**（附条件） | B.1 MUST；`risk_class`；对照表 [genome-fields-crosswalk.md](./genome-fields-crosswalk.md) | 跨宿主 Registry 未抽象 |
| EV02 状态机 | **exists**（附条件） | 分词拒绝 + expired/superseded；台账 EXPIRED/SUPERSEDED；[status-mapping.md](./status-mapping.md) | 台账仍为子集 |
| EV03 三端口 | **exists**（附条件） | `ports.py` + `StubHostAdapter` | 真实第二宿主缺；`ev14_certified` 恒 false |
| EV04 Fitness 硬约束 | **exists** | `fitness_vector_fields` + `rank_candidates` + honesty + **EvolutionStatus.fitness**（P4-min 自检）+ **eval_bridge 草稿**（P4-bridge-min） | 生产评测未应用（`production_eval_bridged=false`；草稿≠ Gate） |
| EV05 HUMAN_GATE + 非 E5 | **exists** | Neg-HG/E5；`with_honesty_locks` | — |
| EV06 血缘/预算/回滚 | **exists**（附条件） | `lineage_store` GA/DE/PSO；预算 + Canary | 跨宿主血缘产品面仍弱 |

## 与既有 evo-compute 证据的引用关系

可引用（不得改写冒充 `certified`）：

- `reports/architecture/evo-compute/phase0-g0-*.md`
- `reports/architecture/evo-compute/phase1-g1-*.md`
- `reports/architecture/evo-compute/phase3-g3-hitl-l4-slice3-evidence.md`
- `reports/architecture/evo-compute/production-deepen-d3-evidence.md`

## 复现（只读）

```bash
rg -n "def register_genome|def _validate_genome" aiPlat-core/core/harness/evo_compute/genome_registry.py
rg -n "CANDIDATE_STATUSES|_ABOLISHED|abolished_status" aiPlat-core/core/harness/evo_compute/status.py
rg -n "hard_max_safety|def rank_candidates" aiPlat-core/core/harness/evo_compute/fitness.py
rg -n "e5_claimed|STATUS_HUMAN_GATE" aiPlat-core/core/apps/digital_human/service/evolution_status.py \
  aiPlat-core/core/apps/digital_human/service/evolution_proposals.py
PYTHONPATH=aiPlat-core python3 -c \
  "from core.harness.digital_human.evolution_raci import load_raci_roster as L; r=L(); print(r['signoff'].get('filled'), r['core_ready_eligible'])"
```

## 下一步（治理）

1. ~~非作者复核 + RACI~~ → 已写入 `core-approval-record.md`；  
2. 真实第二宿主适配包（EV14 MAY）；  
3. **禁止**宣称 `certified` / E5；**禁止**宣称生产 AIS 总线已就绪。
