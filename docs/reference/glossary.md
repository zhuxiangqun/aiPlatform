---
doc_type: Reference
doc_id: AIPLAT_GLOSSARY
last_reviewed: 2026-11-30
status: active
authority: reference
purpose: 全工作区文档术语解释的唯一入口（SSOT）；表格紧凑可检索
scope_in: 传统 OS / 可观测 / 架构分层 / 运行时 / Managed Agents / 平台治理等专名
scope_out: 不替代契约正文；不写成长文教程；API 参数表见 reference/API
owner: 朱向群
version: 2.2
review_cycle: on-change
---

# aiPlat 术语表（Glossary）

> **唯一入口。** 全工作区术语解释只维护本文件；正文禁止复制长定义。  
> **体裁：表格。** 每行一词，便于 Ctrl/Cmd+F 搜「术语」列；禁止再写成大段 `###` 词条。  
> 守卫：`python3 scripts/check_glossary_sync.py --changed --ci`

## 维护规则

| # | 规则 |
| --- | ------ |
| 1 | 新专名 → **同 PR** 在本表对应分组追加一行（术语 / 别名 / 释义 / 备注） |
| 2 | 改定义只改本表；别名可写 `glossary_watch.yaml` |
| 3 | 目标态在「备注」标 `规划`；现状标 `As-Is` 或给入口 |
| 4 | 与代码/契约冲突 → 代码或契约优先，24h 内改本表 |
| 5 | 外文工具名（如 dmesg、ETW）保留原文作「术语」列，中文放释义 |
| 6 | 首次易漏专名加 HTML 注释标记：glossary-need 后跟术语列原文（见 `check_glossary_sync.py`） |
| 7 | 不要把本表写成 ADR / CAPABILITIES / 教程 |

### 同步命令

```bash
python3 scripts/check_glossary_sync.py --check
python3 scripts/check_glossary_sync.py --changed --ci
python3 scripts/check_glossary_sync.py --list
python3 scripts/check_glossary_sync.py --changed --print-stubs
```

**相关**：[harness-os-infra 规划](../architecture/plans/harness-os-infra-managed-agents.md) · [跨层契约](../architecture/system-architecture-contract.md) · [Harness 索引](../../aiPlat-core/docs/harness/index.md) · [watch 别名](./glossary_watch.yaml)

---

## 目录

| 组 | 内容 |
| ---- | ------ |
| [L](#l-传统-os--可观测--内核专名) | dmesg / perf / ETW / ioctl / cgroup…（传统 OS） |
| [A](#a-分层与仓库) | Layer / CoreFacade / 基板… |
| [B](#b-运行时内核与-syscall) | Harness / sys_* / Agent… |
| [C](#c-session--brain--hands) | Managed Agents 对齐用语 |
| [D](#d-资源与两层-os类比) | 语义资源 / 机制策略… |
| [E](#e-记忆上下文与预算) | Memory / context window… |
| [F](#f-安全门控与隔离) | PolicyGate / sandbox… |
| [G](#g-执行编排与恢复) | run_id / checkpoint… |
| [H](#h-模型与-infra) | ModelManager / purpose… |
| [I](#i-平台治理与产品面) | FDE / Builder… |
| [J](#j-文档与工程治理) | As-Is / SSOT… |
| [K](#k-外源对标) | Anthropic 文等 |
| [附录](#附录易混对照) | 易混对 |

---

## L. 传统 OS · 可观测 · 内核专名

> 规划稿/对照文中出现的经典系统术语；**不是** aiPlat 自造词。

| 术语 | 别名 | 释义 | 备注 |
| ------ | ------ | ------ | ------ |
| dmesg | | Linux 打印内核环形缓冲日志，看驱动/硬件/内核报错 | 可观测 |
| perf | | Linux 性能分析工具（采样 CPU、缓存、调度等） | 可观测 |
| ETW | Event Tracing for Windows | Windows 事件追踪框架，内核与应用统一埋点 | 可观测 |
| os_signpost | | macOS/iOS 性能路标 API，配合 Instruments | 可观测 |
| ioctl | | 用户态对设备的控制调用（设备专用命令） | 设备；文章 execute≈ioctl 类比 |
| ABI | Application Binary Interface | 二进制/调用约定兼容面；破 ABI 则旧程序难跑 | Linux：Never break userspace |
| PCB | Process Control Block | 内核里描述进程状态的数据结构 | 进程 |
| MMU | Memory Management Unit | 硬件地址转换与隔离（虚实地址） | 内存 |
| page / 页表 | | 虚拟内存按页映射；页表记录映射关系 | 内存 |
| ASID | Address Space ID | 区分进程地址空间的硬件/内核标签 | 内存 |
| VFS | Virtual File System | 统一文件接口，背后可接不同文件系统 | 存储 |
| inode | | Unix 文件元数据与数据块索引节点 | 存储 |
| journal / 日志文件系统 | | 先记意图再改数据，降低崩溃不一致 | 存储；类比 session 事件日志 |
| cgroup | control group | Linux 限制/计量进程组的 CPU·内存·IO | 配额 |
| namespace | | Linux 隔离 PID/挂载/网络等视图（容器基础） | 隔离 |
| seccomp | | 过滤进程可发的 syscall，收紧能力 | 安全 |
| SELinux / AppArmor | MAC | 强制访问控制，补充传统 Unix 权限 | 安全 |
| capability（Linux） | | 把 root 拆成细粒度特权位 | 安全；≠ aiPlat capability handle |
| ulimit | | 单进程资源上限（FD、文件大小等） | 配额 |
| init | | 用户空间第一个进程 / 系统启动与服务监管 | 恢复 |
| CRIU | | 用户态检查点/恢复进程（Checkpoint/Restore） | 恢复；类比 `resume_session` |
| hypervisor | VMM | 虚拟化监视器，在真硬件上跑多个客户机 OS | 分层类比 |
| container / 容器 | runc 等 | 共享内核的进程隔离打包（ns+cgroup） | 分层类比 |
| JVM / CLR | | 字节码运行时，自带调度与内存管理 | 第二层类 OS |
| Wasm | WebAssembly | 可移植沙箱字节码与 runtime | 第二层类 OS |
| bwrap | bubblewrap | 无特权用户命名空间沙箱，常包命令执行 | 与 os_sandbox 相关 |
| seatbelt | sandbox-exec | macOS 基于配置的沙箱执行 | 与 os_sandbox 相关 |
| IOMMU | | 设备 DMA 地址隔离，防外设乱写内存 | 安全结构类比 |
| LPC / ALPC | | Windows 本地过程调用，进程间高效 IPC | IPC |
| Mach port | | macOS/XNU 消息端口，内核 IPC 一等公民 | IPC |
| pipe / socket / futex | | Unix 常见 IPC 与用户态同步原语 | IPC |
| pets vs cattle | 宠物 vs 牛群 | 宠物须救活；牛群可抛弃重建 | 运维；亦见 Cattle vs Pet |
| TTFT | Time To First Token | 接到任务到首个模型输出 token 的时延 | 性能；Agent 文常用 |

---

## A. 分层与仓库

| 术语 | 别名 | 释义 | 备注 |
| ------ | ------ | ------ | ------ |
| Layer 0 | infra, aiPlat-infra | 基板：模型、连接、存储引擎、（规划）沙箱供给 | 禁业务语义 |
| Layer 1 | core, aiPlat-core | 核心仓：Harness + apps/engine 等 | |
| Layer 2 | platform, aiPlat-platform | API/租户/治理；经 CoreFacade 调 core | 身份注入≠权限裁决 |
| Layer 3 | app, aiPlat-app | 应用端与渠道 | |
| CoreFacade | | platform 访问 core 的唯一门面 | |
| 基板 | substrate | infra 角色别称：供给真资源 | |
| 运行时内核 | runtime kernel | Harness 角色别称：语义调度 + syscall | |
| 用户态 | userspace（Agent） | Agent/Skill/apps，相对 Harness 内核 | ≠ Linux 用户态本身 |

---

## B. 运行时内核与 syscall

| 术语 | 别名 | 释义 | 备注 |
| ------ | ------ | ------ | ------ |
| Harness | | AI 运行时内核：循环、上下文、生命周期、syscall、门控 | `core/harness/`；How not What |
| 媒体能力包 | media pack / Path0 media | 视频理解等垂直能力（catalog、合同、PRD 门禁）；**不算** harness 内核特权 | 实现宜在 `apps/multimodal`；立约见 [harness-media-pack-decouple](../architecture/plans/harness-media-pack-decouple.md) |
| 平台跟踪域 | tracking domain | 平台交付/跟踪图所用本体域 id | 默认 `fde-delivery`；部署用 `AIPLAT_TRACKING_DOMAIN`；代码经 `DomainRouter.tracking_domain()` |
| Syscall | sys_*, 系统调用, system call, syscall | Harness 唯一外部通道（llm/tool/skill/file…）；借自传统 OS「用户态→内核」接口 | 契约 02 |
| Adapter | Infra*Adapter | core→infra 适配；一能力一适配器 | 禁 per-provider 类 |
| infra_bridge | | core 连 infra 能力的桥 | |
| ReActLoop | Loop | Reason→Act→Observe | Loop-first |
| StageRunner | | 阶段执行委托 Loop，不在图内直调 LLM | |
| PipelineEngine | | 多阶段流水线引擎 | 配置驱动 |
| PipelineStageConfig | | 阶段配置＝引擎与业务约定 | |
| Agent | | 会话编排器；≈ Model + Harness | |
| Skill | | 可复用执行单元；非高层策略 | |
| Tool | | 原子外部操作；经 sys_tool_call | |
| MCP | Model Context Protocol | 外部工具协议；仍进统一门控 | `apps/mcp/` |
| Internal Policy | | 决策逻辑；放 apps，禁止冒充 Skill | |

---

## C. Session / Brain / Hands

> Anthropic Managed Agents 用语；aiPlat 部分 As-Is、部分规划。

| 术语 | 别名 | 释义 | 备注 |
| ------ | ------ | ------ | ------ |
| Session | 会话事件面 | 外置耐久事件日志；可切片询问 | ≠ context window；规划强化 |
| Brain | Harness（文章义） | 调模型并路由工具的循环；宜 cattle | |
| Hands | Sandbox（文章义） | 执行环境/工具；execute + provision | 供给偏 infra |
| Managed Agents | | Anthropic 托管 Agent 及三分接口架构 | 非本产品名 |
| Meta-harness | | 只固定外围接口、不绑死具体 harness 实现 | |
| Cattle vs Pet | cattle, pet | 可重建 vs 必须救活 | |
| resume_session | Session 续跑 | 按 sessionId 拉起 worker、读事件尾部续跑 | **As-Is 内部**：`harness/execution/session_events.resume_session`（委托 B0 `resume_from_checkpoint`） |
| SessionEvent | | Session 事件最小 schema（type/seq/run_id/payload） | **As-Is 内部**：`session_events.SessionEvent`；非 CAPABILITIES |
| emit_session_event | | 进度写入唯一门面入口 | **As-Is 内部**：适配 `pipeline_run_events`；B6 守卫 `check_session_progress_bypass.py`（allowlist 空） |
| classify_session_stall | | 从 Session 事件判定卡住域 | **As-Is 内部**：返回 `llm`/`tool`/`policy`；B-Hard |
| ExecHandle | | infra Exec 环境句柄 | **As-Is 内部**：`infra.exec`；远程 hand 经 handle |
| remote_stub | | Phase C 远程 hand CI 夹具后端 | **As-Is**：`is_remote=True`；非本机 docker/bwrap |
| sandbox_dead | | Hand/沙箱死亡错误码 | **As-Is**：FailoverReason / Infra EXEC002 / Core TL005 |
| wake_agent | | 监控：文件变更等触发的 Agent 唤醒 | As-Is：`monitoring/wake_agent.py` |
| wake_scheduler | | 调度：定时唤醒任务 | As-Is：`scheduler/wake_scheduler.py` |
| provision | 供给 | 按需创建沙箱/环境 | 规划；lazy hands |

---

## D. 资源与两层 OS 类比

| 术语 | 别名 | 释义 | 备注 |
| ------ | ------ | ------ | ------ |
| 两层 OS | substrate × runtime kernel | infra 基板 + Harness 语义内核；非两套桌面 OS | |
| 语义资源 | | token/上下文/session/tool/run 预算等 | 相对物理 CPU/RAM |
| D1–D12 | | 规划稿借用的 OS 十二能力维 | 非内核子系统号 |
| 机制 vs 策略 | mechanism vs policy | 内核通用能力 vs 业务配置行为 | 目标：机制在 Harness |

---

## E. 记忆、上下文与预算

| 术语 | 别名 | 释义 | 备注 |
| ------ | ------ | ------ | ------ |
| Context window | 上下文窗口 | 送入模型的消息视图 | ≠ Session 真相 |
| MemoryManager | Memory | 记忆装配与分层持久 | |
| Working | | 热上下文 | 记忆层 |
| Episodic | | 情节/摘要 | 记忆层 |
| Semantic | | 长期可检索 | 记忆层 |
| Compaction | 上下文压缩 | 压窗口：摘要/裁剪/替换 | 勿毁 session 日志（目标） |
| ContextBus | | 分层上下文注入总线 | 有 token 预算 |
| Token budget | token 预算 | run/stage/注入的语义配额 | |
| Prompt cache | | 模型侧稳定前缀缓存 | 禁中途破坏前缀 |

---

## F. 安全、门控与隔离

| 术语 | 别名 | 释义 | 备注 |
| ------ | ------ | ------ | ------ |
| PolicyGate | | 工具/技能策略门；syscall 链裁决点 | |
| ApprovalGate | HITL | 人工审批与人在回路暂停恢复 | |
| 审批豁免台账 | approval_exemption | P0-G：具名审批人 + 到期日的 ASK/EXTERNAL 放行条目；到期或 revoke 失效；hard floor 不可豁免 | As-Is：YAML + `/platform/approvals/exemptions` + `/core/approvals` |
| capability handle | 能力句柄 | 授权句柄；减少明文路径检查 | 规划；≠ Linux capability |
| Secret handle | vault proxy | 环境只持引用；infra 代理取密 | 规划 |
| OS sandbox | os_sandbox | bwrap/seatbelt 等命令包装隔离 | As-Is 在 harness；宜沉 infra |
| fail-open | | 无沙箱仍执行 | 偏开发 |
| fail-closed | | 无沙箱则拒绝 | 偏生产 |
| PII 脱敏 | | 进模型前掩码敏感信息 | |
| 租户隔离 | tenant isolation | 按 tenant/collection/domain 隔数据 | |

---

## G. 执行、编排与恢复

| 术语 | 别名 | 释义 | 备注 |
| ------ | ------ | ------ | ------ |
| run_id | | 一次运行 ID | |
| session_id | | 会话/事件空间 ID | |
| trace_id | | 追踪 ID | syscall 应带 |
| span_id | | 片段 ID | |
| Checkpoint | | 进度快照，供 resume | |
| resume | resume_from_checkpoint | 从暂停/检查点继续 | |
| failure_strategy | | 失败：整管线失败/跳过/fallback | 配置 |
| FanOut | | 并行扇出 | |
| Subagent | | 子 Agent；回父须摘要 | |
| Handoff | | 阶段交接五要素 | |
| daemon_jobs | | 平台后台任务托管 | ≠ ReAct 内核 |
| ExecutionStore | | 执行耐久存储 | Session 门面宜收敛 |

---

## H. 模型与 infra

| 术语 | 别名 | 释义 | 备注 |
| ------ | ------ | ------ | ------ |
| ModelManager | | infra 唯一模型目录 | core 禁第二目录 |
| best_model_for_purpose | | 按 purpose 选模入口 | |
| purpose | 选模用途 | chat/code_gen 等场景标签 | |
| Model tier | T1–T5 | 复杂度分档路由 | 配置驱动 |
| unified_pipeline | | infra 统一推理/能力管道 | |
| local_only | AIPLAT_LOCAL_ONLY | 强制/偏向本地模型 | |

---

## I. 平台治理与产品面

| 术语 | 别名 | 释义 | 备注 |
| ------ | ------ | ------ | ------ |
| 生成物 | artifact（工厂） | 工厂产出的应用/包 | 须评估接线 |
| CAPABILITIES | AIPLAT_CAPABILITIES.md | 能力清单真相源之一 | |
| capability_registry.yaml | | 能力注册表；与 CAPABILITIES 双检 | |
| DomainRouter | | 查询→知识域路由 | 禁硬编码域名 |
| Ontology | | 领域本体 | 非设备管理 |
| GraphIndex | | 知识图索引 | |
| FDE | | 交付/诊断产品面 | ≠ Harness 机制 |
| 进场三问 | EntryThree / fdeEntryThree | 可交 Agent 前书面三问（知什么/算正确/错到哪） | 唯一实现；EntryTriad 未合入勿当第二路径 |
| Builder | | 应用/Agent 工厂能力 | |
| COMPAT | asset_compat / COMPAT.yaml | 外源/工作区资产兼容真源：按 kind 的 **tier** + 推导 `schedulable` | As-Is：`asset_compat.py`；契约 82–85 |
| admit | admit_capability_asset | 工厂与单独创建共用的准入回执入口；只出薄 lifecycle + 映射，不替换 tier | As-Is：`asset_admit.py`；P0–P5 见 capability-asset-unified-lifecycle |
| 一键晋升 | promote_factory_assets_to_workspace | 工厂 app 资产显式写入工作区应用库；deploy **不得**静默写 | As-Is；守卫 §98f |
| 可绑投影 | list_bindable_capabilities | 运行时 HANDLERS+ToolRegistry+MCP∩allowlist+窄 Engine Skill；**非** capability_registry | As-Is；守卫 §98f |
| chat_ok | Agent 对话可用 | Agent COMPAT：`schedulable = chat_ok`；含 `needs_binding` | As-Is；全功能看 `full_ok` |
| 资产 lifecycle | draft/ready/published/listed/deprecated | 审批/上架轴，与 COMPAT tier **正交** | As-Is tools `lifecycle.py`；读侧 `enabled`→draft |

---

## J. 文档与工程治理

| 术语 | 别名 | 释义 | 备注 |
| ------ | ------ | ------ | ------ |
| As-Is | | 当前代码事实（须证据） | |
| To-Be | | 规划目标（须标明） | 禁写成已实现 |
| clause-sync | | 规约/契约与代码冲突后的同步标注 | |
| architecture_guard | | 架构守卫脚本/规则 | |
| defect-gate | 零发现回执 | 宣称完成/PR/push 前缺陷门禁 | |
| DOCUMENT_SYSTEM | | 文档体系规范 | 指定本术语表路径 |
| SSOT | Single Source of Truth | 某类信息唯一权威源 | 本表＝术语 SSOT |

---

## K. 外源/对标

| 术语 | 别名 | 释义 | 备注 |
|------|------|------|------|
| Managed Agents 文 | Anthropic 文 | 《Scaling Managed Agents with stable interfaces》 | <https://www.anthropic.com/research/managed-agents> |

---

## 附录：易混对照

| 对 | 辨析 |
| ---- | ------ |
| Session vs context window | 耐久可问日志 vs 装入模型的视图 |
| Harness vs core 整仓 | 运行时内核 vs 含 apps 的整仓 |
| Harness vs infra | 语义调度 vs 基板供给 |
| Tool vs Skill vs Policy | 原子操作 vs 能力单元 vs 决策逻辑 |
| os_sandbox vs Hands | 命令包装 vs 环境生命周期 |
| Linux capability vs capability handle | 内核特权位 vs Agent 授权句柄 |
| dmesg/perf/ETW vs syscall trace | 宿主 OS 可观测 vs Agent 运行时追踪 |
| 两层 OS vs 双桌面系统 | substrate+runtime kernel，不是两套 Windows |

---

## 修订记录

| 日期 | 版本 | 说明 |
| ------ | ------ | ------ |
| 2026-11-30 | 1.0–1.1 | 初建 SSOT + 同步守卫 |
| 2026-11-30 | 2.0 | **改表格体裁**；新增 L 组传统 OS 专名（dmesg/perf/ETW/ioctl/cgroup…） |
| 2026-11-30 | 2.1 | 区分 `resume_session`（规划）vs `wake_agent` / `wake_scheduler`（As-Is），纠正「Pipeline 部分 As-Is」误述 |
| 2026-11-30 | 2.2 | Phase B：`resume_session` / `SessionEvent` / `emit_session_event` 标 As-Is 内部符号 |
