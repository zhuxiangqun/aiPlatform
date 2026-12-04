---
doc_type: Architecture
doc_id: HARNESS_OS_INFRA_MANAGED_AGENTS
last_reviewed: 2026-11-30
status: draft
authority: supporting
purpose: 传统 OS × Anthropic Managed Agents × aiPlat Harness/infra 对照分析与优化方案（规划稿，非契约）
scope_in: 分析结论、分层纠偏、优化阶段、验收口径
scope_out: 不替代 system-architecture-contract；不宣称下列 To-Be 已落地
owner: 朱向群
version: 1.6
review_cycle: on-change
related:
  - https://www.anthropic.com/research/managed-agents
  - aiPlat-core/docs/harness/index.md
  - docs/architecture/system-architecture-contract.md
  - docs/reference/glossary.md
---

# Harness 运行时内核 × infra 基板 × Managed Agents  

## 分析报告与系统优化方案（规划稿）

> **非现状。** 本文是架构评审与优化草案。  
> **As-Is** 以代码与 `ARCHITECTURE_STATUS.md` 为准；**To-Be** 未实现前不得写入契约正文或 CAPABILITIES 宣称。  
> 依据：传统操作系统能力维度、Anthropic《Scaling Managed Agents with stable interfaces》（2026-04）、本仓库 Harness/infra 分层规约，以及 2026-11-30 架构讨论收敛。  
> **术语**：文中专名释义见全工作区 SSOT [`docs/reference/glossary.md`](../../reference/glossary.md)。  
> <!-- glossary-need: Session -->
> <!-- glossary-need: Harness -->
> <!-- glossary-need: Hands -->
> <!-- glossary-need: 两层 OS -->
> <!-- glossary-need: Syscall -->
> <!-- glossary-need: Cattle vs Pet -->
> <!-- glossary-need: TTFT -->
> <!-- glossary-need: CoreFacade -->
> <!-- glossary-need: PolicyGate -->
> <!-- glossary-need: ModelManager -->
> <!-- glossary-need: dmesg -->
> <!-- glossary-need: perf -->
> <!-- glossary-need: ETW -->
> <!-- glossary-need: ioctl -->

---

## 0. 执行摘要

| 判断 | 结论 |
| ------ | ------ |
| 目标是否正确 | **是**：Harness = Agent 语义运行时内核（操作系统抽象 + 统一 syscall） |
| 常见误区 | 把 GPU/模型加载/容器供给也算进 Harness「OS 能力」→ 与 Layer 0 infra 抢权 |
| 正确分层 | **infra = 基板（substrate）**；**Harness = Agent runtime kernel**；platform = 控制面/发行版策略 |
| 对标文章 | Session / Brain / Hands 三分接口同向；你们更厚（企业治理超集），缺统一 session、失败域三分、lazy hands、结构性凭证出沙箱 |
| 优化主线 | 硬化三分接口与跨层契约；机制留 Harness、供给沉 infra；**不**为对齐文章砍掉 PolicyGate/评测/记忆厚度 |

**一句话**：做「企业 Agent 运行时内核」，用 Managed Agents 的虚拟化接口治 pet 与失败域；用 infra 管真算力与真沙箱；用 Linux 式机制/策略分离给 Harness 减肥。

### 0.1 质变期待与达标对照（实施后用来勾选）

> **To-Be。** 未实现前**不得**作为 `AIPLAT_CAPABILITIES.md` 宣称依据，也不得省略本限定语引用本表「已达标」。  
> **用法**：规划落地后，用本表对照「是否达到期待」——不是功能点数，而是**运行时形态**是否变了。  
> **状态列**：`未开始` / `部分` / `达标`。  
> **证据归档（强制）**：达标/部分均须在 [`ARCHITECTURE_STATUS.md`](../../../aiPlat-core/docs/ARCHITECTURE_STATUS.md) 对应条目留下证据（测试名、命令、报告路径）；本表状态列只写「达标/部分 + 证据链接」，禁止口头宣称有证据。  
> **依赖阶段**：标明主要靠哪些 Phase；未做对应 Phase 则不应标「达标」。

#### 状态「部分」写法规范（防长期挂账）

| 允许 | 禁止 |
|------|------|
| `部分` + **未达标原因** + **剩余 Phase** + **预计里程碑（M*）** + 证据链接 | 只写「部分」二字 |
| 例：`部分 — resume_session 仅 Pipeline；通用 ReAct 待 E；目标 M4；见 ARCHITECTURE_STATUS#…` | `部分`（无原因/无剩余/无里程碑） |

> 「部分」**不等于**「已实现」。§6 DoD「To-Be 未完成项不得写成已实现」仍适用：部分完成只能标「部分」并附上表四要素。

#### 总判据（一句话）

| 期待总目标 | 达标时系统像什么 | 未达标时仍像什么 |
|------------|------------------|------------------|
| Agent 语义可调度、可恢复、可隔离；算力与双手可替换供给 | **操作系统式运行时**（语义内核 + 基板） | **厚平台里塞了很多 Agent 能力** |

#### 七维质变 ↔ 对照检查

| ID | 质变维 | 现在（基线） | 期待（达标） | 主要 Phase | 可操作对照（如何证明） | 状态 |
| ---- | -------- | -------------- | -------------- | :----------: | ------------------------ | :----: |
| Q1 | **失败与运维** | 长任务绑常驻进程；挂了偏 pet；对外 resume 有死路径 | Session 外置；worker cattle；可 `resume_session` 续跑 | B, E | ① B0 已修死路径；② 杀 worker 后仅凭 `session_id` 续跑；③ 同 session 无双写损坏 | 部分 — B0+E2+redis-force+local-redis+redis-cluster+**redis-replica-min**；跨机生产 Cluster 仍待；见 STATUS#Q1 |
| Q2 | **失败域三分** | 沙箱/工具挂易拖死脑或难归因 | Hand 死 ≠ Brain 死；错误回传模型可重试 | C, G | ① 杀沙箱进程 core 仍在；② 诊断能标 `sandbox_dead` / hand 域 | 部分 — C/G；kill-hand+G-panel+local-real-host+**ci-host-min**（ubuntu-latest）；专用物理机仍待；见 STATUS#Q2 |
| Q3 | **层边界** | Harness 偏厚；设备实现易挤内核旁 | infra=基板供给；Harness=语义+syscall | A, C, F | ① Exec API 在 infra；② 守卫覆盖 **SDK + subprocess docker/bwrap/seatbelt + `os_sandbox` import**（非仅禁 Python SDK）；③ 换模型/GPU 不改 Loop 语义；④ A2 调用点清单清零或 wrap | 部分 — C1+C5②；**F1..F5+F2-1..177**+f1-unlisted-gate-min+**F5-remeasure-q6-erm**（非整季）；季起算 2026-11-30；见 STATUS#Q3 |
| Q4 | **上下文真相** | 进度散落多 store；压缩与恢复缠在一起；**对外 resume 有死路径** | 统一 Session 事件面；压缩只影响 window；对外 resume 可跑通 | B | ① `get_events` 可切片；② 压缩后日志仍在；③ HITL/graph resume 兼容；④ **先修** `resume_from_checkpoint`→`_load_pipeline_state` 死路径后再测 B-Hard | **达标** — B0–B6+B-Hard+B3+mw/mp/mh+dual-home-min+conversations/policy/quota note；物理双机/生产 Cluster **非①–④硬条件**；见 STATUS#Q4 |
| Q5 | **安全结构** | Gate 为主；env 剥离面窄；secrets 可回退 env；存在明文 key 落库面 | 密钥默认不进沙箱；handle/vault proxy；禁明文落库与宽 env 回退 | D-min → D-vault | ① **D-min** 达标可宣称 Q5「部分」；② **D-vault**+出站 proxy 后可达标；③ 禁只查 env 假完成 | 部分 — D-min+D-vault-1..6（TLS-min）；生产 HA/企业 CA 仍待；见 STATUS#Q5 |
| Q6 | **供给与成本** | **As-Is：纯对话默认不建沙箱**（仅 `stage.sandbox=True` 才 `create_sandbox`）；缺的是 infra provision / 远程 hand / TTFT | lazy provision + 远程 hand + TTFT 可测 | C | **金路径（硬）**：首轮不 provision → 首次 tool/exec → infra `provision` → **远程 hand**（最小定义见 Phase C）→ 首 token TTFT 前后对照 | 部分 — …+forbid-embedded-override-min+**production-handle-not-embedded-min**；见 STATUS#Q6 |
| Q7 | **扩展形态** | 多 Agent 有，但仍偏单机叙事 | many brains / many hands 有接口 | C, E | **金路径（硬）**：父 session 派生子 run → 子 **独立** session → 父 `resume_session` 后得子摘要 + **parent→child 事件边**；禁止用 `shared_session` 冒充本金路径 | 部分 — E3+…+parallel-host-ids-min+**sequential-host-ids-min**；见 STATUS#Q7 |

#### 明确「达标 ≠ 变成这些」

| 不要期待 | 原因 | 对照时如何自检 |
| ---------- | ------ | ---------------- |
| 变成 Anthropic 托管云产品 | 本仓是企业运行时 + 治理超集 | 仍有 PolicyGate/评测/租户/工厂 |
| 自动「更懂业务」 | 内核应变薄，业务在 apps/platform | FDE/本体/数字人未要求进内核 |
| 一夜删光厚子系统 | F 持续瘦身，质变先靠 B/C/D | 允许内核仍厚，但 Q1–Q5 已可测 |
| 砍掉治理换「像文章」 | 治理是优势 | CAPABILITIES/门控/记忆层次仍在且可测 |

#### 分阶段「最小可宣称质变」

| 里程碑 | 至少点亮 | 对外可说的质变一句话 |
| -------- | ---------- | ---------------------- |
| M1 = A+B 完成 | Q4 达标；Q1 部分 | 「有可询问的 Session 真相，关键管线可 resume_session」 |
| M2 = M1+C | Q2、Q6 达标；Q3 部分 | 「手可独立死活、可按需供给」 |
| M3 = M2+D-min（+可选 D-vault） | Q5 至少「部分」（D-min）；D-vault 完成后可「达标」 | 「最小安全基线已落地；vault 按能力另估」 |
| M4 = M3+E+G | Q1、Q7 达标；Q2 归因完整 | 「brain cattle + 失败域可观测」 |
| M5 = F 持续 | Q3 见下方退出条件 | 「Harness 机制内核，设备实现不回流」 |

> 宣称「规划整体达标」：Q1–Q7 均为 `达标` 且附证据；并满足下文 §6 验收总册。  
> **M5 与整体达标**：M5 默认表示「F 持续推进」；**不**因开启 F 就承诺 Q3/整体已达标。Q3 退出条件见下。

#### M5 / Phase F 季度 ratchet（防「持续」变口号）

| 指标（每季复测，写入评审纪要） | 方向 | 说明 |
| -------------------------------- | :----: | ------ |
| Harness 内「设备实现嫌疑点」数量（A2 清单延续） | ↓ | `os_sandbox`/runner/直连 SDK 等；move/wrap 后应下降 |
| 领域旁路候选未迁出数（F1 allowlist 外的命中） | ↓ | 见 §3.3 Phase F 准入 allowlist |
| 架构守卫新增/收紧规则数（infra↛harness、禁容器 SDK 等） | ↑ 或持平有效 | 规则失效=倒退 |
| Q3 状态 | 见退出条件 | 禁止无证据写「持续改善中」 |

**Q3 退出条件（转「达标」）**：下列**同时**成立——① F1 allowlist **外**命中数连续 **两季为 0**；② A2 设备嫌疑点全部 **move/wrap** 完成并有证据。否则 Q3 最多标「部分」（须带四要素），M5 明确为「F 持续、不承诺整体达标」。  
**「季」起算**：**从 F1 allowlist + 迁移候选表经评审归档之日**起算的复测周期（与 M5 ratchet 表同一节奏，约 90 天或团队约定窗）；**不是**自然日历季，也不是 A2 清零日。起算日写入 F1 归档纪要。

---

### 0.2 评审吸收索引（细节以正文为准，避免与 §7 双写）

> **维护约定**：风险细节与缓解只维护 **§7**；本节仅保留「已吸收 ↔ 正文锚点」。改缓解措施时改 §7，再视需要更新本表锚点。

| 轮次 | 要点 | 正文锚点 |
| ------ | ------ | ---------- |
| v1.2 | 评分非基线；A 两门；B-Hard；F allowlist；M5 ratchet；Q7 金路径；物理/供给侧列名；§0.1/§3.2 To-Be | §1.5.1 · §3.3 A/B/F · §0.1 · §7 |
| v1.3 | §2 To-Be；B 进度清单；「部分」四要素；C5 二选一；D 扩面；E3 默认独立+可显式共享；Q3 退出；证据归档；A4↔taxonomy | §2 · Phase B/C/D/E · §0.1 · §7 |
| v1.4 | **代码核对纠偏**：Q6 假门槛；C5/守卫盲区；resume 死路径；D 基线；A4 合并；wake 命名；E3；DoD ratchet | §0.1 Q* · §0.4 · Phase B/C/D · §6 · §7 |
| v1.5 | **评审收口**：锚点复核；B0 独立缺陷；Q6 金路径；D-min/D-vault；A0-6 M2；ratchet；承诺边界；§2.2/2.3 To-Be | §0.2 A0 · §0.3 · §0.4 · Phase C/D · §6 · §7 |
| v1.6 | **A0 纪要细节**：签字=行号+语义；远程 hand 最小定义；D-min-5 实现选型；B0 非小朱回归；DoD 不以全绿为门槛；baseline 路径；M2 复核人；「季」起算 | A0 · Phase B/C/D/F · §6 · §7 |

**本规划可作为 Phase A0 签字基线（须先完成 A0；B0 独立缺陷先行合入）。**

#### A0 启动清单（开工前，写入独立评审纪要/ADR；勿只写在 draft 正文）

| # | 必做 | 说明 |
| --- | ------ | ------ |
| A0-1 | 提交本报告 + `glossary.md` + `plans/README` 登记 | 未入库则「基线」在仓库层面不成立；纪要模板见 [`harness-os-infra-managed-agents-a0-review.md`](./harness-os-infra-managed-agents-a0-review.md) |
| A0-1b | **§0.4 锚点复核**附入库/纪要 | **签字范围 = 行号存在 + 该锚点支撑的 Q 判据语义结论成立**（不只是 grep ✅）；语义不成立则回退对应 Q 判据；勾选见 A0 纪要 §2.1 |
| A0-2 | 批准落到**独立评审纪要**签字 | §0.3 不能代替签字；以 [`…-a0-review.md`](./harness-os-infra-managed-agents-a0-review.md) 签字栏为准 |
| A0-3 | §2 To-Be；B 进度判定清单；「部分」四要素；C5 二选一 | 沿用 v1.3 |
| A0-4 | **命名**：Session 续跑 API 禁用裸名 `wake` | 与 `wake_scheduler` / `wake_agent` 冲突；建议 `resume_session`，glossary 已同步 |
| A0-5 | **在 `ARCHITECTURE_STATUS.md` 建 Q1–Q7 证据骨架** | 否则 §0.1「归档到对应条目」无锚点 |
| A0-6 | 新能力优先**内部符号**；**M2 强制复核** | 复核人：**CAPABILITIES owner + 模块 owner 共同签字**；未升级须在 `ARCHITECTURE_STATUS` 标「内部符号，非 CAPABILITIES」 |
| A0-7 | 确认 E3 语义 | **默认独立 session**；共享仅 `shared_session=true`（与 Q7 金路径不混用） |
| A0-8 | **B0 开独立缺陷单并先行修复合入** | **不等** Phase B；合入须附 **≥1 条非小朱/现有 Pipeline resume 回归证据**，防修好一处弄坏别处 |
| A0-9 | D 拆 **D-min / D-vault**；DoD ratchet；**D-min-5 实现选型** | baseline SSOT：`scripts/baselines/architecture_guard_baseline.txt`（由 `architecture_guard.py` 消费）；变更须 PR 评审+理由；**D-min-5** 在纪要选定：应用层 proxy 拒绝 / 网络命名空间策略 / 宿主防火墙——未选型不得开 D-min |

**须写入独立评审纪要（v1.6）**：A0-1b 签字范围（行号+语义）· A0-8 B0+非小朱回归 · A0-9 D 拆段 + D-min-5 选型 + baseline 路径 · A0-6 M2 复核人 · §0.3 里程碑承诺边界。  
**Phase 启动时再收口**：远程 hand 最小定义（已写入 Phase C，C 启动核对）· Q3「季」起算（F1 归档时写死）。

---

### 0.3 批准结论（v1.6）

**v1.5/v1.6 正确、合理，达到「可批准进入 Phase A0」质量。**  
前提：完成 **§0.2 A0**（含 A0-1b 语义签字）；**B0 独立缺陷先行合入并附回归证据**，再测 B-Hard/Q4。  
Phase 顺序：**A0 → A →（B0 可并行/抢先）→ B → C 与 D-min 可并行 → D-vault 另估 → F 持续**。

**里程碑承诺边界（防 KPI 误读）**：

| 层级 | 性质 |
| ------ | ------ |
| **M1–M4** | **承诺里程碑**（有 DoD / Q 对照） |
| **M5 / F** | **持续改进**；不因开启 F 宣称 Q3/整体达标 |
| **Q1–Q7 全部达标** | **方向性目标，不设承诺日期**；「规划整体达标」可能长期不可宣称 |

---

### 0.4 代码核对纠偏（2026-11-30；v1.5 锚点复核）

> 下列为对照仓库 As-Is 后对报告基线的修正；**证据优先于上一版叙述**。  
> **复核状态**：本版已对下列锚点做只读 grep 复核（见「复核」列）。  
> **A0-1b 签字范围**：**行号存在 + 语义结论成立**（例：确认 conversational / 非 `stage.sandbox` 路径无旁路 `create_sandbox`；确认 `_load_pipeline_state` 确无定义且路由可达）。仅 grep ✅ **不够**。

| # | 纠偏 | 代码锚点（核对） | 复核（2026-11-30） | 正文对策 |
| --- | ------ | ------------------ | -------------------- | ---------- |
| 1 | Q6「纯对话零沙箱」是**假门槛** | `pipeline_engine.py:847` `if getattr(stage, 'sandbox', False):` 才 `create_sandbox` | ✅ 命中 | Q6→C 金路径：lazy provision + 远程 hand + TTFT |
| 2 | 「禁容器 SDK」会**空过** | `exec_drivers/docker.py:49+` subprocess `docker`；`sandbox.py`/`local.py`/`core_facade.py` import `os_sandbox` | ✅ 命中 | C5/守卫纳入 CLI+`os_sandbox`；A2 列全调用点 |
| 3 | Pipeline resume **死路径** | `pipeline_engine.py:3024/3033` 调 `_load_pipeline_state`；**全仓无 `def`**；`pipeline_execution.py:635` 已暴露 | ✅ 无定义 + 路由暴露 | **A0-8/B0 独立缺陷先行**；修完再 B-Hard |
| 4 | D 安全基线不全 | `sandbox.py:83-87` 仅三前缀；`secrets_manager.py:111` `os.getenv` 回退；`adapter_manager.py:25/203` 明文 `api_key` | ✅ 命中 | **D-min** 先清；**D-vault** 按新建估工；CredentialPool ≠ vault |
| 5 | Error taxonomy **非从零** | `infra/exceptions.py:14 InfraErrorCode`；`core/exceptions.py:29 CoreErrorCode`；`FailoverReason` | ✅ 命中 | A4 = 合并并真正使用 |
| 6 | `wake` **命名冲突** | `scheduler/wake_scheduler.py`、`monitoring/wake_agent.py` | ✅ 文件存在 | A0-4 `resume_session`；glossary 已区分 |

---

## 1. 分析报告

### 1.1 传统操作系统：能力维度

操作系统本质：把物理资源**虚拟化**为稳定抽象，并在多主体间**安全、公平、可恢复**地仲裁。

#### 1.1.1 十二个一级维度

| # | 维度 | 经典抽象 | 失败时必须保证 |
| --- | ------ | ---------- | ---------------- |
| D1 | 进程与生命周期 | process、PCB | 可杀、可等、状态可解释 |
| D2 | CPU / 算力调度 | scheduler、cgroup | 可抢占/可取消，不饿死系统 |
| D3 | 虚拟内存 | MMU、page、ASID | 地址空间隔离；OOM 有策略 |
| D4 | 持久存储 | VFS、journal | 崩溃后一致或可恢复 |
| D5 | 设备 / 驱动 | device、ioctl | 设备挂 ≠ 内核挂 |
| D6 | 系统调用 ABI | syscall table | 语义稳定、可审计 |
| D7 | IPC / 同步 | pipe、socket、port | 关键同步语义不丢 |
| D8 | 安全与隔离 | UID、ACL、capability、ns | 最小权限；机密不出界 |
| D9 | 网络 | socket、netif | 背压、超时、隔离 |
| D10 | 资源配额 | ulimit、cgroup、quota | 超限可拒可降 |
| D11 | 可观测与调试 | dmesg、perf、ETW | 能区分内核/驱动/用户态 |
| D12 | 启动与崩溃恢复 | init、CRIU、fsck | 可冷启、可从一致点续 |

#### 1.1.2 三种 OS 气质（标尺）

| | Linux | Windows NT | macOS XNU |
| -- | ------- | ------------ | ----------- |
| ABI | Never break userspace | Win32/NT 长期兼容 | Framework 层兼容 |
| 隔离 | ns/cgroup/seccomp | Token / AppContainer | Seatbelt / TCC |
| 气质 | 机制 > 策略 | 一体化厚平台 | 安全与体验优先 |

**对 aiPlat 的启示**：ABI 学 Linux；对象/句柄学 NT；默认沙箱与密钥学 macOS。

### 1.2 Agent 时代同构（语义资源）

宿主机仍由真 OS 管物理 CPU/RAM；Agent 层多出**语义资源**：

| 传统 | Agent 语义对应 | 计量单位（例） |
| ------ | ---------------- | ---------------- |
| CPU | 模型推理步、Agent run 调度 | token、步数、墙钟、并发 brain |
| 内存 | context window + Memory 层次 + session 外置日志 | token、事件偏移 |
| 磁盘 | checkpoint、artifact、execution 语义状态 | run/stage/版本 |
| 设备 | Hands：Tool / MCP / Sandbox | tool call、sandbox 实例 |
| 电源/配额 | token 预算、费率、RPM、租户限额 | budget、circuit |

> **重要纠偏**：上表是「维度」，不是「全部由 Harness 实现」。物理供给多在 **infra**；Harness 做语义仲裁与 syscall。

### 1.3 为什么需要「两层」——以及为何传统 OS「看起来没有」

| 说法 | 更准确 |
|------|--------|
| 「我们发明了双 OS」 | **基板平面 + Agent 运行时内核**（命名避免抢「OS」品牌） |
| 「传统 OS 没有分层」 | 传统 OS 分层在硬件侧；资源单位一变就会长出第二层 |

历史对照：Hypervisor、Container、JVM、浏览器进程模型、Wasm runtime——都是「新资源单位」上的类 OS。  
**Token / context / tool call** 不是 POSIX 对象，不能也不该塞进 Linux 内核；正确位置是用户态 runtime（Harness）+ 下面的模型/沙箱基板（infra）。

**结论**：两层观点**方向正确**；应表述为 substrate vs runtime kernel，而非两个平级桌面 OS。

### 1.4 Anthropic Managed Agents 文：按 OS 维度解读

来源：[Scaling Managed Agents with stable interfaces](https://www.anthropic.com/research/managed-agents)

核心主张：虚拟化三个稳定接口——

| 接口 | 含义 | 关键 API 意象 |
| ------ | ------ | ---------------- |
| **Session** | 外置、只追加、可询问的事件真相 | 文：`getSession` / `getEvents` / `emitEvent` / `wake` → 本仓规划名 **`resume_session`** |
| **Harness (Brain)** | 调模型 + 路由工具；可 cattle | 无本地必活状态 |
| **Sandbox (Hands)** | 执行环境；统一调用 | `execute(name,input)→string`、`provision` |

其他要点：

- 反 pet：session+harness+sandbox 同容器 → 丢会话、难调试、难接 VPC。  
- Session ≠ context window；压缩策略在 harness，完整日志在 session。  
- 凭证结构性不进 sandbox（vault / proxy / clone 注入 remote）。  
- Many brains / many hands；lazy provision → TTFT 改善（文称 p50~60%、p95>90%）。  
- Meta-harness：意见在接口形状，不在具体 harness 实现。

### 1.5 aiPlat 定位与 As-Is（Harness 为主）

| 层 | 仓 / 位置 | 角色 |
| ---- | ----------- | ------ |
| Layer 0 | `aiPlat-infra` | 模型目录、LLM/Embed/… 客户端、容量与健康 |
| Layer 1 内核 | `aiPlat-core/core/harness` | 执行循环、syscall、门控、上下文语义、恢复契约 |
| Layer 1 用户态 | `core/apps`、engine agents/skills | 业务 Agent/Skill/Tool 实现 |
| Layer 2 | `aiPlat-platform` | API、租户、治理产品、CoreFacade 入口 |

文档自定位：Harness 是「AI 运行时内核 / 操作系统」，解决**任务如何被执行**，禁止下沉领域回答策略（见 `aiPlat-core/docs/harness/index.md`）。

#### 1.5.1 与文章 / 传统 OS 对照（摘要）

> **讨论触发器，不是验收基线。** ● 评分为作者对 As-Is 的直觉对照，不同评审人可给出不同分数；**精确现状以代码与 `ARCHITECTURE_STATUS.md` 为准**，达标以 §0.1 证据为准。

评分：●●● 一等公民 · ●● 有但不统一 · ● 局部 · ○ 缺  

| 维度 | Managed Agents | aiPlat Harness As-Is | 物理/供给侧（非语义配额） |
| ------ | ---------------- | ---------------------- | --------------------------- |
| D1 进程/生命周期 | ●●● resume_session | ●● run/pipeline/HITL/graph；对外 `resume_from_checkpoint` **死路径**（§0.4） | — |
| D2 算力调度 | ●● lazy brain | ●● purpose 选模、预算、FanOut | 模型实例/GPU 在 **infra**；**run token 预算在 Harness** |
| D3 上下文 | ●●● session⊥window | ●●● 四层记忆 + 压缩 + ContextBus | 推理显存在 infra；装配语义在 Harness |
| D4 耐久真相 | ●●● append-only log | ●● 多 store + checkpoint | 存储引擎 |
| D5 Hands | ●●● execute+provision | ●● syscall/MCP + 可选 os_sandbox | **应**在 infra |
| D6 ABI | ●●● 稳定接口 | ●●● `sys_*` 契约方向 | — |
| D7 IPC | ●● hand 可传递 | ●● handoff / bus / subagent | — |
| D8 安全 | ●●● creds out | ●● PolicyGate + 可选 sandbox | vault 实现在 infra；Gate 在 Harness |
| D9 远程/VPC | ●●● brain⊥位置 | ● 未成 hand 供给模型 | infra runner |
| D10 配额 | ●● lazy 成本 | ●●● run/工具描述预算、熔断 | 集群/RPM 在 infra；**run 语义配额在 Harness**；产品配额在 platform |
| D11 可观测 | ●●（文强调痛点） | ●●● trace/span/receipt/治理 | 基板指标在 infra；syscall/run 在 Harness |
| D12 失败域 | ●●● 三分 cattle | ●● Pipeline 有恢复面但对外 resume **死路径**；通用 ReAct 更弱 | 沙箱生命周期 infra |

**气质**：规约偏 Linux 机制/策略分离；实现体量偏 NT/XNU 厚内核；生产沙箱 fail-closed 偏 macOS（进行中）。

#### 1.5.2 已有优势（对齐文章时不要砍）

- 统一 syscall 方向与「不可绕过」规约、CoreFacade 入口。  
- PolicyGate / 审批 / PII / 完成回执等企业治理。  
- 记忆层次与压缩、prompt cache 约束、选模中心化（`best_model_for_purpose` → infra）。  
- Pipeline/graph 恢复面与可观测治理（**注意**：对外 `resume_from_checkpoint` 现为死路径，见 §0.4；优势不等于金路径已通）。

#### 1.5.3 相对文章的真缺口

1. **统一 Session 事件真相源**（可切片、可 `resume_session`）不足，多存储分裂；对外 `resume_from_checkpoint` 另有死路径（§0.4）。  
2. **Brain / Hands / Session 独立失败域**未默认成立（部署上仍偏 pet）。  
3. **Hands lazy provision / 远程 cattle** 弱（`os_sandbox` ≠ 环境生命周期对象）。  
4. **凭证结构性出执行域**未成默认（门禁为主；另有明文落库/env 回退面，见 §0.4）。  
5. Harness **过厚**：领域旁路易挤占「机制内核」边界；守卫若只禁容器 SDK 会空过 CLI/`os_sandbox`。

---

## 2. Harness × infra：整合、分工、配合（目标架构）

> **§2 整体为 To-Be 目标形态**（含 §2.1–§2.4）。未实现前**不得**作为 `AIPLAT_CAPABILITIES.md` 依据，也不得省略限定语宣称「已分层完成」。引用分工表/时序图时须保留本句。

### 2.1 关系公式

```
Agent/Skill（用户态）
    ↓ 仅 sys_*
Harness（语义内核：仲裁、门控、上下文、session 契约）
    ↓ 仅 Adapter / bridge 能力契约
infra（基板：模型、连接、存储引擎、沙箱 runtime、健康容量）
    ↓
真 OS / GPU / 云 API / 容器
```

- 依赖：**Harness → infra**；infra **禁止**依赖 harness/agent/业务。  
- platform：鉴权与产品入口；身份注入后，权限裁决仍归 PolicyGate（单次检查铁律）。

### 2.2 分工表

> **（To-Be）未实现前不得作为 CAPABILITIES 依据；禁止单独截图表格冒充 As-Is。**

| 领域 | infra 拥有 | Harness 拥有 | 交接物 |
| ------ | ------------ | -------------- | -------- |
| 算力 | 目录、加载、健康、provider 客户端 | purpose、步预算、取消、只升不降 | `model_id` + generate/stream |
| 上下文物理 | 显存/KV、向量内存 | 装配、压缩、会话逻辑隔离 | messages / embed 请求 |
| 存储 | 引擎、连接、路径约定 | event/checkpoint **语义**、`resume_session` 序 | store API |
| Hands | provision/execute/teardown、网络策略 | 是否调用、参数、权限、错误回传 | `execute→result` |
| 密钥 | vault、proxy、clone 注入 | 禁止明文进 prompt/tool | opaque handle |
| 配额 | 实例槽、provider RPM | run token、降级策略 | 类型化 capacity 错误 |
| 可观测 | 模型/GPU/连接指标 | syscall/run/stage、reason | 共用 `trace_id`/`run_id` |

**口诀**：换厂家/GPU → 只动 infra；换 Agent 业务/压缩/HITL → 只动 Harness/apps。

### 2.3 配合时序（目标）

> **（To-Be）下列时序为规划目标，非当前调用链；未实现前不得作为 CAPABILITIES 依据。**

```
platform 鉴权 → CoreFacade
Harness: resume_session/建 session → 预算与门控
Harness: 问 infra catalog → 选模
infra:   generate / stream
Harness: tool 决策 → PolicyGate
infra:   sandbox.execute（按需 provision）
Harness: observe → emitEvent → 继续或结束
```

失败：infra 返回类型化错误；Harness 映射为模型可见错误并执行 `failure_strategy`。  
恢复：infra 保证能力再可达；Harness 保证从 session 语义点续跑。

### 2.4 跨层契约焊缝（To-Be 清单）

| 契约面 | 状态意向 | 说明 |
| -------- | ---------- | ------ |
| Capability Catalog | 加强 As-Is | 唯一模型/能力目录在 infra |
| Inference API | As-Is 较强 | `Infra*Adapter`；禁止 core 直连 SDK |
| Exec Environment API | **缺口** | provision / execute / teardown |
| Secret Handle API | **缺口** | session 级 handle，不明文回传 |
| Error Taxonomy | **合并加强 → A4** | 非从零：合并 `InfraErrorCode` / `CoreErrorCode` / `FailoverReason`；A-决议后强制生产路径使用；禁第三套枚举 |
| Trace Join | 加强 As-Is | 基板与 syscall 事件可关联 |
| Session Event API | **缺口** | emit / getEvents(slice) / `resume_session`（文称 wake） |

---

## 3. 详细优化方案

### 3.1 原则（强制）

1. **机制在 Harness，策略/业务在 apps 与配置**（Linux 边界纯度）。  
2. **供给在 infra，语义在 Harness**（两层不抢权）。  
3. **接口稳定优先于实现搬家**（先契约与适配，再搬代码）。  
4. **保留企业治理超集**；不对齐文章就删 PolicyGate/评测。  
5. **最小改动面**：一阶段一失败域；禁止「先堆内核以后再搬」。  
6. **新建公共符号**必须同步 CAPABILITIES + `capability_registry.yaml`，且有非测试 caller。  
7. 宣称完成前走缺陷门禁（defect-gate）。

### 3.2 目标架构（To-Be 简图）

> **To-Be。** 下图为**目标形态**，未实现前**不得**作为 CAPABILITIES 宣称或「已分层完成」的证据；引用时须保留本限定语。

```
┌─────────────────────────────────────────────────────────┐
│ platform：JWT/租户、API、治理 UI、CoreFacade 触发          │
└───────────────────────────┬─────────────────────────────┘
                            │
┌───────────────────────────▼─────────────────────────────┐
│ Harness runtime kernel                                   │
│  Session API │ Loop/Pipeline │ Gates │ Context assembly │
│  sys_llm / sys_tool / sys_skill / sys_file / …           │
└─────────────┬─────────────────────────┬─────────────────┘
              │ Inference/Catalog         │ Exec/Secret
┌─────────────▼─────────────┐ ┌─────────▼─────────────────┐
│ infra Model & Data plane  │ │ infra Exec plane            │
│ ModelManager / LLMClient  │ │ Sandbox provision/execute   │
│ Embed/Rerank/Audio/OCR    │ │ Vault proxy / 出站策略       │
└───────────────────────────┘ └───────────────────────────┘
```

### 3.3 阶段路线图

#### Phase A — 契约与边界冻结（工期以评审排期为准；非 1–2 周承诺）

**目标**：写清「谁拥有什么」，停止缺口扩大。拆成两门，**两门都过才算 A 完成**。

##### A-盘点（门 1）

| 动作 | 产出 | 验收 |
| ------ | ------ | ------ |
| A2 盘点 Harness 内「设备实现」嫌疑点 | **全调用点**：见 [`harness-os-infra-phase-a-inventory.md`](./harness-os-infra-phase-a-inventory.md) §A2（15 项） | 每项 keep / wrap-to-infra / move；**漏列=守卫盲区** |
| A3 盘点 Session 真相源 | 同上 §A3；B0 死路径 **已修** | emit 候选 + 旁路写点 |
| A4 Error taxonomy | 同上 §A4 合并草案；**禁止**再造第三套枚举 | 草案可评审；A-决议后接线 |

##### A-决议（门 2）

| 动作 | 产出 | 验收 |
|------|------|------|
| A1 职责矩阵评审决议 | [`harness-os-infra-phase-a-resolution.md`](./harness-os-infra-phase-a-resolution.md)（**已批准** 2026-11-30） | infra 无 Agent 语义；Harness 无设备实现终态 |
| A4 定稿（可随决议微调） | 同上 §3.3（字段名已定） | **已签字**；允许开 B/C |

**非目标**：大搬家、改 Agent 行为、宣称 Managed Agents 已对齐。  
**时间**：盘点与跨仓扯皮可能长于直觉估计；**禁止**把「1–2 周」当对外承诺。

#### Phase B — Session 事件面（P0）

**目标**：耐久真相可询问；`resume_session` 语义统一（对齐文章 wake；D4/D12）。  
**执行难点**：门面收敛是本规划最大落地风险——必须防「又一个平行 store」。

| 动作 | 说明 |
| ------ | ------ |
| B1 定义 `SessionEvent` 最小 schema | 类型、序号、run_id、timestamp、payload 摘要；append-only；**同批**产出「进度写入判定清单」（下表） |
| B2 单一写入门面 | `emit_session_event`；Pipeline/Loop/syscall 关键节点接线（先关键路径） |
| B3 `get_events(session_id, offset, limit)` | 支持切片；压缩**不得**删除 log，只影响送入模型的视图 |
| B4 `resume_session(session_id)` 语义（A0-4 定名；禁与 wake_agent 混名） | 加载事件尾部 + 业务 checkpoint；无状态新 worker 可续；**前置**：修复 `resume_from_checkpoint` 死路径 |
| B5 与现有 store 关系 | 优先 **门面收敛** 而非立刻删库；旧 API **适配到门面**（禁止旁路直写进度） |
| B6 旁路守卫 | 按「进度写入判定清单」扫描；白名单 = 门面；报出违规调用点 |

**进度写入判定清单（B1 强制产出；B6/B-Hard 依此实现）**

| 算「进度写入」（须经门面） | 不算（可直写，但不得伪装成阶段进度） |
| ---------------------------- | ---------------------------------------- |
| stage 开始/完成/失败、`_current_stage_idx` 推进 | 纯遥测/metrics 计数器 |
| HITL pause/resume 决策落点 | 临时缓存、无关业务的 debug 日志 |
| checkpoint 语义快照（供 `resume_session`） | 与恢复无关的文件旁路缓存 |
| run/phase 状态机跃迁字段 | 非进度元数据（展示用副本且声明非权威） |
| 「阶段完成」类事件总线消息（若会驱动恢复） | 明确 `non_progress=true` 且不参与续跑 |

> 判定原则：凡影响 **`resume_session` 从哪一步继续** 或 **对外宣称阶段已完成** 的写入 = 进度。经事件总线**间接**写进度仍算进度，须最终经门面或适配器。清单可在 A3 旁路写点上细化，B1 定稿。

**验收（硬）**：

- **B0（前置硬门 = A0-8 独立缺陷）**：`resume_from_checkpoint` 可加载状态并续跑（补齐 `_load_pipeline_state` 或等价）；对外路由不再指向死方法。**须独立缺陷单先行合入，不等 Phase B 启动**；合入附 **≥1 条非小朱/现有 Pipeline resume 回归证据**；未修不得宣称 B-Hard/Q4 金路径通过。  
- **B-Hard**：金路径上命中「进度写入判定清单」的写入 **必须**经 Session 门面；守卫按清单列旁路且 **无新增违规**（ratchet，非神话「全绿」）；**无清单则 B 不算开始验收**；有旁路则 **B 不算完成**。  
- 人为杀掉 Pipeline worker 后，仅凭 session_id `resume_session` 续到下一 stage。  
- 故障注入：可区分「卡在 llm / tool / 策略」。  
- 回归：HITL resume、graph resume 不破。

**风险**：多写入点遗漏 → B6 + B-Hard；死路径当金路径 → B0；缓解失败则停止宣称 Q4 达标。

#### Phase C — Exec Environment 沉到 infra（P1）

**目标**：Hands cattle；Harness 只认 `execute`（对齐文章 D5/D9）。

| 动作 | 说明 |
| ------ | ------ |
| C1 infra 增加 Exec/Sandbox 能力面 | `provision(spec) → handle`；`execute(handle, name, input) → result`；`teardown(handle)` |
| C2 Harness `sys_tool_call` / 代码执行路径 | 经 Adapter 调 infra；本地 dev 可「嵌入实现」但 API 同构 |
| C3 lazy provision | 首 token 前不强制建沙箱；首次需要手时再 provision（对齐 TTFT 逻辑） |
| C4 沙箱死亡 | 返回 `sandbox_dead`；Harness 当 tool error；按需 provision 新 handle |
| C5 执行隔离迁出 | **结 C 二选一**：① 生产路径 **不再直 import** `os_sandbox` / 不再直调 docker CLI（经 Exec Adapter）；**或** ② 标 deprecated + 迁移 issue，且守卫禁**新增**直 import/CLI。A2 须列全调用点（含 `execution/sandbox.py`、`exec_drivers/docker.py`、`core_facade`） |

**远程 hand 最小定义（Q6/C 验收用语）**：执行发生在 **core 进程所在主机之外**，经 **infra handle** 调度，结果回传**不依赖**本机本地子进程（本地 bwrap/seatbelt/docker CLI 直调 **不算**远程）。MCP 远程执行、VPC runner、远程 sandbox 服务 — **任一满足上述最小定义即可**；C 启动时在夹具中写死选用哪一种。

**验收**：

- 杀沙箱进程 ≠ 杀 core 进程；Agent 收到可理解错误并可重试。  
- **Q6 金路径（硬）**：conversational session **首轮不** `provision` → **首次** tool/exec 触发 infra `provision` → **远程 hand**（上定义）经 handle 回结果 → 记录 **首 token TTFT**（同夹具 provision 前后对照，可复现）。  
- **不以**「纯对话零沙箱」为 C 完成条件（假门槛）。  
- 守卫：无新增 docker/bwrap/seatbelt/`os_sandbox` 直依赖违规 + ratchet 数字不升（**不以**全绿为完成条件）。  
- **C5 判据**：①或②成立且 A2 调用点可核对；否则 **C 不算完成**。

#### Phase D — 凭证出执行域（P1；拆两段防膨胀）

**目标**：结构安全，而非仅靠路径门禁（对齐文章 D8 + macOS 气质）。  
**拆分强制**：先结 **D-min** 再估 **D-vault**；禁止用「整段按新建 vault」拖死 M3。

##### D-min — 最小安全基线（先做；结段可宣称 Q5「部分」）

| 动作 | 说明 |
| ------ | ------ |
| D-min-1 环境消毒扩面 | 剥离前缀覆盖 A2 清单（不止 `AIPLAT_LLM_`/`OPENAI_`/`ANTHROPIC_`） |
| D-min-2 禁明文落库 | 消解/迁移 `adapter_manager` 等明文 `api_key` 列面 |
| D-min-3 禁宽 env 回退 | secrets 生产默认**禁止**宽 `os.getenv` 回退（缺库须显式 fail-closed 或配置） |
| D-min-4 文件挂载清理 | **不**挂载宿主机 `.env` / 常见凭据路径 |
| D-min-5 出站拦截（最小） | 沙箱直连敏感 API 被拒或失败（可先于完整 vault proxy）。**实现须在 A0-9 选型**：① 应用层 proxy 拒绝；② 网络命名空间策略；③ 宿主防火墙规则。未选型不得开做；若选型工期≈D-vault，可降为「D-min 可选 / 挪 D-vault」并在纪要注明 |
| D-min-6 PolicyGate | Gate 继续叠加；**不**替代后续 vault |

**D-min 验收**：① env；② 文件；③ 存储/回退（无明文列、无宽回退）；④ 出站拒直连（若 A0-9 未降级该项）；⑤ Gate。只查 env ≠ 达标。

##### D-vault — Secret Handle / vault 能力（按**新建**估工；结段后 Q5 可「达标」）

| 动作 | 说明 |
| ------ | ------ |
| D-vault-1 Secret Handle | tool/MCP 只持 `secret_ref`；infra proxy 取真实凭据 |
| D-vault-2 Git/仓库类 | 初始化时由 infra 注入 remote；Agent 不读 token 文件 |
| D-vault-3 出站 proxy 完整 | 经 proxy 的 MCP/Git 成功；绕过失败；CredentialPool ≠ vault |

**D-vault 验收**：Handle 不明文回传；clone/MCP 经 proxy；与 D-min 叠加仍过。

#### Phase E — Brain cattle 与 many brains（P2）

**目标**：Harness worker 无必活本地状态（对齐文章 D1/D2）。

| 动作 | 说明 |
| ------ | ------ |
| E1 Worker 无盘状态 | 进度只在 Session API；进程可随时撤 |
| E2 水平扩展 | 同 session 禁止双活 writer（租约/锁）；多 session 多 worker |
| E3 FanOut/Subagent | **默认**子 run 自有 session + parent→child 边 + 回父摘要；**轻量同步**子任务可共享父 session，但须显式 `shared_session=true` 且事件可追溯（禁止静默共享） |
| E4 与 daemon_jobs | 生成物托管继续走 platform/infra 侧；不把业务 daemon 逻辑塞进 Loop |

**验收**：

- 滚动重启 core worker 期间，进行中的金 session 可被其他 worker `resume_session`；无双写损坏。  
- **Q7 金路径（硬）**：父 session 派生子 run → 子**独立** session → 父 `resume_session` 后得子摘要 + 事件边可追溯（否则 Q7 不得标「达标」）。共享路径不得用来冒充该金路径。

#### Phase F — Harness 瘦身（持续；须季度 ratchet）

**目标**：厚内核 → 机制内核（机制/策略分离）。  
D1–D12 只是**维度标尺**，不是代码边界——F1 必须落到路径/符号。

| 动作 | 说明 |
| ------ | ------ |
| F1 准入 **allowlist** | 产出「允许留在 `core/harness/` 的路径/包/符号表」（例：`syscalls/`、`execution/loop`、`gates/`、`assembly/`…）+ **迁移候选表**；归档纪要写死 Q3「季」**起算日**（见 §0.1） |
| F2 迁出执行 | 按候选表逐项立项；禁止大爆炸；每项有非测试 caller 验证 |
| F3 文档 | **已结（2026-12-01）**：`harness/index.md` substrate vs kernel + MUST NOT；kickoff `…-f3-kickoff.md` |
| F4 守卫 | infra 禁止 import harness；core 禁止直连模型库；禁容器 **SDK + subprocess docker/bwrap/seatbelt + `os_sandbox` 直 import**（ratchet，非「全绿」神话） |
| F4 守卫 | **F4-min + F4-debt-1..5 已结（2026-12-01）**：`check_f4_layer_guards.py`；embedding/reranker/whisper/ocr→infra；baseline 仅 finetune；kickoff `…-f4-debt-5-…` |
| F5 季度复测 | **F5-min + F5-progress 已结（2026-12-01）**；满季退出须 season_day≥90；kickoff `…-f5-kickoff.md` |

**验收**：

- F1 两份表（allowlist + 迁移候选）经评审归档；无表不得宣称「F 已启动」。  
- 自检句：删光行业 Agent/Skill 后，Harness+infra 仍能跑「空 Agent + 工具回声 + `resume_session`」。  
- 季度 ratchet 至少一项指标可证下降或守卫收紧。

#### Phase G — 可观测与归因（与 B/C 并行）

| 动作 | 验收 |
|------|------|
| 每 syscall 带 `trace_id`；infra 调用回传基板 span | 一次失败能判定 session / brain / hand / provider |
| 治理面板或诊断：按失败域聚合 | 不再「只有 WS/日志糊成一团」 |

---

## 4. 优先级与依赖

```
A0（纪要 + 入库 + 锚点复核 + Q 骨架 + A0-6/9）
    ├── A0-8 / B0：独立缺陷单修 resume 死路径（可抢先合入，不等 B 启动）
    └── Phase A-盘点 → A-决议（两门）
            └── Phase B（Session + B-Hard；须 B0 已合入）
                    ├── Phase E（Q7 金路径）
                    └── Phase G（可观测）
            └── Phase C（Exec→infra + Q6 金路径）
            └── Phase D-min（最小安全）──（另估）Phase D-vault
            └── Phase F（allowlist + 季度 ratchet）
```

| 优先级 | 阶段 | 理由 |
| :------: | ------ | ------ |
| P0 | A0、A、**B0（独立缺陷）**、B | 无 session 则 cattle 假；死 resume 当金路径更假 |
| P1 | C、**D-min** | 失败域与最小安全；先落地再估 vault |
| P1′ | D-vault | 新建 vault/handle；**不**绑死 M3 必达「Q5 达标」 |
| P2 | E、G | 扩展与体验；Q7 金路径绑 E |
| 持续 | F | 准入表 + 季度 ratchet |

---

## 5. 明确不做什么（防范围膨胀）

| 不做 | 原因 |
| ------ | ------ |
| 复刻 Anthropic 托管产品形态 | 你们是企业运行时 + 治理超集 |
| 把 PolicyGate/评测/记忆删薄「为了像文章」 | 那是发行版优势 |
| 一次迁完所有 store | 先门面后收敛 |
| 让 infra 实现 HITL/Agent 阶段名 | 破坏 Layer 0 无知 |
| 在 Harness 再实现一套 ModelManager | 违反模型单一真相源 |
| 未接线的「未来 Exec API」空壳合入 | 违反接线完成度规约 |

---

## 6. 验收总册（Definition of Done）

优化「一段」可宣称完成，当且仅当：

1. 对应 Phase 验收表通过（含 E2E/契约测试）；B 须 **B0 已合入且附回归证据**（A0-8）。  
2. `py_compile` / 相关 pytest；架构守卫：**不以「全绿/零 ERROR」为完成条件**；以 **无新增违规 + ratchet 基线数字不升**为准。  
   - **「新增违规」判定**：对比 `scripts/baselines/architecture_guard_baseline.txt`（`architecture_guard.py` 消费的 SSOT）与本次 diff；**该文件变更须 PR 评审并写明理由**，禁止调高基线绕过「无新增」。相关 ratchet 文件（如 `engine_state_keys.txt`、`ruff_f821_baseline.json`）同规。  
3. 文档：As-Is 证据进 `ARCHITECTURE_STATUS` **Q1–Q7 骨架**；To-Be 未完成不得写成已实现；「部分」须四要素。  
4. 新 public API：CAPABILITIES + registry；优先内部符号（A0-6），**M2 由 CAPABILITIES owner + 模块 owner 共同签字**复核升级或标注「内部符号，非 CAPABILITIES」。  
5. 缺陷门禁回执（开 PR / push / 宣称完成时）。  
6. **质变对照**：更新 §0.1 Q*；达 M1–M4 核对承诺里程碑；M5 不代替整体达标。

---

## 7. 风险登记（唯一风险细节源；§0.2 只做索引）

| 风险 | 影响 | 缓解 | 正文锚点 |
| ------ | ------ | ------ | ---------- |
| 用坏 resume 当 B 金路径 | Q4/B-Hard 假通过 | **A0-8/B0** 独立缺陷先行修 + **非小朱回归** | Phase B · A0-8 |
| §0.4 仅 grep 未证语义 | Q 判据假成立 | A0-1b：**行号 + 语义结论**签字 | §0.4 · A0-1b |
| D-min-5 出站实现过重 | D-min 拖死 | A0-9 选型；过重则降级/挪 D-vault | Phase D · A0-9 |
| Session 门面变平行 store | 真相源分裂；Q4 假达标 | B-Hard + 进度判定清单 + B6 | Phase B |
| 「进度」定义过宽/过窄 | 误拦或漏拦 | B1 清单；总线间接写仍算进度 | Phase B |
| Q6 假门槛 / 「远程」理解不一 | C 假完成 | Q6 金路径 + **远程 hand 最小定义**（进程外+infra handle） | Phase C · Q6 |
| 守卫只禁 SDK 空过 CLI/`os_sandbox` | Q3/C5 假完成 | A2 全调用点；守卫覆盖 subprocess docker/bwrap/`os_sandbox` | Phase C · Q3 |
| D 整段按 vault 估工膨胀 | M3 拖死 | **D-min** 先结；**D-vault** 另估；CredentialPool ≠ vault | Phase D |
| A4 再造第三套错误码 | 分裂 | 合并 Infra/Core/FailoverReason 并接线使用 | Phase A · A4 |
| `wake` 命名踩现有模块 | 实现混乱 | A0-4：`resume_session` vs wake_agent/scheduler | A0-4 · glossary |
| E3 / `shared_session` 冒充 Q7 | Q7 假达标 | 默认独立；共享显式；金路径必须独立 | Phase E · Q7 |
| 内部符号永不升级 | CAPABILITIES 脱节 | A0-6：M2 **双 owner 签字**或 STATUS 标注 | A0-6 · §6 |
| baseline 调高绕过 ratchet | DoD 失效 | SSOT=`architecture_guard_baseline.txt`；变更 PR+理由 | §6 · A0-9 |
| 误以「全绿」为 DoD / 误读「禁止全绿」 | 无法推进或误伤 | **不以**全绿为完成条件；以无新增+数字不升为准 | §6 |
| Session 多源盘点低估工期 | A 拖期 | A 两门；工期以评审为准 | Phase A |
| Exec 迁 infra 伤 DX | 体验下降 | 同构本地后端；dev fail-open | Phase C |
| F/Q3 悬置 / 「两季」起算扯皮 | 永不结案或假达标 | Q3 退出条件；「季」= F1 归档日起复测周期 | §0.1 · F1 |
| 评分当基线 / 规划当契约 | 假宣称 | 讨论触发器；§2.2/2.3 To-Be 小字；批准用独立纪要 | §1.5.1 · §2 · A0-2 |

---

## 8. 参考与读序

| 文档 | 用途 |
| ------ | ------ |
| 本文 | 规划：分析 + 优化方案（**Phase A0 签字基线 v1.6**） |
| [`docs/reference/glossary.md`](../../reference/glossary.md) | **术语 SSOT**（Session/Brain/Hands、两层 OS、syscall…） |
| `docs/architecture/system-architecture-contract.md` | 跨层强制契约（改行为前先改契约） |
| `aiPlat-core/docs/harness/index.md` | Harness As-Is 定位 |
| `aiPlat-core/docs/ARCHITECTURE_STATUS.md` | 实现状态证据 + §0.1 达标证据归档处 |
| Anthropic Managed Agents 文 | 三分接口与 cattle 动机 |
| 根 / 子仓 `CLAUDE.md` | 内核无关、模型中心化、接线、门禁 |

---

## 9. 修订记录

| 日期 | 版本 | 说明 |
| ------ | ------ | ------ |
| 2026-12-01 | 1.6+docs-archive | **kickoff 归档**：已结 221 份 `*-kickoff.md` 迁至 [`docs/archive/harness-os-infra-kickoffs-2026-12/`](../../archive/harness-os-infra-kickoffs-2026-12/README.md)；`plans/` 仅留规划/A0/M2/A/F1/D-vault 估工；changelog 文件名锚点不变 |
| 2026-12-01 | 1.6+default-path | **默认路径+F1 计量**：code tool 默认 infra.exec（ALLOW 才 legacy）；`check_f1_harness_residual` + §91h；kickoff `…-default-path-min-kickoff.md`；Q6/Q3 仍部分 |
| 2026-12-01 | 1.6+resume-default | **resume 默认面**：§91i 禁旁路 `resume_from_checkpoint`；`note_external_resume` 接 agents/graphs HTTP；kickoff `…-resume-surface-default-kickoff.md`；Q4 仍部分 |
| 2026-12-01 | 1.6+resume-platform | **平台 resume 默认**：Builder/Org→`CoreFacade.note_external_resume`；诊断 exec 含 `infra_exec`；kickoff `…-resume-platform-default-kickoff.md` |
| 2026-12-01 | 1.6+stage-op-note | **stage-operation Session 登记** + CAPABILITIES/registry 补登；kickoff `…-stage-op-session-note-kickoff.md` |
| 2026-12-01 | 1.6+hitl-session | **HITL→Session**：`_audit_hitl`/`paused` 写 `pipeline_hitl`；runs auto-resume note；kickoff `…-hitl-session-emit-kickoff.md` |
| 2026-12-01 | 1.6+exec-direct | **§91g 扩面**：直 import Local/Docker/SSH ExecDriver ratchet；kickoff `…-exec-drivers-direct-ratchet-kickoff.md`；Q6 仍部分 |
| 2026-12-01 | 1.6+code-lazy | **code.py**：legacy `exec_drivers` 改为 ALLOW 路径 lazy import；kickoff `…-code-legacy-lazy-import-kickoff.md` |
| 2026-12-01 | 1.6+cancel-session | **cancel→Session**：`cancel_pipeline` + `runs.cancel` 写 `pipeline_cancelled`；kickoff `…-cancel-session-emit-kickoff.md`；Q4 仍部分 |
| 2026-12-01 | 1.6+retry-session | **retry→Session**：`runs.retry` note + 父 Pipeline `external_resume`；kickoff `…-retry-session-note-kickoff.md` |
| 2026-12-01 | 1.6+exec-cancel-session | **executions.cancel→Session**：note + Pipeline `pipeline_cancelled`；kickoff `…-executions-cancel-session-note-kickoff.md` |
| 2026-12-01 | 1.6+proj-cancel-hitl-db | **project cancel / hitl-resolve(db)→Session**；kickoff `…-project-cancel-hitl-db-session-kickoff.md` |
| 2026-12-01 | 1.6+pipeline-failed | **pipeline_failed Session**：HTTP fail + orphan/stale/recovery；kickoff `…-pipeline-failed-session-emit-kickoff.md` |
| 2026-12-01 | 1.6+plugins-mcp-q6 | **plugins/mcp Session** + **get_exec_backend→infra**（FORBID/production）；kickoff `…-plugins-mcp-session-q6-infra-backend-kickoff.md` |
| 2026-12-02 | 1.6+wf-pkg-cap | **workflow templates/install + packages install/uninstall + capabilities.guarantees + case-pack freeze→Session**；kickoff `…-wf-pkg-cap-session-note-kickoff.md` |
| 2026-12-02 | 1.6+plug-tool-ent | **plugins enable/disable + workspace.tools.create + entropy.resolve→Session**；kickoff `…-plugins-tools-entropy-session-note-kickoff.md` |
| 2026-12-02 | 1.6+learn-rapid | **learning autocapture/feedback + prompts.optimize + fde heal/self-check + kanban + rapid_insight→Session**；kickoff `…-learn-prompt-fde-kanban-rapid-session-note-kickoff.md` |
| 2026-12-02 | 1.6+diag-accept-ask | **diagnosis cases create/collect/recommendations + fde.acceptance.signoff + fde.ask→Session**；kickoff `…-diagnosis-fde-accept-ask-session-note-kickoff.md` |
| 2026-12-02 | 1.6+value-safety | **value goals/roles + safety crisis/session/track + fde.delivery.feedback→Session**；kickoff `…-value-safety-delivery-session-note-kickoff.md` |
| 2026-12-02 | 1.6+chat-ch-perm | **platform chat/channels/permissions + fde.functions.invoke→Session**；kickoff `…-chat-channels-perm-fn-session-note-kickoff.md` |
| 2026-12-02 | 1.6+convo-pol-quota | **conversations/policy/quota/tenant_policies→Session**；Q4 **达标**（物理双机非硬条件）；kickoff `…-conversations-policy-quota-session-note-kickoff.md` |
| 2026-12-02 | 1.6+ch-apps-gw-gate | **channels update/delete + apps chat/hook + gateway pairings/tokens + approvals unattended + gate_policies bootstrap/upsert/set-default/propose→Session**；kickoff `…-channels-apps-gateway-gate-session-note-kickoff.md` |
| 2026-12-02 | 1.6+wf-bld-apps-kb | **workflows CRUD/toggle/sign + builder sessions create/chat + apps create/delete/register + kb.slack + delivery archive→Session**；kickoff `…-workflows-builder-apps-kb-session-note-kickoff.md` |
| 2026-12-02 | 1.6+onb-bld-gate | **onboarding 非 set_* + builder projects create/delete + gate_policies.delete→Session**；kickoff `…-onboarding-builder-gate-session-note-kickoff.md` |
| 2026-12-02 | 1.6+bld-teams | **builder teams create/update/delete/dialog/dedupe/run→Session**；kickoff `…-builder-teams-session-note-kickoff.md` |
| 2026-12-02 | 1.6+org-bld-harness | **org goals/fleet/conflict/value/packs/signoff/auto-pass/draft_create + team-harness push/export→Session**；kickoff `…-org-builder-harness-session-note-kickoff.md` |
| 2026-12-02 | 1.6+org-ont-friction | **org ontology archive/gap + skill bundle/approve/reject + interfaces.materialize + feishu/events/connectors + builder chat/authz/recommend/prd/friction→Session**；kickoff `…-org-ontology-builder-friction-session-note-kickoff.md` |
| 2026-12-02 | 1.6+bld-hitl-rb | **builder sessions confirm/HITL approve·reject + projects confirm/confirm_and_build/start/approve/reject/rollback/rollback_prd→Session**；kickoff `…-builder-hitl-confirm-rollback-session-note-kickoff.md` |
| 2026-12-02 | 1.6+bld-merge-rel | **builder import/merge/modules/migration/release canary·full·rollback→Session**；kickoff `…-builder-merge-module-release-session-note-kickoff.md` |
| 2026-12-02 | 1.6+bld-rt-fix | **builder execute/evidence/rebuild/fix/test/regenerate/runtime/deploy/sign + agent_insights.refresh→Session**；kickoff `…-builder-runtime-fix-deploy-session-note-kickoff.md` |
| 2026-12-02 | 1.6+bld-up-boot | **builder files.upload + fde bootstrap test_data/all + onboarding generate_skill_key→Session**；kickoff `…-builder-upload-fde-bootstrap-session-note-kickoff.md` |
| 2026-12-02 | 1.6+fde-man-plan | **fde manuals create/update/status + delivery-plan refresh/patch + source_policy adjudicate + scenarios.create→Session**；kickoff `…-fde-manual-plan-scenario-session-note-kickoff.md` |
| 2026-12-02 | 1.6+ot-onb-set | **object-type draft/transition/bulk + ops schema save + onboarding set_* success→Session**；kickoff `…-object-type-onboarding-set-session-note-kickoff.md` |
| 2026-12-03 | 1.6+ont-ft-acl | **ontology domain CRUD/class.delete + finetune datasets/jobs + graph ACL put/delete→Session**；kickoff `…-ontology-finetune-acl-session-note-kickoff.md` |
| 2026-12-03 | 1.6+ont-cases-slo | **ontology cases/suggestions + view.delete + maturity + rules.audit + slo wiring/sample→Session**；kickoff `…-ontology-cases-slo-session-note-kickoff.md` |
| 2026-12-03 | 1.6+wb-val-learn | **workbench spec/task + value goals/roles + learning artifact/rollout + browser upload + owl review→Session**；kickoff `…-workbench-value-learning-session-note-kickoff.md` |
| 2026-12-03 | 1.6+prompt-app-bd | **prompt.app template/category/instance/seed/optimize/sign + builder batch-delete→Session**；kickoff `…-prompt-app-batch-delete-session-note-kickoff.md` |
| 2026-12-03 | 1.6+graph-gov-pe | **graph.entities.create + governance locate/fetch/write-preview + prompt.templates seed/release/auto-optimize/delete + eval.store create_set/task/bootstrap/calibrate + playbook.manifest→Session**；kickoff `…-graph-gov-prompt-eval-session-note-kickoff.md` |
| 2026-12-03 | 1.6+eval-gates-acl | **eval.store gate-e5/preannotate/adjudicate/lock-v0/gate-g2a/g2c-retest/g2c-report/reports.compare + graph.acl.preview→Session**；kickoff `…-eval-store-gates-acl-session-note-kickoff.md` |
| 2026-12-03 | 1.6+fde-cust-fb | **fde customers CRUD/switch + clarify/feedback + freeze/ingest/poc/collect + skills.install + branches.delete + voice.brainstorm→Session**；kickoff `…-fde-customer-feedback-session-note-kickoff.md` |
| 2026-12-03 | 1.6+fde-assess-sim | **fde profile-assist/assess/sim/security/atomic/partners/roi + usage-baseline/metric-handover/escort-exit + workbench.skill.install→Session**；kickoff `…-fde-assess-sim-handover-session-note-kickoff.md` |
| 2026-12-03 | 1.6+fde-link-xfact | **delivery link-builder + extraction decide/rag/throttle + fact-state validate/gate + knowledge-gold product llm-judge→Session**；kickoff `…-fde-link-extract-fact-session-note-kickoff.md` |
| 2026-12-03 | 1.6+q6-eb-home | **Q6 get_exec_backend→harness** + registry lazy driver；kickoff `…-q6-exec-backend-harness-home-kickoff.md`；Q6 仍部分 |
| 2026-12-03 | 1.6+wiki-imp-batch | **wiki import/convert/batch/clean/seed/backfill/active-synthesis→Session**；kickoff `…-wiki-import-convert-batch-session-note-kickoff.md`（残面 peel 停刀） |
| 2026-12-03 | 1.6+wiki-ont-evr | **wiki ontology generate/evolve/repair + rebuild + suggestions.generate→Session**；kickoff `…-wiki-ontology-evolve-repair-session-note-kickoff.md` |
| 2026-12-03 | 1.6+wiki-ont-crud | **wiki ontology domain/class/property CRUD + migrate-classify→Session**；kickoff `…-wiki-ontology-domain-crud-session-note-kickoff.md` |
| 2026-12-03 | 1.6+creds-wiki | **credentials/variables delete + wiki pages-all/cleanup/proposals/atomize/suggestions accept|reject→Session**；kickoff `…-creds-vars-wiki-proposal-session-note-kickoff.md` |
| 2026-12-03 | 1.6+wiki-kb-adp | **wiki pages/collections/ingest/curate/evolve/fts + knowledge delete + adapters delete/models→Session**；kickoff `…-wiki-kb-adapter-delete-session-note-kickoff.md` |
| 2026-12-03 | 1.6+mem-plug-mut | **memory session/message/pin/longterm/semantic mutates + plugins.upsert→Session**；kickoff `…-memory-plugins-mutate-session-note-kickoff.md` |
| 2026-12-03 | 1.6+eval-crud | **prompt_eval test-case CRUD + kb_eval sample CRUD + skill_evals suite upsert/ensure/delete + job.create→Session**；kickoff `…-eval-prompt-kb-skill-crud-session-note-kickoff.md` |
| 2026-12-03 | 1.6+jobs-ont-val | **jobs.update/delete/dlq.delete + ontology view.validate + governance.validate_mappings→Session**；kickoff `…-jobs-ont-validate-session-note-kickoff.md` |
| 2026-12-03 | 1.6+fde-obj-link | **object-sets.where_expr + links.traverse + interfaces.check_compatibility→Session**；kickoff `…-fde-object-link-iface-session-note-kickoff.md` |
| 2026-12-03 | 1.6+fde-qac-aud | **query-abstain product paths + record-semantics.validate + unified-audit append/materialize + confidence validate/resolve→Session**；kickoff `…-fde-qac-audit-confidence-session-note-kickoff.md` |
| 2026-12-02 | 1.6+jobs-adp-model | **jobs create/enable/disable + adapters.models.add→Session**；kickoff `…-jobs-enable-adapter-model-session-note-kickoff.md` |
| 2026-12-02 | 1.6+adp-cred-upd | **adapters create/update/test + credentials/variables update→Session**；kickoff `…-adapter-creds-vars-update-session-note-kickoff.md` |
| 2026-12-02 | 1.6+mem-sess-pin | **memory sessions/team_brain/ide_capture/pins/rules + knowledge collections.update→Session**；kickoff `…-memory-session-team-pin-session-note-kickoff.md` |
| 2026-12-02 | 1.6+hooks-mcp-life | **workspace hooks + markings/field-perm + models profile + mcp template/delete/reload/seed/gated-confirm→Session**；kickoff `…-hooks-markings-mcp-lifecycle-session-note-kickoff.md` |
| 2026-12-02 | 1.6+mcp-know-diag | **mcp disable + workspace mcp enable/disable + knowledge collections.create + diagnostics changeset.record/git.branch→Session**；kickoff `…-mcp-knowledge-diag-session-note-kickoff.md` |
| 2026-12-02 | 1.6+creds-mcp-tool | **credentials/variables + memory longterm + learning profile + tool sign/reload + mcp enable/install + repo git commit→Session**；kickoff `…-creds-vars-mcp-tool-session-note-kickoff.md` |
| 2026-12-02 | 1.6+knowledge-kanban | **knowledge reindex/doc + system heal/self-check + named workspaces + kanban + learning compile/complete + MoA override + runs.undo→Session**；kickoff `…-knowledge-system-kanban-session-note-kickoff.md` |
| 2026-12-02 | 1.6+playbook-adapter | **playbook export/import + adapters enable/disable/override + wiki scenes/writeback + harness hooks/coordinators + memory import/recover + rules.design + ontology save/classify→Session**；kickoff `…-playbook-adapter-scene-session-note-kickoff.md` |
| 2026-12-02 | 1.6+ckpt-wiki-hitl | **checkpoint request/resolve/redo + config-registry + wiki generate/rollback/code + enable drafts + hitl direct + agents.invoke→Session**；kickoff `…-ckpt-config-wiki-hitl-session-note-kickoff.md` |
| 2026-12-02 | 1.6+tools-mcp-submit | **tools/mcp/packages submit·export + capability/diagrams/loop + semantic/model_audit/diag + feedback/compat promote + generate-examples + workflow submit + checkpoint apply→Session**；kickoff `…-tools-mcp-diag-submit-session-note-kickoff.md` |
| 2026-12-02 | 1.6+meta-graph-pub | **skills_meta publish/rb + graphs execute + runs spawn/redo/join + packages/skill_packs publish + agents/engine/routing→Session**；kickoff `…-meta-graph-runs-publish-session-note-kickoff.md` |
| 2026-12-02 | 1.6+ws-eng-skill | **workspace/engine skill restore·rb·apply + agent rb/submit + pipeline resume + snapshot/rule/diag→Session**；kickoff `…-ws-engine-skill-pipeline-session-note-kickoff.md` |
| 2026-12-02 | 1.6+wiki-evo-diag | **wiki proposals + evolution drills/decide/rb + plugins.rollback + memory.cleanup + diagnostics run/llm/self-heal→Session**；kickoff `…-wiki-evo-plugin-diag-session-note-kickoff.md` |
| 2026-12-02 | 1.6+eval-view-prompt | **runs_eval/skill_eval + view/scenario + worksheet/ece + wake-stop + prompt upsert→Session**；kickoff `…-eval-view-scenario-prompt-session-note-kickoff.md` |
| 2026-12-02 | 1.6+deliv-eval-export | **delivery evaluate + OKF/adversarial export + fork + reports + slice + ops-console + ontology gen/rb→Session**；kickoff `…-delivery-eval-export-fork-session-note-kickoff.md` |
| 2026-12-02 | 1.6+deliv-plan-sdk | **delivery-plan/sdk/manual + playbook/browser + rollout + wiki-product + upsert-state→Session**；kickoff `…-delivery-plan-sdk-playbook-session-note-kickoff.md` |
| 2026-12-02 | 1.6+deliv-evolve-ops | **delivery approve/observe + evolve evaluate/observe + domain publish + seed backup + distill + recording→Session**；kickoff `…-delivery-evolve-ops-session-note-kickoff.md` |
| 2026-12-02 | 1.6+ont-pkg-scen | **ontology package + scenario merge + evolve approve/reject/rb + graph import + garden + memory import + prompt rollback→Session**；kickoff `…-ont-pkg-scenario-evolve-session-note-kickoff.md` |
| 2026-12-02 | 1.6+extract-fde-mem | **extraction confirm/reject/rebuild + canary/ingest/evolve + webhook + memory + confidence publish→Session**；kickoff `…-extract-fde-memory-session-note-kickoff.md` |
| 2026-12-02 | 1.6+builder-cfm-ont | **builder confirm/start + ontology evolve/rollback + skill_eval apply + change_control/workflows→Session**；kickoff `…-builder-confirm-ont-eval-session-note-kickoff.md` |
| 2026-12-02 | 1.6+builder-deploy-sk | **builder deploy/execute_skill/rebuild/migration/release + marketplace install→Session**；kickoff `…-builder-deploy-skill-release-session-note-kickoff.md` |
| 2026-12-02 | 1.6+builder-rt-rb | **builder runtime/regenerate/merge + gate/learning rollback + approvals.replay→Session**；kickoff `…-builder-runtime-rollback-replay-session-note-kickoff.md` |
| 2026-12-02 | 1.6+builder-ont-appr | **builder HITL + ontology CR + FDE action approval + prompt publish→Session**；kickoff `…-builder-ont-action-prompt-approve-session-note-kickoff.md` |
| 2026-12-02 | 1.6+approve-reject-pub | **approvals.reject + org resume/draft + workflows publish/restore + learning.publish→Session**；kickoff `…-approve-reject-publish-resume-session-note-kickoff.md` |
| 2026-12-02 | 1.6+fde-suite-scan-ops | **FDE suite/scan + ops prune + onboarding evidence→Session**；kickoff `…-fde-suite-scan-ops-session-note-kickoff.md` |
| 2026-12-02 | 1.6+fde-diag-approve | **四问/slice/sandbox + approvals + ontology score + feedback→Session**；kickoff `…-fde-diag-slice-approve-score-session-note-kickoff.md` |
| 2026-12-02 | 1.6+lv4-slo-rbac | **lv4/SLO/deployed-rbac/workbench promote→Session**；kickoff `…-lv4-slo-rbac-promote-session-note-kickoff.md` |
| 2026-12-02 | 1.6+restore-fact-state | **revision-restore / fact-state transition / snapshot restore→Session**；kickoff `…-restore-fact-state-session-note-kickoff.md` |
| 2026-12-02 | 1.6+kgold-scenario-seed | **knowledge-gold / scenario / seed-authority / code-intel security→Session**；kickoff `…-kgold-scenario-seed-sec-session-note-kickoff.md` |
| 2026-12-02 | 1.6+constraint-wiki-cc | **constraint-layers / wiki-rebuild / code_review_gold / change-control apply→Session**；kickoff `…-constraint-wiki-cc-session-note-kickoff.md` |
| 2026-12-02 | 1.6+extract-conf-gate | **extraction/ECE/raw-fact + gate-policy apply→Session**；kickoff `…-extract-conf-rfi-gate-session-note-kickoff.md` |
| 2026-12-02 | 1.6+evolve-kmig-rl | **evolve/kmig/implementer + RL train→Session**；kickoff `…-evolve-kmig-impl-rl-session-note-kickoff.md` |
| 2026-12-02 | 1.6+ont-fde-reval | **ontology.gov + FDE preflight/manuals + runs_eval→Session**；kickoff `…-ont-gov-fde-runs-eval-session-note-kickoff.md` |
| 2026-12-02 | 1.6+org-peval-session | **org.goals.run/rehearsals + prompt_eval.run→Session**；kickoff `…-org-prompt-eval-session-note-kickoff.md` |
| 2026-12-02 | 1.6+wf-apps-gw-session | **workflows/apps/builder.start + gateway.execute/dlq→Session**；kickoff `…-workflows-apps-gateway-session-note-kickoff.md` |
| 2026-12-02 | 1.6+fde-eval-session | **FDE actions/package/sim/e2e + arena/wake + kb_eval→Session**；kickoff `…-fde-eval-session-note-kickoff.md` |
| 2026-12-02 | 1.6+plat-session | **autosmoke/prompt/skill_eval→Session**；kickoff `…-platform-autosmoke-prompt-eval-session-note-kickoff.md` |
| 2026-12-02 | 1.6+entropy-fde-q6 | **entropy/FDE/browser→Session** + **§91g registry 5→4**（diagnostics 经 facade）；kickoff `…-entropy-fde-browser-q6-registry-peel-kickoff.md` |
| 2026-12-02 | 1.6+wiki-ont-session | **wiki ontology synthesize/infer/golden→Session**；kickoff `…-wiki-ontology-session-note-kickoff.md` |
| 2026-12-02 | 1.6+diag-wiki-session | **diagnostics + wiki sandbox/learning→Session**；kickoff `…-diagnostics-wiki-session-note-kickoff.md` |
| 2026-12-02 | 1.6+ft-dlq-session | **finetune.distill/scratch + jobs.dlq.retry→Session**；kickoff `…-finetune-dlq-session-note-kickoff.md` |
| 2026-12-02 | 1.6+grill-fork-session | **grilling + pipelines.fork→Session**；kickoff `…-grilling-fork-session-note-kickoff.md` |
| 2026-12-02 | 1.6+finetune-session | **finetune.cancel/train→Session**；kickoff `…-finetune-session-note-kickoff.md` |
| 2026-12-02 | 1.6+jobs-session | **jobs.run→Session**；kickoff `…-jobs-run-session-note-kickoff.md` |
| 2026-12-02 | 1.6+skills-session | **skills.execute→Session**（engine + workspace）；kickoff `…-skills-execute-session-note-kickoff.md` |
| 2026-12-02 | 1.6+ws-tools-session | **workspace.agents + tools.execute→Session**；kickoff `…-workspace-agents-tools-session-note-kickoff.md` |
| 2026-12-02 | 1.6+agents-start-exec | **agents.start/execute→Session**；kickoff `…-agents-start-execute-session-note-kickoff.md` |
| 2026-12-01 | 1.6+agents-stop-diag | **agents.stop Session** + diag legacy opt-in + §91g registry ratchet；kickoff `…-agents-stop-diag-legacy-optin-kickoff.md` |
| 2026-11-30 | 1.0 | 初稿：OS 维度 × Managed Agents × Harness/infra 两层纠偏 + Phase A–G 优化方案 |
| 2026-11-30 | 1.1 | 增补 §0.1 质变期待与达标对照（Q1–Q7、反期待、M1–M5）；§6 DoD 挂钩质变勾选 |
| 2026-11-30 | 1.2 | 吸收评审：§0.2 使用警戒；评分表改「讨论触发器」+ 物理/供给侧列名；A 拆两门；B-Hard；F allowlist+季度 ratchet；Q7 金路径；§3.2/§0.1 To-Be 防误引 |
| 2026-11-30 | 1.3 | 二轮执行细节：§2 To-Be；B 进度判定清单；「部分」四要素+证据归档；C5 二选一；D env/文件/出站；E3 默认独立+可显式共享；Q3 退出条件；§2.4↔A4；§0.2 索引；§0.3 批准进 A |
| 2026-11-30 | 1.4 | **代码核对纠偏**：§0.4；Q3/Q4/Q5/Q6 改判据；A0 扩项；B0 死路径；A2/A4/C5/D/DoD/§7 同步；`resume_session` 定名；E3 文案统一 |
| 2026-11-30 | 1.5 | **评审收口**：§0.4 锚点复核栏；A0-1b/8/9；B0 独立缺陷；Q6/C 金路径；D-min/D-vault；A0-6 M2；DoD baseline 评审；§0.3 承诺边界；§2.2/2.3 To-Be；§7 锚点列 |
| 2026-11-30 | 1.6 | **A0 纪要细节**：A0-1b 行号+语义；远程 hand 最小定义；D-min-5 选型；B0 非小朱回归；DoD 不以全绿为门槛；baseline 路径写死；M2 双 owner；「季」=F1 归档起算 |
| 2026-11-30 | 1.6+B | **实施**：B0–B6 代码落地（门面/fork 适配/旁路守卫）；证据见 `ARCHITECTURE_STATUS` Q4；B-Hard 金路径仍待 |
| 2026-11-30 | 1.6+B-Hard | **B-Hard 夹具**：`test_session_b_hard.py` + `classify_session_stall`；模拟 worker 死后 session_id 续跑；三域故障可区分 |
| 2026-11-30 | 1.6+C0 | **Phase C kickoff**：远程 hand=`remote_stub`；`infra/exec` C1；C5② 守卫；见 `harness-os-infra-phase-c-kickoff.md` |
| 2026-11-30 | 1.6+D0 | **Phase D-min**：`credential_isolation` + 禁明文/禁宽 env/敏感出站；见 `harness-os-infra-phase-d-min-kickoff.md`；Q5→部分 |
| 2026-11-30 | 1.6+D1 | **D-vault 估工**：`harness-os-infra-phase-d-vault-estimate.md`（另估，未开工） |
| 2026-11-30 | 1.6+E0 | **Phase E / Q7**：`spawn_child_session` + coordinator 接线；见 `harness-os-infra-phase-e-kickoff.md`；Q7→部分 |
| 2026-11-30 | 1.6+F1 | **Phase F1 归档**：allowlist + 迁移候选；`harness-os-infra-phase-f1-allowlist.md`；**Q3 季起算日=2026-11-30** |
| 2026-11-30 | 1.6+F2-1 | **F2-1**：根 `team_*`→`harness/team/`；ADR + shim；kickoff `…-f2-1-kickoff.md` |
| 2026-11-30 | 1.6+F2-2 | **F2-2**：删根死影 `integration.py`（`integration/` 包为准）；kickoff `…-f2-2-kickoff.md` |
| 2026-11-30 | 1.6+F2-3 | **F2-3**：`evolution_engine`→`evo_compute/`；根 shim；kickoff `…-f2-3-kickoff.md` |
| 2026-11-30 | 1.6+F2-4 | **F2-4**：`media_*`→`multimodal/`；根 shim；kickoff `…-f2-4-kickoff.md` |
| 2026-11-30 | 1.6+F2-5 | **F2-5**：`os_sandbox`→`infra.exec`（A2-01/10）；kickoff `…-f2-5-os-sandbox-kickoff.md` |
| 2026-11-30 | 1.6+Q2-kill | **Q2-kill-hand**：真杀 OS hand + brain 存活夹具；kickoff `…-q2-kill-hand-kickoff.md` |
| 2026-11-30 | 1.6+E2-redis | **E2-redis**：跨机 writer 租约可选 Redis；kickoff `…-e2-redis-lease-kickoff.md` |
| 2026-11-30 | 1.6+Q2-kill-remote | **Q2-kill-remote**：remote_stub/ssh kill_hand；kickoff `…-q2-kill-remote-kickoff.md` |
| 2026-11-30 | 1.6+Q2-ssh-pkill | **Q2-ssh-pkill**：ssh spawn_hand + remote `kill -9`；kickoff `…-q2-ssh-pkill-kickoff.md` |
| 2026-11-30 | 1.6+G-panel-min | **G-panel-min**：`GET /diagnostics/failure-domains`；kickoff `…-g-panel-min-kickoff.md` |
| 2026-12-01 | 1.6+G-panel-ui-min | **G-panel-ui-min**：管理端失败域页；kickoff `…-g-panel-ui-min-kickoff.md` |
| 2026-11-30 | 1.6+F2-6 | **F2-6**：`smoke`→`core/apps/ops/smoke`；kickoff `…-f2-6-smoke-kickoff.md` |
| 2026-11-30 | 1.6+F2-7 | **F2-7**：`generation`→`document_intelligence`；kickoff `…-f2-7-generation-kickoff.md` |
| 2026-11-30 | 1.6+F2-8 | **F2-8**：`deployment`→`core/apps/ops/deployment`；kickoff `…-f2-8-deployment-kickoff.md` |
| 2026-11-30 | 1.6+F2-9 | **F2-9**：`canary`→`core/apps/ops/canary`；kickoff `…-f2-9-canary-kickoff.md` |
| 2026-12-01 | 1.6+F2-10 | **F2-10**：`document`→`core/apps/document`；kickoff `…-f2-10-document-kickoff.md` |
| 2026-12-01 | 1.6+F2-11 | **F2-11**：`multimodal`→`core/apps/multimodal`；kickoff `…-f2-11-multimodal-kickoff.md` |
| 2026-12-01 | 1.6+F2-12 | **F2-12**：`digital_human` harness 残渣删；`XIAOZHU.md`→apps；kickoff `…-f2-12-digital-human-kickoff.md` |
| 2026-12-01 | 1.6+F2-13 | **F2-13**：`agents` kpi/strategy→`apps/agents`；kickoff `…-f2-13-agents-kickoff.md` |
| 2026-12-01 | 1.6+F2-14 | **F2-14**：`tools`→keep-observe（toolsets 内核门禁）；kickoff `…-f2-14-tools-kickoff.md` |
| 2026-12-01 | 1.6+F3 | **F3**：`harness/index.md` substrate vs runtime kernel；kickoff `…-f3-kickoff.md` |
| 2026-12-01 | 1.6+F5-min | **F5-min**：M5 季中检查点（relocate-done=8→续 F2-15 后=9）；kickoff `…-f5-min-kickoff.md` |
| 2026-12-01 | 1.6+F2-15 | **F2-15**：`finance`→`core/apps/value`；kickoff `…-f2-15-finance-kickoff.md` |
| 2026-12-01 | 1.6+F2-16 | **F2-16**：`arena`→`core/apps/eval/arena`；kickoff `…-f2-16-arena-kickoff.md` |
| 2026-12-01 | 1.6+F2-17 | **F2-17**：`models/spec_lifecycle`→`core/apps/workbench`；kickoff `…-f2-17-models-kickoff.md` |
| 2026-12-01 | 1.6+F2-18 | **F2-18**：`data_source/realtime_context`→`apps/agents`；kickoff `…-f2-18-data-source-kickoff.md` |
| 2026-12-01 | 1.6+F2-19 | **F2-19**：`actions/action_bridge`→`apps/agents`；kickoff `…-f2-19-actions-kickoff.md` |
| 2026-12-01 | 1.6+F2-20 | **F2-20**：`practice` keep-observe（PraxisRecorder=Loop）；kickoff `…-f2-20-practice-kickoff.md` |
| 2026-12-01 | 1.6+F2-21 | **F2-21**：`artifacts` keep-observe（ArtifactRegistry）；kickoff `…-f2-21-artifacts-kickoff.md` |
| 2026-12-01 | 1.6+F2-22 | **F2-22**：keep-observe 余包波次决议；kickoff `…-f2-22-keep-observe-wave-kickoff.md` |
| 2026-12-01 | 1.6+F2-23 | **F2-23**：`eval_runner/types/metrics`→`apps/evaluation`；kickoff `…-f2-23-eval-runner-kickoff.md` |
| 2026-12-01 | 1.6+F2-24 | **F2-24**：`eval_protocol`→`apps/evaluation`；kickoff `…-f2-24-eval-protocol-kickoff.md` |
| 2026-12-01 | 1.6+F2-25 | **F2-25**：`code_review_gold`→`apps/evaluation`；kickoff `…-f2-25-code-review-gold-kickoff.md` |
| 2026-12-01 | 1.6+F2-26 | **F2-26**：`hallucination_tracker`→`apps/evaluation`；kickoff `…-f2-26-hallucination-tracker-kickoff.md` |
| 2026-12-01 | 1.6+F2-27 | **F2-27**：`rag_evaluator`→`apps/evaluation`；kickoff `…-f2-27-rag-evaluator-kickoff.md` |
| 2026-12-01 | 1.6+F2-28 | **F2-28**：`self_heal_gate`→`apps/evaluation`；kickoff `…-f2-28-self-heal-gate-kickoff.md` |
| 2026-12-01 | 1.6+F2-29 | **F2-29**：`self_review`→`apps/evaluation`；kickoff `…-f2-29-self-review-kickoff.md` |
| 2026-12-01 | 1.6+F2-30 | **F2-30**：`rag_diagnostics_collector`→`apps/evaluation`；kickoff `…-f2-30-rag-diagnostics-kickoff.md` |
| 2026-12-01 | 1.6+F2-31 | **F2-31**：`gold_profile_gate`→`apps/evaluation`；kickoff `…-f2-31-gold-profile-gate-kickoff.md` |
| 2026-12-01 | 1.6+F2-32 | **F2-32**：`rag_diagnosis`→`apps/evaluation`；kickoff `…-f2-32-rag-diagnosis-kickoff.md` |
| 2026-12-01 | 1.6+F2-33 | **F2-33**：`system_health`→`apps/evaluation`；kickoff `…-f2-33-system-health-kickoff.md` |
| 2026-12-01 | 1.6+F2-34 | **F2-34**：`config_drift_detector`→`apps/evaluation`；kickoff `…-f2-34-config-drift-kickoff.md` |
| 2026-12-01 | 1.6+F2-35 | **F2-35**：`policy`→`apps/evaluation`；kickoff `…-f2-35-eval-policy-kickoff.md` |
| 2026-12-01 | 1.6+F2-36 | **F2-36**：workbench/auto/compare/release_scorecard→`apps/evaluation`；kickoff `…-f2-36-eval-workbench-kickoff.md` |
| 2026-12-01 | 1.6+F2-37 | **F2-37**：evidence/tag/coverage/standards/postprocess→`apps/evaluation`；kickoff `…-f2-37-eval-gates-kickoff.md` |
| 2026-12-01 | 1.6+F2-38 | **F2-38**：constraint/adoption/business_value/agent_config_diff→`apps/evaluation`；kickoff `…-f2-38-eval-value-kickoff.md` |
| 2026-12-01 | 1.6+F2-39 | **F2-39**：adversarial/ab_optimizer/drift_detector/graph_diff→`apps/evaluation`；kickoff `…-f2-39-eval-robustness-kickoff.md` |
| 2026-12-01 | 1.6+F2-40 | **F2-40**：skill_exporter/nli/harness_factors/recursion/online_sample/novel_experience_bridge→`apps/evaluation`；kickoff `…-f2-40-eval-thin-leftovers-kickoff.md` |
| 2026-12-01 | 1.6+F2-41 | **F2-41**：`standards_rules.yaml`→`apps/evaluation`；evaluation **relocate-done**（harness shim）；kickoff `…-f2-41-eval-standards-yaml-kickoff.md` |
| 2026-12-01 | 1.6+F2-42 | **F2-42**：skill_evolver/generator/curator/simulator/playbook→`apps/learning`；kickoff `…-f2-42-learning-skills-kickoff.md` |
| 2026-12-01 | 1.6+F2-43 | **F2-43**：experience_vector/success_generalizer/learn_nudge/agent_refiner/apply_mature→`apps/learning`；kickoff `…-f2-43-learning-experience-kickoff.md` |
| 2026-12-01 | 1.6+F2-44 | **F2-44**：feedback_radar/kpi_tracker/operation_recorder→`apps/learning`；kickoff `…-f2-44-learning-feedback-kickoff.md` |
| 2026-12-01 | 1.6+F2-45 | **F2-45**：tool_drift_detector/partner_selector/proposal_store→`apps/learning`；kickoff `…-f2-45-learning-drift-kickoff.md` |
| 2026-12-01 | 1.6+F2-46 | **F2-46**：agent_network/specialization/cmm_graduation→`apps/learning`；learning **relocate-done**；kickoff `…-f2-46-learning-network-kickoff.md` |
| 2026-12-01 | 1.6+F2-47 | **F2-47**：`training`→`apps/finetune`；training **relocate-done**；kickoff `…-f2-47-training-finetune-kickoff.md` |
| 2026-12-01 | 1.6+F2-48 | **F2-48**：root `team_*`/`media_*`/`evolution_engine` callers→canonical；consolidate **done**（shim 残留）；kickoff `…-f2-48-root-shim-consolidate-kickoff.md` |
| 2026-12-01 | 1.6+F2-49 | **F2-49**：`knowledge_gold_eval`→`apps/evaluation`；kickoff `…-f2-49-kpipe-gold-eval-kickoff.md` |
| 2026-12-01 | 1.6+F2-50 | **F2-50**：`confidence_calibration`→`apps/evaluation`；kickoff `…-f2-50-kpipe-calibration-kickoff.md` |
| 2026-12-01 | 1.6+F2-51 | **F2-51**：`conformance_pack`→`apps/evaluation`；kickoff `…-f2-51-kpipe-conformance-kickoff.md` |
| 2026-12-01 | 1.6+F2-52 | **F2-52**：`lv4_false_positive_gate`/`lv4_bounded_auto_close`→`apps/evaluation`；kickoff `…-f2-52-kpipe-lv4-kickoff.md` |
| 2026-12-01 | 1.6+F2-53 | **F2-53**：`slo_telemetry`→`apps/evaluation`；kickoff `…-f2-53-kpipe-slo-kickoff.md` |
| 2026-12-01 | 1.6+F2-54 | **F2-54**：`ops_console`→`apps/evaluation`；kickoff `…-f2-54-kpipe-ops-console-kickoff.md` |
| 2026-12-01 | 1.6+F2-55 | **F2-55**：`query_abstain_citations`→`apps/evaluation`；kickoff `…-f2-55-kpipe-query-abstain-kickoff.md` |
| 2026-12-01 | 1.6+F2-56 | **F2-56**：`raw_fact_index_reconcile`→`apps/evaluation`；kickoff `…-f2-56-kpipe-raw-reconcile-kickoff.md` |
| 2026-12-01 | 1.6+F2-57 | **F2-57**：`fact_query_audit`→`apps/evaluation`；kickoff `…-f2-57-kpipe-fact-query-audit-kickoff.md` |
| 2026-12-01 | 1.6+F2-58 | **F2-58**：`unified_audit_bus`/`unified_audit_view`→`apps/evaluation`；kickoff `…-f2-58-kpipe-unified-audit-kickoff.md` |
| 2026-12-01 | 1.6+F2-59 | **F2-59**：`fact_state_machine`→`apps/evaluation`；kickoff `…-f2-59-kpipe-fact-state-kickoff.md` |
| 2026-12-01 | 1.6+F2-60 | **F2-60**：`constraint_layers`→`apps/evaluation`；kickoff `…-f2-60-kpipe-constraint-layers-kickoff.md` |
| 2026-12-01 | 1.6+F2-61 | **F2-61**：`deployed_rbac_policy`→`apps/evaluation`；kickoff `…-f2-61-kpipe-deployed-rbac-kickoff.md` |
| 2026-12-01 | 1.6+F2-62 | **F2-62**：`source_policy`→`apps/evaluation`；kickoff `…-f2-62-kpipe-source-policy-kickoff.md` |
| 2026-12-01 | 1.6+F2-63 | **F2-63**：`wiki_rebuild`→`apps/evaluation`；kickoff `…-f2-63-kpipe-wiki-rebuild-kickoff.md` |
| 2026-12-01 | 1.6+F2-64 | **F2-64**：`knowledge_migration`→`apps/evaluation`；kickoff `…-f2-64-kpipe-knowledge-migration-kickoff.md` |
| 2026-12-01 | 1.6+F2-65 | **F2-65**：`implementer_semantics`→`apps/evaluation`；kickoff `…-f2-65-kpipe-implementer-semantics-kickoff.md` |
| 2026-12-01 | 1.6+F2-66 | **F2-66**：`record_semantics`→`apps/evaluation`；kickoff `…-f2-66-kpipe-record-semantics-kickoff.md` |
| 2026-12-01 | 1.6+F2-67 | **F2-67**：`object_set`→`apps/evaluation`；kickoff `…-f2-67-kpipe-object-set-kickoff.md` |
| 2026-12-01 | 1.6+F2-68 | **F2-68**：`object_type_publish`→`apps/evaluation`；kickoff `…-f2-68-kpipe-object-type-publish-kickoff.md` |
| 2026-12-01 | 1.6+F2-69 | **F2-69**：`ontology_package`→`apps/evaluation`；kickoff `…-f2-69-kpipe-ontology-package-kickoff.md` |
| 2026-12-01 | 1.6+F2-70 | **F2-70**：`scenario_branch`→`apps/evaluation`；kickoff `…-f2-70-kpipe-scenario-branch-kickoff.md` |
| 2026-12-01 | 1.6+F2-71 | **F2-71**：`sdk_generator`→`apps/evaluation`；kickoff `…-f2-71-kpipe-sdk-generator-kickoff.md` |
| 2026-12-01 | 1.6+F2-72 | **F2-72**：`link_traverse`→`apps/evaluation`；kickoff `…-f2-72-kpipe-link-traverse-kickoff.md` |
| 2026-12-01 | 1.6+F2-73 | **F2-73**：`fact_projector`→`apps/evaluation`；kickoff `…-f2-73-kpipe-fact-projector-kickoff.md` |
| 2026-12-01 | 1.6+F2-74 | **F2-74**：`extractor`→`apps/evaluation`；kickoff `…-f2-74-kpipe-extractor-kickoff.md` |
| 2026-12-01 | 1.6+F2-75 | **F2-75**：`resolver`→`apps/evaluation`；kickoff `…-f2-75-kpipe-resolver-kickoff.md` |
| 2026-12-01 | 1.6+F2-76 | **F2-76**：`retriever`→`apps/evaluation`；kickoff `…-f2-76-kpipe-retriever-kickoff.md` |
| 2026-12-01 | 1.6+F2-77 | **F2-77**：`fact_ledger` keep-observe（结 kpipe 产品面迁出波）；kickoff `…-f2-77-kpipe-fact-ledger-keep-observe-kickoff.md` |
| 2026-12-01 | 1.6+F2-78 | **F2-78**：`evo_compute/suite`→`apps/evaluation/evo_compute_suite`；kickoff `…-f2-78-evo-suite-kickoff.md` |
| 2026-12-01 | 1.6+F2-79 | **F2-79**：`evo_compute/baseline`→`apps/evaluation/evo_compute_baseline`；kickoff `…-f2-79-evo-baseline-kickoff.md` |
| 2026-12-01 | 1.6+F2-80 | **F2-80**：`evo_compute/exit_readiness`→`apps/evaluation/evo_compute_exit_readiness`；kickoff `…-f2-80-evo-exit-readiness-kickoff.md` |
| 2026-12-01 | 1.6+F2-81 | **F2-81**：`evo_compute/deepen_closeout`→`apps/evaluation/evo_compute_deepen_closeout`；kickoff `…-f2-81-evo-deepen-closeout-kickoff.md` |
| 2026-12-01 | 1.6+F2-82 | **F2-82**：`evo_compute/deepen_signoff`→`apps/evaluation/evo_compute_deepen_signoff`；kickoff `…-f2-82-evo-deepen-signoff-kickoff.md` |
| 2026-12-01 | 1.6+F2-83 | **F2-83**：`evo_compute/coverage`→`apps/evaluation/evo_compute_coverage`；kickoff `…-f2-83-evo-coverage-kickoff.md` |
| 2026-12-01 | 1.6+F2-84 | **F2-84**：`evo_compute/regression`→`apps/evaluation/evo_compute_regression`；kickoff `…-f2-84-evo-regression-kickoff.md` |
| 2026-12-01 | 1.6+F2-85 | **F2-85**：`evo_compute/holdout_dataset`→`apps/evaluation/evo_compute_holdout_dataset`；kickoff `…-f2-85-evo-holdout-dataset-kickoff.md` |
| 2026-12-01 | 1.6+F2-86 | **F2-86**：`evo_compute/holdout`→`apps/evaluation/evo_compute_holdout`；kickoff `…-f2-86-evo-holdout-kickoff.md` |
| 2026-12-01 | 1.6+F2-87 | **F2-87**：`evo_compute/negatives_suite`→`apps/evaluation/evo_compute_negatives_suite`；kickoff `…-f2-87-evo-negatives-suite-kickoff.md` |
| 2026-12-01 | 1.6+F2-88 | **F2-88**：`evo_compute/battery`→`apps/evaluation/evo_compute_battery`；kickoff `…-f2-88-evo-battery-kickoff.md` |
| 2026-12-01 | 1.6+F2-89 | **F2-89**：`evo_compute/drill`→`apps/evaluation/evo_compute_drill`；kickoff `…-f2-89-evo-drill-kickoff.md` |
| 2026-12-01 | 1.6+F2-90 | **F2-90**：evo Eval 夹具波收口（honesty/algo keep-observe）；kickoff `…-f2-90-evo-eval-wave-close-kickoff.md` |
| 2026-12-01 | 1.6+F2-91 | **F2-91**：`ontology_engine` 产品面 scout（候选表；无物理迁出）；kickoff `…-f2-91-ontology-engine-scout-kickoff.md` |
| 2026-12-01 | 1.6+F2-92 | **F2-92**：`ontology_engine/knowledge_gap_detector`→`apps/evaluation`；kickoff `…-f2-92-ontology-gap-detector-kickoff.md` |
| 2026-12-01 | 1.6+F2-93 | **F2-93**：`sirg_auditor`→`apps/evaluation`；kickoff `…-f2-93-ontology-sirg-auditor-kickoff.md` |
| 2026-12-01 | 1.6+F2-94 | **F2-94**：`audit_rules`→`apps/evaluation`；kickoff `…-f2-94-ontology-audit-rules-kickoff.md` |
| 2026-12-01 | 1.6+F2-95 | **F2-95**：`knowledge_synthesis`→`apps/evaluation`；kickoff `…-f2-95-ontology-knowledge-synthesis-kickoff.md` |
| 2026-12-01 | 1.6+F2-96 | **F2-96**：`rule_prompt`/`rule_designer`→`apps/evaluation`；kickoff `…-f2-96-ontology-rule-designer-kickoff.md` |
| 2026-12-01 | 1.6+F2-97 | **F2-97**：`class/relation/property` mappers→`apps/evaluation`；kickoff `…-f2-97-ontology-mappers-kickoff.md` |
| 2026-12-01 | 1.6+F2-98 | **F2-98**：`document_parser`→`apps/evaluation`；kickoff `…-f2-98-ontology-document-parser-kickoff.md` |
| 2026-12-01 | 1.6+F2-99 | **F2-99**：`graph_importer`→`apps/evaluation`；kickoff `…-f2-99-ontology-graph-importer-kickoff.md` |
| 2026-12-01 | 1.6+F2-100 | **F2-100**：`cleanup`→`apps/evaluation`；kickoff `…-f2-100-ontology-cleanup-kickoff.md` |
| 2026-12-01 | 1.6+F2-101 | **F2-101**：`datasource_status`→`apps/evaluation`；kickoff `…-f2-101-ontology-datasource-status-kickoff.md` |
| 2026-12-01 | 1.6+F2-102 | **F2-102**：`triple_scanner`→`apps/evaluation`；kickoff `…-f2-102-ontology-triple-scanner-kickoff.md` |
| 2026-12-01 | 1.6+F2-103 | **F2-103**：`ontology_branch`→`apps/evaluation`；kickoff `…-f2-103-ontology-branch-kickoff.md` |
| 2026-12-01 | 1.6+F2-104 | **F2-104**：ontology_engine 产品面波收口（余核/data_source keep-observe）；kickoff `…-f2-104-ontology-product-wave-close-kickoff.md` |
| 2026-12-01 | 1.6+F2-105 | **F2-105**：`knowledge/` 产品面 scout（候选表；无物理迁出）；kickoff `…-f2-105-knowledge-scout-kickoff.md` |
| 2026-12-01 | 1.6+F2-106 | **F2-106**：`knowledge/domain_maturity`→`apps/evaluation`；kickoff `…-f2-106-knowledge-domain-maturity-kickoff.md` |
| 2026-12-01 | 1.6+F2-107 | **F2-107**：`knowledge/ontology_completeness`→`apps/evaluation`；kickoff `…-f2-107-knowledge-ontology-completeness-kickoff.md` |
| 2026-12-01 | 1.6+F2-108 | **F2-108**：`knowledge/ontology_audit`→`apps/evaluation`；kickoff `…-f2-108-knowledge-ontology-audit-kickoff.md` |
| 2026-12-01 | 1.6+F2-109 | **F2-109**：`knowledge/wiki_health_rules`→`apps/evaluation`；kickoff `…-f2-109-knowledge-wiki-health-rules-kickoff.md` |
| 2026-12-01 | 1.6+F2-110 | **F2-110**：`knowledge/wiki_quality_monitor`→`apps/evaluation`；kickoff `…-f2-110-knowledge-wiki-quality-monitor-kickoff.md` |
| 2026-12-01 | 1.6+F2-111 | **F2-111**：`knowledge/staleness_monitor`→`apps/evaluation`；kickoff `…-f2-111-knowledge-staleness-monitor-kickoff.md` |
| 2026-12-01 | 1.6+F2-112 | **F2-112**：`knowledge/auto_garden`→`apps/evaluation`；kickoff `…-f2-112-knowledge-auto-garden-kickoff.md` |
| 2026-12-01 | 1.6+F2-113 | **F2-113**：`knowledge/doc_quality_monitor`→`apps/document`；kickoff `…-f2-113-knowledge-doc-quality-monitor-kickoff.md` |
| 2026-12-01 | 1.6+F2-114 | **F2-114**：`knowledge/reparse_queue`→`apps/document`；kickoff `…-f2-114-knowledge-reparse-queue-kickoff.md` |
| 2026-12-01 | 1.6+F2-115 | **F2-115**：`knowledge/cap_health_rules`→`apps/evaluation`；kickoff `…-f2-115-knowledge-cap-health-rules-kickoff.md` |
| 2026-12-01 | 1.6+F2-116 | **F2-116**：`knowledge/capability_health`→`apps/evaluation`；kickoff `…-f2-116-knowledge-capability-health-kickoff.md` |
| 2026-12-01 | 1.6+F2-117 | **F2-117**：`knowledge/system_diagnostician`→`apps/evaluation`；kickoff `…-f2-117-knowledge-system-diagnostician-kickoff.md` |
| 2026-12-01 | 1.6+F2-118 | **F2-118**：`knowledge/active_synthesis`→`apps/evaluation`；kickoff `…-f2-118-knowledge-active-synthesis-kickoff.md` |
| 2026-12-01 | 1.6+F2-119 | **F2-119**：`knowledge/candidate_pool`→`apps/evaluation`；kickoff `…-f2-119-knowledge-candidate-pool-kickoff.md` |
| 2026-12-01 | 1.6+F2-120 | **F2-120**：`knowledge/governance_dashboard`→`apps/evaluation`；kickoff `…-f2-120-knowledge-governance-dashboard-kickoff.md` |
| 2026-12-01 | 1.6+F2-121 | **F2-121**：`knowledge/governance_pipeline`→`apps/evaluation`；kickoff `…-f2-121-knowledge-governance-pipeline-kickoff.md` |
| 2026-12-01 | 1.6+F2-122 | **F2-122**：`knowledge/scenario_selector`→`apps/evaluation`；kickoff `…-f2-122-knowledge-scenario-selector-kickoff.md` |
| 2026-12-01 | 1.6+F2-123 | **F2-123**：`knowledge/rule_auditor`→`apps/evaluation`；kickoff `…-f2-123-knowledge-rule-auditor-kickoff.md` |
| 2026-12-01 | 1.6+F2-124 | **F2-124**：`knowledge/consistency_gate`→`apps/evaluation`；kickoff `…-f2-124-knowledge-consistency-gate-kickoff.md` |
| 2026-12-01 | 1.6+F2-125 | **F2-125**：`knowledge/retrieval_quality_gate`→`apps/evaluation`；kickoff `…-f2-125-knowledge-retrieval-quality-gate-kickoff.md` |
| 2026-12-01 | 1.6+F2-126 | **F2-126**：`knowledge/mapping_validator`→`apps/evaluation`；kickoff `…-f2-126-knowledge-mapping-validator-kickoff.md` |
| 2026-12-01 | 1.6+F2-127 | **F2-127**：`knowledge/okf_exporter`→`apps/evaluation`；kickoff `…-f2-127-knowledge-okf-exporter-kickoff.md` |
| 2026-12-01 | 1.6+F2-128 | **F2-128**：`knowledge/model_audit`→`apps/evaluation`；kickoff `…-f2-128-knowledge-model-audit-kickoff.md` |
| 2026-12-01 | 1.6+F2-129 | **F2-129**：`knowledge/model_fingerprint`→`apps/evaluation`；kickoff `…-f2-129-knowledge-model-fingerprint-kickoff.md` |
| 2026-12-01 | 1.6+F2-130 | **F2-130**：`knowledge/knowledge_roi`→`apps/evaluation`；kickoff `…-f2-130-knowledge-knowledge-roi-kickoff.md` |
| 2026-12-01 | 1.6+F2-131 | **F2-131**：`knowledge/knowledge_growth`→`apps/evaluation`；kickoff `…-f2-131-knowledge-knowledge-growth-kickoff.md` |
| 2026-12-01 | 1.6+F2-132 | **F2-132**：`knowledge/cost_estimator`→`apps/evaluation`；kickoff `…-f2-132-knowledge-cost-estimator-kickoff.md` |
| 2026-12-01 | 1.6+F2-133 | **F2-133**：`knowledge/knowledge_quality`→`apps/evaluation`；kickoff `…-f2-133-knowledge-knowledge-quality-kickoff.md` |
| 2026-12-01 | 1.6+F2-134 | **F2-134**：`knowledge/learning_paths`→`apps/learning`；kickoff `…-f2-134-knowledge-learning-paths-kickoff.md` |
| 2026-12-01 | 1.6+F2-135 | **F2-135**：`knowledge/learning_assessment`→`apps/learning`；kickoff `…-f2-135-knowledge-learning-assessment-kickoff.md` |
| 2026-12-01 | 1.6+F2-136 | **F2-136**：`knowledge/skill_marketplace`→`apps/learning`；kickoff `…-f2-136-knowledge-skill-marketplace-kickoff.md` |
| 2026-12-01 | 1.6+F2-137 | **F2-137**：`knowledge/skill_curator`→`apps/learning`；kickoff `…-f2-137-knowledge-skill-curator-kickoff.md` |
| 2026-12-01 | 1.6+F2-138 | **F2-138**：`knowledge/yaml_serializer`→`apps/evaluation`；kickoff `…-f2-138-knowledge-yaml-serializer-kickoff.md` |
| 2026-12-01 | 1.6+F2-139 | **F2-139**：`knowledge/ontology_importer`→`apps/evaluation`；kickoff `…-f2-139-knowledge-ontology-importer-kickoff.md` |
| 2026-12-01 | 1.6+F2-140 | **F2-140**：`knowledge/ontology_api`→`apps/evaluation`；kickoff `…-f2-140-knowledge-ontology-api-kickoff.md` |
| 2026-12-01 | 1.6+F2-141 | **F2-141**：`knowledge/role_view`→`apps/evaluation`；kickoff `…-f2-141-knowledge-role-view-kickoff.md` |
| 2026-12-01 | 1.6+F2-142 | **F2-142**：`knowledge/term_resolver`→`apps/evaluation`；kickoff `…-f2-142-knowledge-term-resolver-kickoff.md` |
| 2026-12-01 | 1.6+F2-143 | **F2-143**：`knowledge/conversation_ingestor`→`apps/evaluation`；kickoff `…-f2-143-knowledge-conversation-ingestor-kickoff.md` |
| 2026-12-01 | 1.6+F2-144 | **F2-144**：`knowledge/docs_sync`→`apps/evaluation`；kickoff `…-f2-144-knowledge-docs-sync-kickoff.md` |
| 2026-12-01 | 1.6+F2-145 | **F2-145**：`knowledge/wiki_indexer`→`apps/evaluation`；kickoff `…-f2-145-knowledge-wiki-indexer-kickoff.md` |
| 2026-12-01 | 1.6+F2-146 | **F2-146**：`knowledge/path_planner`→`apps/evaluation`；kickoff `…-f2-146-knowledge-path-planner-kickoff.md` |
| 2026-12-01 | 1.6+F2-147 | **F2-147**：`knowledge/process_monitor`→`apps/evaluation`；kickoff `…-f2-147-knowledge-process-monitor-kickoff.md` |
| 2026-12-01 | 1.6+F2-148 | **F2-148**：`knowledge/metric_engine`→`apps/evaluation`；kickoff `…-f2-148-knowledge-metric-engine-kickoff.md` |
| 2026-12-01 | 1.6+F2-149 | **F2-149**：`knowledge/scoring_engine`→`apps/evaluation`；kickoff `…-f2-149-knowledge-scoring-engine-kickoff.md` |
| 2026-12-01 | 1.6+F2-150 | **F2-150**：`knowledge/knowledge_evolution_llm`→`apps/evaluation`；kickoff `…-f2-150-knowledge-knowledge-evolution-llm-kickoff.md` |
| 2026-12-01 | 1.6+F2-151 | **F2-151**：`knowledge/evolution_runner`→`apps/evaluation`；kickoff `…-f2-151-knowledge-evolution-runner-kickoff.md` |
| 2026-12-01 | 1.6+F2-152 | **F2-152**：`knowledge/web_result_quality`→`apps/evaluation`；kickoff `…-f2-152-knowledge-web-result-quality-kickoff.md` |
| 2026-12-01 | 1.6+F2-153 | **F2-153**：`knowledge/code_entropy_detector`→`apps/evaluation`；kickoff `…-f2-153-knowledge-code-entropy-detector-kickoff.md` |
| 2026-12-01 | 1.6+F2-154 | **F2-154**：`knowledge/repo_map`→`apps/evaluation`；kickoff `…-f2-154-knowledge-repo-map-kickoff.md` |
| 2026-12-01 | 1.6+F2-155 | **F2-155**：`knowledge/security_view`→`apps/evaluation`；kickoff `…-f2-155-knowledge-security-view-kickoff.md` |
| 2026-12-01 | 1.6+F2-156 | **F2-156**：knowledge 产品面波收口（余核 keep-observe）；kickoff `…-f2-156-knowledge-product-wave-close-kickoff.md` |
| 2026-12-01 | 1.6+F2-157 | **F2-157**：`knowledge/knowledge_validator`→`apps/evaluation`；kickoff `…-f2-157-knowledge-knowledge-validator-kickoff.md` |
| 2026-12-01 | 1.6+F2-158 | **F2-158**：`knowledge/ontology_validator`→`apps/evaluation`；kickoff `…-f2-158-knowledge-ontology-validator-kickoff.md` |
| 2026-12-01 | 1.6+F2-159 | **F2-159**：`knowledge/ontology_case_learning`→`apps/evaluation`；kickoff `…-f2-159-knowledge-ontology-case-learning-kickoff.md` |
| 2026-12-01 | 1.6+F2-160 | **F2-160**：`knowledge/wiki_structured_query`→`apps/evaluation`；kickoff `…-f2-160-knowledge-wiki-structured-query-kickoff.md` |
| 2026-12-01 | 1.6+F2-161 | **F2-161**：`knowledge/knowledge_writeback`→`apps/evaluation`；kickoff `…-f2-161-knowledge-knowledge-writeback-kickoff.md` |
| 2026-12-01 | 1.6+F2-162 | **F2-162**：`knowledge/system_evolver`→`apps/evaluation`；kickoff `…-f2-162-knowledge-system-evolver-kickoff.md` |
| 2026-12-01 | 1.6+F2-163 | **F2-163**：`knowledge/learning_ontology`→`apps/learning`；kickoff `…-f2-163-knowledge-learning-ontology-kickoff.md` |
| 2026-12-01 | 1.6+F2-164 | **F2-164**：knowledge 漏网产品面收口；kickoff `…-f2-164-knowledge-residual-close-kickoff.md` |
| 2026-12-01 | 1.6+F2-165 | **F2-165**：knowledge 余核拆分 scout；kickoff `…-f2-165-knowledge-kernel-split-scout-kickoff.md` |
| 2026-12-01 | 1.6+F2-166 | **F2-166**：`scene_model`→`apps/evaluation`；kickoff `…-f2-166-knowledge-scene-model-kickoff.md` |
| 2026-12-01 | 1.6+F2-167 | **F2-167**：`process_orchestrator`→`apps/evaluation`；kickoff `…-f2-167-knowledge-process-orchestrator-kickoff.md` |
| 2026-12-01 | 1.6+F2-168 | **F2-168**：`sla_monitor`→`apps/evaluation`；kickoff `…-f2-168-knowledge-sla-monitor-kickoff.md` |
| 2026-12-01 | 1.6+F2-169 | **F2-169**：`provenance`→`apps/evaluation`；kickoff `…-f2-169-knowledge-provenance-kickoff.md` |
| 2026-12-01 | 1.6+F2-170 | **F2-170**：`symbol_health`→`apps/evaluation`；kickoff `…-f2-170-knowledge-symbol-health-kickoff.md` |
| 2026-12-01 | 1.6+F2-171 | **F2-171**：knowledge 余核外围剥离收口；kickoff `…-f2-171-knowledge-kernel-periphery-close-kickoff.md` |
| 2026-12-01 | 1.6+F5 | **F5**：满季复测流程立档 + post-F2-171 进度快照（season_day≈1，Q3 仍部分）；kickoff `…-f5-kickoff.md` |
| 2026-12-01 | 1.6+F2-172 | **F2-172**：厚包余核 scout（evo honesty / fact_ledger）；kickoff `…-f2-172-thick-residual-scout-kickoff.md` |
| 2026-12-01 | 1.6+F2-173 | **F2-173**：fact_ledger 纯 Gateway 门→`apps/evaluation/fact_ledger_gateway_gates`；kickoff `…-f2-173-kpipe-fact-ledger-gateway-gates-kickoff.md` |
| 2026-12-01 | 1.6+F2-174 | **F2-174**：厚包余核波收口（honesty/FactLedger 仍 keep-observe）；kickoff `…-f2-174-thick-residual-wave-close-kickoff.md` |
| 2026-12-01 | 1.6+F2-175 | **F2-175**：fact_ledger 纯 `evaluate_*_gate`→`apps/evaluation/fact_ledger_eval_gates`；kickoff `…-f2-175-kpipe-fact-ledger-eval-gates-kickoff.md` |
| 2026-12-01 | 1.6+Q4-B3 | **Q4-B3**：压缩视图不删 Session log 夹具；kickoff `…-q4-b3-compress-view-kickoff.md` |
| 2026-12-01 | 1.6+F4-min | **F4-min**：层边界守卫 ratchet（`check_f4_layer_guards.py`）；kickoff `…-f4-min-kickoff.md` |
| 2026-12-01 | 1.6+F2-176 | **F2-176**：`run_datasource_vendor_matrix_suite`→`apps/evaluation/fact_ledger_eval_suites`；kickoff `…-f2-176-…` |
| 2026-12-01 | 1.6+Q4-mw-min | **Q4-multi-worker-min**：双 worker_id + file lease + cattle resume 夹具；kickoff `…-q4-multi-worker-min-kickoff.md` |
| 2026-12-01 | 1.6+F4-debt-1 | **F4-debt-1**：去掉 tool_selector/memory.embedding/retrieval 的 ST/CE 直载回退；baseline→5；kickoff `…-f4-debt-1-kickoff.md` |
| 2026-12-01 | 1.6+F2-177 | **F2-177**：ledger-bound `run_*_suite` 拆分观察设计（不整迁 FactLedger）；kickoff `…-f2-177-kpipe-suite-split-observe-kickoff.md` |
| 2026-12-01 | 1.6+Q4-mp-min | **Q4-multi-process-min**：真 OS 双进程 file lease + cattle resume；kickoff `…-q4-multi-process-min-kickoff.md` |
| 2026-12-01 | 1.6+F4-debt-2 | **F4-debt-2**：embedding ST 加载→`infra.llm.local_embedding`；kickoff `…-f4-debt-2-kickoff.md` |
| 2026-12-01 | 1.6+F4-debt-3 | **F4-debt-3**：reranker CrossEncoder→`infra.llm.local_reranker`；kickoff `…-f4-debt-3-kickoff.md` |
| 2026-12-01 | 1.6+F4-debt-4 | **F4-debt-4**：Whisper STT→`infra.llm.local_whisper`；baseline 仅 finetune；kickoff `…-f4-debt-4-kickoff.md` |
| 2026-12-01 | 1.6+D-vault-4 | **D-vault-4**：egress forwarder-min 真跳；kickoff `…-d-vault-4-kickoff.md` |
| 2026-12-01 | 1.6+Q6-ttft | **Q6-TTFT-diag**：`/diagnostics/session-ttft`；kickoff `…-q6-ttft-diag-kickoff.md` |
| 2026-12-01 | 1.6+Q6-legacy | **Q6-legacy-exec-min**：production/BACKEND→infra.exec；kickoff `…-q6-legacy-exec-min-kickoff.md` |
| 2026-12-01 | 1.6+Q1-rf | **Q1-redis-force-min**：生产强制 redis lease；kickoff `…-q1-redis-force-min-kickoff.md` |
| 2026-12-01 | 1.6+Q4-mh | **Q4-multi-host-min**：host_id+Redis lease；kickoff `…-q4-multi-host-min-kickoff.md` |
| 2026-12-01 | 1.6+F4-debt-5 | **F4-debt-5**：PaddleOCR→`infra.llm.local_ocr`；kickoff `…-f4-debt-5-kickoff.md` |
| 2026-12-01 | 1.6+Q2-lrh | **Q2-local-real-host-min**：开发者本机当真机验真杀；kickoff `…-q2-local-real-host-min-kickoff.md` |
| 2026-12-01 | 1.6+Q1-lr | **Q1-local-redis-min**：本机 ephemeral redis 真租约；kickoff `…-q1-local-redis-min-kickoff.md` |
| 2026-12-01 | 1.6+Q4-dh | **Q4-dual-home-min**：双 HOME/HOST + 共享 Redis；kickoff `…-q4-dual-home-min-kickoff.md` |
| 2026-12-01 | 1.6+D-vault-5 | **D-vault-5**：egress forwarder daemon-min；kickoff `…-d-vault-5-kickoff.md` |
| 2026-12-01 | 1.6+D-vault-6 | **D-vault-6**：forwarder TLS-min 自签名 HTTPS；kickoff `…-d-vault-6-kickoff.md` |
| 2026-12-01 | 1.6+Q1-rc | **Q1-redis-cluster-min**：本机 3 节点 Cluster 租约；kickoff `…-q1-redis-cluster-min-kickoff.md` |
| 2026-12-01 | 1.6+F4-ex | **F4-finetune-exempt**：finetune transformers 永久豁免；kickoff `…-f4-finetune-exempt-kickoff.md` |
| 2026-12-01 | 1.6+Q6-forbid | **Q6-legacy-exec-forbid**：FORBID fail-closed + caller ratchet；kickoff `…-q6-legacy-exec-forbid-kickoff.md` |
| 2026-12-01 | 1.6+Q6-ttft-r | **Q6-TTFT-file-receipt**：本地 JSON 回执；kickoff `…-q6-ttft-receipt-kickoff.md` |
| 2026-12-01 | 1.6+Q7-rs | **Q7-resume-surface**：resume 附子摘要；kickoff `…-q7-resume-surface-kickoff.md` |
| 2026-12-01 | 1.6+Q7-cf | **Q7-coordinator-fixture**：coord 金路径夹具；kickoff `…-q7-coordinator-fixture-kickoff.md` |
| 2026-12-01 | 1.6+Q7-de | **Q7-diag-edges**：`/diagnostics/session-edges`；kickoff `…-q7-diag-edges-kickoff.md` |
| 2026-12-01 | 1.6+F5-ko | **F5-keep-observe-notes**：真核观察笔记；`…-f5-keep-observe-notes.md` |
| 2026-12-01 | 1.6+Q67-gui | **Q6/Q7 guard+UI**：§91f/§91g + 生产 FORBID + multi-child + SessionHarness；kickoff `…-q6-q7-guard-ui-kickoff.md` |
| 2026-12-03 | 1.6+Q1-rr | **Q1-redis-replica-min**：本机 3 主+3 副本 Cluster 租约；kickoff `…-q1-redis-replica-min-kickoff.md` |
| 2026-12-03 | 1.6+Q2-ci | **Q2-ci-host-min**：CI runner 当真主机真杀；kickoff `…-q2-ci-host-min-kickoff.md` |
| 2026-12-03 | 1.6+Q7-gg | **Q7-gold-gate-min**：`assert_q7_gold_path` 硬门；kickoff `…-q7-gold-gate-min-kickoff.md` |
| 2026-12-03 | 1.6+Q6-rm | **Q6-exec-drivers-removed + TTFT-apm-min**：删光 apps/exec_drivers；APM JSONL；kickoff `…-q6-exec-drivers-removed-kickoff.md` |
| 2026-12-03 | 1.6+F5-mid | **F5 mid-season §91h**：keep-observe 快照；kickoff `…-f5-mid-season-91h-kickoff.md` |
| 2026-12-03 | 1.6+Q7-cpg | **Q7-coord-prod-gate**：coordinator 独立子后强制 assert；kickoff `…-q7-coord-prod-gate-kickoff.md` |
| 2026-12-03 | 1.6+Q7-dbh | **Q7-dual-brain-host-min**：双 host_id 生子 + `list_brain_hosts`；kickoff `…-q7-dual-brain-host-min-kickoff.md` |
| 2026-12-03 | 1.6+Q6-dht | **Q6-dual-host-ttft-min**：双 host TTFT APM 对照；kickoff `…-q6-dual-host-ttft-min-kickoff.md` |
| 2026-12-03 | 1.6+Q6-prh | **Q6-production-remote-hand-min**：production/FORBID 优先 remote_stub\|ssh；kickoff `…-q6-production-remote-hand-min-kickoff.md` |
| 2026-12-03 | 1.6+Q7-rbh | **Q7-resume-brain-hosts-min**：resume_session 附着 `_brain_hosts`；kickoff `…-q7-resume-brain-hosts-min-kickoff.md` |
| 2026-12-03 | 1.6+Q67-dhu | **Q6/Q7-diag-hosts-ui-min**：session-ttft.host_apm + SessionHarness brain_hosts；kickoff `…-q6-q7-diag-hosts-ui-min-kickoff.md` |
| 2026-12-03 | 1.6+Q7-cbh | **Q7-coord-brain-hosts-min**：SubagentResult 附着 brain_hosts/host_id；kickoff `…-q7-coord-brain-hosts-min-kickoff.md` |
| 2026-12-03 | 1.6+F5-rm | **F5-remeasure-q7-cbh**：Q7-cbh 后 F1 余量再计量 unlisted=0；kickoff `…-f5-remeasure-q7-cbh-kickoff.md` |
| 2026-12-03 | 1.6+Q6-feo | **Q6-forbid-embedded-override-min**：生产/FORBID 下 embedded|local 强制远程；kickoff `…-q6-forbid-embedded-override-min-kickoff.md` |
| 2026-12-03 | 1.6+Q7-snb | **Q7-shared-no-brain-hosts-min**：shared 路径不 assert、brain_hosts 空；kickoff `…-q7-shared-no-brain-hosts-min-kickoff.md` |
| 2026-12-03 | 1.6+Q6-phe | **Q6-production-handle-not-embedded-min**：ensure_exec_handle 显式 embedded 仍远程；kickoff `…-q6-production-handle-not-embedded-min-kickoff.md` |
| 2026-12-03 | 1.6+Q3-fug | **Q3-f1-unlisted-gate-min**：pytest 固化 unlisted_hits=0；kickoff `…-q3-f1-unlisted-gate-min-kickoff.md` |
| 2026-12-03 | 1.6+Q7-phi | **Q7-parallel-host-ids-min**：`execute_parallel(host_ids)` 透传多 brain；kickoff `…-q7-parallel-host-ids-min-kickoff.md` |
| 2026-12-03 | 1.6+Q6-erm | **Q6-exec-remap-markers-min**：TTFT markers `requested_backend`/`remapped_from_local`；kickoff `…-q6-exec-remap-markers-min-kickoff.md` |
| 2026-12-03 | 1.6+F5-rm2 | **F5-remeasure-q6-erm**：Q6-erm 后 F1 余量再计量 unlisted=0；kickoff `…-f5-remeasure-q6-erm-kickoff.md` |
| 2026-12-03 | 1.6+Q7-shi | **Q7-sequential-host-ids-min**：`execute_sequential(host_ids)` 透传多 brain；kickoff `…-q7-sequential-host-ids-min-kickoff.md` |
| 2026-12-04 | 1.6+residual-freeze | **残差冻结**：Q1/Q2/Q5/Q6/Q7 挡住达标者为跨机 HA / 物理机 / 企业 CA / 双机编排；Q3 挡在季窗；本机/CI min 停刀。权威表：`ARCHITECTURE_STATUS.md`「残差冻结（2026-12-04）」。禁止无解冻条件再开同构 kickoff 冒充达标推进 |
| 2026-12-01 | 1.6+M2-A06 | **A0-6 M2 双签**：Harness×infra 质变符号升级 CAPABILITIES；纪要 `…-m2-a06-capabilities-review.md` |
| 2026-11-30 | 1.6+G0 | **Phase G**：`failure_attribution` + F3 substrate/kernel 节；见 `harness-os-infra-phase-g-kickoff.md` |
| 2026-11-30 | 1.6+E2 | **E2 writer 租约**：`session_lease` + `resume_session` 防双活写 |
