---
doc_type: Report
doc_id: EVO_SYS_V10_CORE_GAP
status: measurement
authority: evidence
created: 2026-11-28
last_reviewed: 2026-11-28
purpose: 进化系统 v1.0 附录 N Core（EV01–EV06）文档盘点；非 certified / 非 core_ready 正式徽章
---

# 进化系统 v1.0 — Core 差距证据（测量）

> **性质**：测量报告。`exists` / `partial` ≠ `certified`。  
> **标准包**：draft。未完成非作者复核前 **不得** 宣称 `core_ready`。  
> **方法**：对照附录 N + 仓库路径（2026-11-28）。程序批已接 Neg-HG/PL/E5 等夹具；**仍不得**宣称 `core_ready`。

## 总判定

| 问题 | 结论 |
|---|---|
| 能否宣称 `core_ready`？ | **否**（缺正式非作者复核；EV03 通用三端口契约未成独立可测面） |
| 能否宣称 `certified`？ | **否** |
| `e5_claimed` | 多处回执恒 false；仍须保持默认 |

## EV01–EV06

| ID | 状态 | 证据（路径） | 缺口 |
|---|---|---|---|
| EV01 Genome Registry | **partial→偏 exists** | `_validate_genome` 强制 B.1 MUST；`risk_class` 枚举；缺 `constraints` 告警 default；对照表 [genome-fields-crosswalk.md](./genome-fields-crosswalk.md) | 跨宿主 Registry 未抽象 |
| EV02 状态机 | **partial→偏 exists** | 分词拒绝 + evo `expired`/`superseded`；台账 `EXPIRED`/`SUPERSEDED` helpers；[status-mapping.md](./status-mapping.md) | 台账仍为子集；非全量同构 |
| EV03 三端口 | **partial→偏 exists** | `ports.py` Protocol + `StubHostAdapter`；aiPlat Registry/Canary 对照 | 真实第二宿主适配仍缺；`ev14_certified` 恒 false |
| EV04 Fitness 硬约束 | **partial→偏 exists** | `fitness_vector_fields` + `rank_candidates` 硬约束/Pareto + honesty | 生产评测桥接仍引用 evo-compute 报告 |
| EV05 HUMAN_GATE + 非 E5 | **partial→偏 exists** | Neg-HG/E5；`with_honesty_locks` 接到状态/算法/Stub/holdout/rank/register | 非作者复核未做 |
| EV06 血缘/预算/回滚 | **partial→偏 exists** | `lineage_store`：GA/DE/PSO 均落盘；预算 + Canary rollback | 跨宿主血缘产品面仍弱 |

## 与既有 evo-compute 证据的引用关系

可引用（不得改写冒充本标准认证）：

- `reports/architecture/evo-compute/phase0-g0-*.md`
- `reports/architecture/evo-compute/phase1-g1-*.md`
- `reports/architecture/evo-compute/phase3-g3-hitl-l4-slice3-evidence.md`
- `reports/architecture/evo-compute/production-deepen-d3-evidence.md`

## 复现（只读）

```bash
rg -n "def register_genome|def _validate_genome" aiPlat-core/core/harness/evo_compute/genome_registry.py
rg -n "CANDIDATE_STATUSES|_ABOLISHED|abolished_status" aiPlat-core/core/harness/evo_compute/status.py
rg -n "hard_max_safety|def rank_candidates" aiPlat-core/core/harness/evo_compute/fitness.py
rg -n "e5_claimed|STATUS_HUMAN_GATE" aiPlat-core/core/harness/digital_human/evolution_status.py \
  aiPlat-core/core/harness/digital_human/evolution_proposals.py
```

## 下一步（治理，非再堆切片）

1. 非作者复核 + RACI 真人签字 → 才可写 `core-approval-record`；  
2. 真实第二宿主适配包（EV14 MAY）；  
3. **禁止**用套件绿宣称 `core_ready` / `certified`。
