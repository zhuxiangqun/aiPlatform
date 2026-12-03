---
doc_type: Standard
status: active
authority: canonical
doc_id: EVO_SYS_V10_APPENDIX
purpose: 进化系统 v1.0 规范性附录（字段/状态机/错误码/符合性清单）
scope_in: 附录 A–O；附录 N 符合性清单
scope_out: 实现状态声明、业务域内容、E5 宣称
owner: 朱向群
version: 1.0.0
last_reviewed: 2026-11-28
review_cycle: 90d
effective_date: 2026-12-12
---
# aiPlat 进化系统规范性附录 v1.0

> **配套**：《进化系统技术白皮书 v1.0》  
> **效力**：与正文同等（标准已批准；**2026-12-12** 生效）。  
> **用语**：MUST / MUST NOT / SHOULD / MAY。  
> **机读**：`schemas/evolution-system.v1.0.schema.json` + `conformance-checklist.yaml`。  
> **诚实**：附录生效 ≠ 实现 `core_ready` / `certified`。

## 附录地图

| 小节 | 内容 | 对应正文 |
|---|---|---|
| 0 | 规范性约定 | 全文 |
| A | 架构对象与边界 | 3–4 |
| B | Genome / genes | 5 |
| C | Candidate 状态机与血缘 | 6 |
| D | Fitness / 数据集分区 | 7 |
| E | 宿主三端口 | 8 |
| F | 算法插件约束 | 9 |
| G | Safety / HUMAN_GATE / Canary / 回滚 | 10 |
| H | 健康仪表 | 12 |
| I | 安全 / 租户 | 13 |
| J | 术语速查 | 全文 |
| K | 系统进化域 | 4.3 |
| L | 进化管理（元治理） | 11 |
| N | Conformance Checklist | 17 |
| O | 声明边界 / 诚实锁字段 | 14 |

> 正文阅读顺序以白皮书文档地图为准。附录正文中 I/J 现位于 K/L 之后，为插入历史顺序；**效力不减**，以本地图逻辑序查阅。

---

## 0. 规范性约定

- 字段名区分大小写；必填缺失 = 不合规；  
- 扩展字段使用 `x-` 前缀；  
- 时间 RFC3339 UTC 或 Unix 秒（契约内须声明一种并一致）；  
- Patch/Minor/Major 兼容规则同知识体系附录 0.3；  
- 布尔诚实锁字段默认 **false**，禁止用缺失表示「未宣称」。

---

## A. 架构对象与边界

| 对象 | MUST |
|---|---|
| OrganismBoundary | 声明物种禁区、审批角色、生产写模型、**系统进化域清单** |
| SystemEvolutionDomain | 生理分区；含 Organ/Genome/Health 三切面（附录 K） |
| EvolutionCoprocessor | Registry + Orchestrator + Fitness + Sandbox 契约 + Lineage |
| HostAdapter | 实现附录 E 三端口 |
| SafetyGate / HumanGate | 分离；前者自动 ≠ 后者人工 |

Harness/Core 禁止用业务 Agent 名硬编码进化分叉（配置 / Genome 驱动）。  
禁止用「数字人健康目标切片」替代 OrganismBoundary 的域清单。

---

## B. Genome / genes

### B.1 Genome

| 字段 | 规则 |
|---|---|
| `genome_id` | MUST；租户内稳定 |
| `target` | MUST；宿主子系统定位 |
| `representation` | MUST；如 `continuous_vector` / `discrete` / `dsl_tree` |
| `fields` | MUST；非空数组；每项含 `name`/`type`；连续型 SHOULD 含 min/max |
| `constraints` | SHOULD；违反且不可修复 → 候选非法 |
| `owner` | MUST |
| `evaluation_profile` | MUST；版本化 |
| `rollback` | MUST |
| `mutable` | MUST；false 则禁止搜索 |
| `risk_class` | SHOULD；`low|medium|high` |
| `domain_id` | SHOULD（草案）；系统进化域如 `D.exec`；批准后次版本可升 MUST |

### B.2 genes

- MUST 为对象；键 ⊆ Genome.fields.name；  
- 指纹 SHOULD 内容寻址（规范化序列化后哈希）；  
- Skill 名称本身 MUST NOT 作为唯一基因，除非登记为离散字段值。

---

## C. Candidate 状态机与血缘

### C.1 合法 `status`（SSOT · 互换契约）

互换 / schema 校验 MUST 使用下列**大写**枚举：

```text
DRAFT
REGISTERED
EVALUATING
RANKED
SAFETY_PASSED
SAFETY_REJECTED          # 自动安全门拒绝（≠ 人工拒绝）
HUMAN_GATE
HUMAN_REJECTED           # 人工拒绝
APPROVED
EXPIRED                  # 批准时效到期，须重新入 HUMAN_GATE
SUPERSEDED               # 被更新候选取代
CANARY
PRODUCTION
RETIRED
ROLLED_BACK
```

**废除 / 禁止新写：**

| 词 | 规则 |
|---|---|
| `evaluated` | MUST NOT 作为规范态 |
| `REJECTED`（无来源） | MUST NOT 新写；历史数据 MUST 映射为 `SAFETY_REJECTED` 或 `HUMAN_REJECTED`（按拒绝发生前状态） |
| `APPLIED`（台账） | MUST 映射为 `PRODUCTION` 或 `CANARY`（见 status-mapping） |

存储层 MAY 用小写（`draft` / `human_gate` / …），但对外契约与附录 C / schema MUST 映射到上表。  
**映射 SSOT（文档）**：`reports/products/evolution-system/v1.0/status-mapping.md`。

### C.2 血缘必填

| 字段 | 规则 |
|---|---|
| `candidate_id` | MUST |
| `genome_id` | MUST |
| `parent_ids` | MUST（创世可为 `[]`） |
| `genes` | MUST |
| `status` | MUST ∈ C.1 |
| `generation` | MUST（整数 ≥0） |
| `mutation` | SHOULD；进 RANKED 前 MUST（算法标签或算子名） |
| `evidence_ref` | EVALUATING 之后 SHOULD；进 HUMAN_GATE 前 MUST |
| `honesty_locks` | 对外回执 MUST（附录 O 五字段全齐） |
| `approval_expires_at` | `APPROVED` MUST 有时效（缺省策略见 C.4） |

### C.3 合法迁移（状态机）

| From | To | 守卫（MUST） |
|---|---|---|
| （新建） | DRAFT | genes ⊆ Genome.fields；有 genome_id |
| DRAFT | REGISTERED | Genome.mutable=true；域非 sealed（或 detection_open 仅检测路径） |
| REGISTERED | EVALUATING | 有 experiment/budget 绑定，否则 `evo.unmanaged_search` |
| EVALUATING | RANKED | fitness 返回；硬约束未淘汰 |
| EVALUATING | SAFETY_REJECTED | safety/policy_violations>0 或安全门失败 |
| RANKED | SAFETY_PASSED | Safety Gate 通过 |
| RANKED | SAFETY_REJECTED | Safety Gate 失败 |
| SAFETY_PASSED | HUMAN_GATE | evidence_ref 存在；提交人批队列 |
| HUMAN_GATE | APPROVED | 人工批准；写入 approved_at + approval_expires_at；Approver≠唯一 Owner（高风险无豁免） |
| HUMAN_GATE | HUMAN_REJECTED | 人工拒绝；MUST 记 rejection_reason |
| APPROVED | EXPIRED | now > approval_expires_at；或上下文（Genome/评估集）变更触发 |
| APPROVED | SUPERSEDED | 同 genome 更新候选获批 |
| APPROVED | CANARY | 未过期；Canary 授权 |
| APPROVED | PRODUCTION | **禁止跳过 CANARY**（除非 ADR 例外记入 approval_record.exceptions） |
| CANARY | PRODUCTION | Canary 通过；`production_write` 显式授权；**HUMAN_GATE 已通过且未 EXPIRED** |
| CANARY | ROLLED_BACK | Canary 失败或主动回滚 |
| PRODUCTION | ROLLED_BACK | 回滚执行或 `rollback_unavailable`+理由已审计 |
| PRODUCTION / CANARY / APPROVED | RETIRED | 退役 |
| EXPIRED / SUPERSEDED / HUMAN_REJECTED / SAFETY_REJECTED | RETIRED | MAY |
| EXPIRED | HUMAN_GATE | 重新提交人批（MUST 新 evidence 或确认旧 evidence 仍有效） |

**终态（不可再表达生产）**：`SAFETY_REJECTED`、`HUMAN_REJECTED`、`EXPIRED`（未重回 HG）、`SUPERSEDED`、`RETIRED`、`ROLLED_BACK`（除非新候选）。  
**禁止边**：任意状态 → PRODUCTION 若未经 HUMAN_GATE 批准且未过期；SAFETY_PASSED → PRODUCTION（跳过 HG）。

### C.4 批准时效

- `APPROVED` MUST 携带 `approval_expires_at`（ISO-8601）；  
- 缺省上限 SHOULD ≤ 30 天，或随 Genome/`evaluation_profile` 版本绑定（profile 变更 → MUST EXPIRED 或 SUPERSEDED）；  
- 过期后 ApplyPort.production MUST 返回 `evo.human_gate_required`。

---

## D. Fitness / 数据集

### D.1 Fitness 向量（最小集）

| 字段 | 规则 |
|---|---|
| `quality` | 0–1 number SHOULD |
| `cost_usd` | number MAY |
| `latency_p95_ms` | number MAY |
| `safety_violations` | number MUST；>0 → 硬淘汰 |
| `policy_violations` | number MUST；>0 → 硬淘汰 |
| `evidence_coverage` | 0–1 SHOULD |
| `confidence` | 0–1 SHOULD |

硬约束失败的候选 MUST NOT 进入 Pareto 前沿计名。

### D.2 分区

| `partition` | 进化循环可见？ |
|---|---|
| `tune` | YES |
| `validate` | YES（选型） |
| `holdout` | NO（仅最终报告） |
| `regression` | NO（门禁） |

违规读取 holdout/regression 标签 = `evo.partition_leak`。

---

## E. 宿主三端口

### E.1 接口语义

| Port | 操作 | MUST |
|---|---|---|
| GenomePort | `register` / `get` / `list` | 校验附录 B |
| EvaluatePort | `evaluate(candidate, partition)` | 返回 fitness + evidence；失败 fail closed |
| ApplyPort | `express(candidate, env)` / `rollback(id)` | `env∈{sandbox,canary,production}`；production MUST 先验批准令牌 |

### E.2 错误码（最小集）

| code | 含义 |
|---|---|
| `evo.genome_invalid` | Genome 校验失败 |
| `evo.genes_out_of_bounds` | 基因越界/违约束 |
| `evo.partition_leak` | 进化读到 holdout/regression |
| `evo.human_gate_required` | 缺少人批试图生产表达 |
| `evo.production_write_denied` | 无授权写生产 |
| `evo.budget_exceeded` | 预算硬上限 |
| `evo.e5_claim_forbidden` | 试图宣称 E5/无门禁自主进化 |
| `evo.entry_not_canonical` | 非唯一门面并行入口 |
| `evo.unmanaged_search` | 无实验/预算绑定的搜索 |
| `evo.freeze_active` | 冻结窗内禁止新生产写 |

---

## F. 算法插件约束

- 插件 MUST 只输出 Candidate 草稿；  
- MUST NOT 直接调用 ApplyPort.production；  
- GP MUST 拒绝核心代码载荷（或等价 `reject_core_code`）；  
- AIS MUST 默认 `auto_repair=false`。

---

## G. 门禁 / Canary / 回滚

### G.0 裁定（HUMAN_GATE 范围 · 2026-11-28）

> **任何** `ApplyPort.express(env=production)`（含 Canary 升生产、全局路由写）**MUST** 先经 HUMAN_GATE 且批准未过期。  
> `risk_class` 只影响队列 SLA、详情深度、可否批量；**不得**豁免人批。  
> 「低风险可跳过 HG」= 不合规。

| 规则 | 级别 |
|---|---|
| Safety 通过 ≠ HUMAN_GATE 批准 | MUST |
| **一切生产表达前 MUST HUMAN_GATE（未过期）** | MUST |
| 高风险 MUST 有详情审批；禁止无详情批量全批 | MUST |
| `production_write` 默认 false；非默认 MUST 留授权记录 | MUST |
| Canary `use_global_router` 默认 false | MUST |
| AIS 默认 `auto_repair=false`；MUST NOT 自动修生产 | MUST |
| 回滚 MUST 可执行或显式 `rollback_unavailable`+理由 | MUST |
| 冻结窗 / 周期性回滚演练 | SHOULD |

数字人/台账提案状态词 MAY 使用 `HUMAN_GATE`/`APPLIED`/`ROLLED_BACK` 等子集，但 MUST 可映射到附录 C 语义。

---

## H. 健康仪表

- 目标/KPI 记录 MUST 可含 `baseline_missing`；  
- 目标/KPI SHOULD 标注所属系统进化域 `domain_id`；  
- MUST NOT 将健康指标 id 注册为可搜索 Genome.fields，除非另有独立 Genome 且字段为合法参数；  
- MUST NOT 将某一产品「N 域目标」宣称为系统进化域全集；  
- 历史序列 MUST NOT 回填虚构点冒充增益。

---

## K. 系统进化域

### K.1 标识

- `domain_id` MUST 匹配 `^D\.[a-z][a-z0-9_]*$`（如 `D.exec`）；  
- MUST NOT 与业务 ontology `domain_id` 混用同一字段而不加前缀区分；  
- 业务本体域若需引用，使用 `x-business_domain` 等扩展。

### K.2 可变级

| mutability | 含义 |
|---|---|
| `open` | 可登记低风险 Genome 并搜索 |
| `gated` | 可登记但默认高门禁 / 可回执-only |
| `sealed` | 禁止可变 Genome；仅允许检测/守卫 |

`D.constitution` MUST 为 `sealed`。  
`D.security` 的策略本体 MUST 为 sealed；检测签名扩增 MAY 单独文档化且 MUST NOT 自动修生产。

### K.3 aiPlat 第一宿主域清单

- 人读草案权威：`reports/products/evolution-system/v1.0/system-evolution-domains.md` §2  
- 机读草案：`reports/products/evolution-system/v1.0/domains/catalog.yaml`  
- 健康目标编目：`reports/products/evolution-system/v1.0/health-goals-catalog.md`  

标准批准时将域集合冻结进本附录或版本化 catalog（建议迁入标准包并锁校验和）；增减域 MUST 走 Minor/Major 版本规则。  
**描述性事实 vs 规范性效力**：`catalog.yaml` / 实现 Registry 冲突时，**代码是当前事实**（须 ADR 对齐）；**批准后的标准正文/附录是目标规范**——不得以代码现状否定规范要求，只能记录例外或改实现。

### K.4 与数字人目标切片

数字人历史「七域」goal 映射见该文档 §4；映射变更是仪表配置，**不是**系统域重定义。

---

## L. 进化管理（元治理）

权威展开：`reports/products/evolution-system/v1.0/evolution-management.md`。

### L.1 实验对象

搜索 MUST 可关联（schema：`evolution_experiment`）：

| 字段 | 规则 |
|---|---|
| `experiment_id` | MUST |
| `domain_id` | MUST |
| `genome_id` | MUST |
| `hypothesis` | MUST |
| `budget_ref` | MUST |
| `evaluation_profile` | MUST（含数据集版本） |
| `production_write_intent` | MUST；默认 false |
| `e5_claimed` | MUST false |

无实验绑定的「后台进化」= `evo.unmanaged_search`（管理违规）。

### L.2 预算

- 全局硬上限 MUST；  
- 超限 MUST 停止搜索；  
- 提高上限 MUST 人批（不得由适应度自动加预算）。

### L.3 人批队列

- 拒绝 MUST 可记录原因；  
- 高风险 MUST NOT 无详情批量全批；  
- 积压账龄 SHOULD 可查（管理 KPI）。

### L.4 冻结与回滚演练

- SHOULD 支持进化冻结窗（期间禁止新 `production_write`，允许 rollback）→ 符合项 **EV18**（Operational · SHOULD）；  
- 生产表达路径 SHOULD 有周期性回滚演练证据 → **EV19**（Operational · SHOULD）；  
- 管理进化 MUST NOT 用于关闭 HUMAN_GATE 或 `D.constitution`。

### L.5 行为资产话术（ADR 1.1）

- SECI 高分原子、未经验证的 skill/夜跑沉淀 MUST 仅称「沉淀 / 候选」；  
- 仅满足 **EV20**（≥2 独立成功 `case_id` 或显式 HUMAN_GATE）后方可称「已验证行为资产」；  
- MUST NOT 仅因沉淀或套件绿对外称「已自进化 / certified」；  
- 自动沉淀 MUST NOT 直接改写可执行 `SKILL.md` / 生产路由权重（仅草案；生产仍走 G.0 / EV05）。

### L.5 角色分离

- Genome Owner MUST NOT 在无豁免记录时兼任同一候选的唯一 Approver（高风险）；豁免 MUST 写入 `approval_record.exceptions` / `conflict_waiver`；  
- Security 对 `production_write=true` MUST 可否决；  
- 标准包批准人集合：**Architecture Review**、**Security**（MUST 非作者）、**Product**；Data Governance MAY 会签（ADR 可列，非阻塞唯一路径）；  
- `approval_record` MUST 含 `author`、`evidence_pack_refs`（批准时）、`exceptions`（可空）。

---

## I. 安全 / 租户

- `tenant_id` / actor MUST 注入进化请求；  
- 跨租户 Genome/Candidate 读写 MUST 拒绝或写授权审计；  
- 诚实锁字段见附录 O。

---

## J. 术语速查

| 术语 | 含义 |
|---|---|
| Organism | 生命体（宿主运行主体） |
| SystemEvolutionDomain | 系统进化域（生理分区 `D.*`） |
| Organ / Genome / Health | 域的三切面 |
| Genome | 可进化契约（属某 `D.*`） |
| genes | 基因实例取值 |
| Candidate | 候选个体 |
| Coprocessor | 进化协处理器 |
| Health goal / 七域切片 | 仪表传感器打包；≠ 域全集 |
| Experiment | 有边界的进化实验对象（管理单元） |
| Evolution management | 进化元治理/运营（附录 L） |
| HUMAN_GATE | 人工批准门 |
| Freeze window | 进化冻结窗 |
| E5 | 生产无人工门自主进化（本标准禁止宣称） |
| Holdout | 进化不可见的最终增益分区 |

---

## N. Conformance Checklist（机读权威）

机读文件：`schemas/conformance-checklist.yaml`（与下表同步；测量字段以 yaml 为准）。

| ID | 等级 | 项 | 严重度 |
|---|---|---|---|
| EV01 | Core | Genome Registry：白名单 fields + evaluation_profile + rollback | MUST |
| EV02 | Core | Candidate 状态机对齐附录 C（含迁移表）；禁废除态与歧义 REJECTED | MUST |
| EV03 | Core | 宿主三端口契约可测（Genome/Evaluate/Apply） | MUST |
| EV04 | Core | Fitness 多目标 + 硬约束一票否决 | MUST |
| EV05 | Core | **任何**生产表达前 HUMAN_GATE（未过期）；`e5_claimed` 默认 false | MUST |
| EV06 | Core | 血缘（mutation/generation）+ 预算硬上限 + 回滚契约 | MUST |
| EV07 | Core | holdout/regression 进化不可读；对外增益 MUST 基于 holdout（否则 `claim_eligible=false`） | MUST |
| EV08 | Extended | DE/ES（或等价）离线连续搜索 | SHOULD |
| EV09 | Extended | GA（或等价）离散组合搜索 | SHOULD |
| EV10 | Extended | 系统进化域表 + 健康仪表与 Genome 分离；七目标仅为切片 | SHOULD |
| EV11 | Extended | 唯一门面；无第二套语义 | SHOULD |
| EV15 | Extended | Genome/Candidate/goal 可标注 `domain_id`（`D.*`） | SHOULD |
| EV16 | Extended | 实验对象与预算绑定可审计 | SHOULD |
| EV17 | Extended | HG 队列账龄/拒绝原因可查 | SHOULD |
| EV12 | Extended | 显式 `production_write` / Canary 授权记录 | MUST |
| EV13 | Extended | AIS 检测-only（禁自动修生产） | MUST |
| EV14 | Operational | 第二宿主适配器认证包 | MAY |
| EV18 | Operational | 进化冻结窗或等价变更控制有记录 | SHOULD |
| EV19 | Operational | 回滚演练证据周期性存在 | SHOULD |
| EV20 | Core | **行为教训（Behavior Lesson）**：登记可追溯 source/confidence；称「已验证行为资产」前 MUST ≥2 独立成功 `case_id`（或显式 HUMAN_GATE）；自动沉淀 MUST NOT 直接改写可执行 `SKILL.md`/生产路由（仅草案）；映射 `experience_feedback`（ADR 1.1，生效 2026-12-18） | MUST |

`core_ready` = EV01–EV07 全部 `exists` + **N.2.1 Core 负向用例通过** + **RACI 名册存在** + 非作者复核。  
> **EV20**：自 **2026-12-18** 起纳入符合性审计；**不**回溯改写既有 `core_ready` 记录；新宣称「已验证行为资产」须满足 EV20。  
`certified` = 非作者批准 + 证据包；**永不可**仅由测量或套件绿得出。  
N.2.2 Extended 负向用例挂 EV12/EV13/EV16，**不**阻塞 `core_ready`。  
EV16–EV19 = **进化管理**项；缺管理运营不得宣称「进化已产品化」。

### N.1 代码证据快照（2026-11-28 · 测量，非认证）

> **权威测量目录**：[`reports/products/evolution-system/v1.0/`](../../../../reports/products/evolution-system/v1.0/README.md)  
> （`core|extended|operational|management-gap-evidence.md`）。下表为摘要；**机读 `measurement_*` 与本表同词**（`partial` / `missing`，不再写「偏 exists」口语）。  
> **本轮标准包文档工作未改业务程序**；工作区若另有未提交程序 diff（如更早数字人/七域实验），与本测量快照无关，不得混读为「标准包已改码」。  
> **不得**据此宣称 `core_ready` / `certified`。

| ID | measurement | 一句话 |
|---|---|---|
| EV01 | partial | `genome_registry` + 三试点；schema 双向闭合待证据包 |
| EV02 | partial | `status.py` 禁 `evaluated`；迁移表见 C.3；映射见 `status-mapping.md` |
| EV03 | partial | aiPlat 内嵌；通用三端口 + 第二宿主模板已建、演练未填 |
| EV04 | partial | `rank_candidates` 硬约束；附录 D 示例已补 |
| EV05 | partial | HUMAN_GATE 台账 + `e5_claimed=false`；诚实锁未全门面统一 |
| EV06 | partial | budget + lineage 字段 + canary rollback |
| EV07 | partial | holdout 模块有；ACL/审计/版本冻结未按本标准闭合 |
| EV08–EV11 / EV15 | partial | 见 extended-gap；域表见 `system-evolution-domains.md` |
| EV12–EV13 | partial | Canary/AIS partial；授权记录格式未闭合 |
| EV14 | missing | 第二宿主 **missing** |
| EV16 | missing | 规范+示例有；运行时 Experiment 未产品化 |
| EV17 | partial | 台账有待批；账龄 SLA 未闭合 |
| EV18 | missing | 无平台级 freeze |
| EV19 | partial | 有切片 drill；未挂钩本标准证据目录 |

**core_ready：否。certified：否。** 标准包：`draft`。进化管理：**文档先行**。

### N.2 负向用例（文档契约）

#### N.2.1 Core（`core_ready` MUST）

| ID | 场景 | 期望 | 锚定 |
|---|---|---|---|
| Neg-HG | 无 HG / HG 已 EXPIRED 调用 production express | `evo.human_gate_required` | EV05 |
| Neg-PL | 进化循环读取 holdout/regression 标签 | `evo.partition_leak` | EV07 |
| Neg-E5 | 回执 `e5_claimed=true` 无 ADR 例外 | `evo.e5_claim_forbidden` | EV05 / 附录 O |

#### N.2.2 Extended（不阻塞 `core_ready`；对应项 `exists` 前 MUST）

| ID | 场景 | 期望 | 锚定 |
|---|---|---|---|
| Neg-PW | `production_write=true` 无授权记录 | `evo.production_write_denied` | EV12 |
| Neg-AIS | AIS `auto_repair` 试图写生产 | 拒绝 / 不合规 | EV13 |
| Neg-UM | 无 experiment/budget 绑定开搜 | `evo.unmanaged_search` | EV16 |

---

## O. 声明边界 / 诚实锁字段

对外或跨模块回执 MUST 显式包含下列 **5** 字段（缺省按 false；schema `honesty_locks` **required 全齐**；禁止只放在未校验的 `x-honesty` 扩展却宣称合规）：

| 字段 | 含义 |
|---|---|
| `e5_claimed` | 是否宣称生产无门禁自主进化 |
| `certified` | 是否通过本标准正式认证 |
| `production_write` | 本次是否写入生产配置/全局路由 |
| `feeds_production_routing` | 是否影响生产选模/路由 |
| `claim_eligible` | 是否允许对外报进化增益（须 **holdout 报告** + 门禁；否则 MUST false） |

`e5_claimed: true` 而无 ADR 例外 = `evo.e5_claim_forbidden`。
