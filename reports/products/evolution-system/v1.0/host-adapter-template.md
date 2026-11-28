---
doc_type: Template
doc_id: EVO_SYS_V10_HOST_ADAPTER_TMPL
status: draft
authority: supporting
created: 2026-11-28
last_reviewed: 2026-11-28
purpose: 第二宿主接入进化协处理器的文档模板（EV03/EV14）
---

# 宿主适配器模板（Genome / Evaluate / Apply）

> 填写本模板并附演练记录后，才允许宣称「该宿主可被进化辅系统辅助」。  
> **不要求**改 aiPlat 内核；宿主侧可先用脚本/配置实现三端口语义。

## 0. 元数据

| 字段 | 填写 |
|---|---|
| `adapter_id` | |
| `host_name` | |
| `tenant_model` | |
| `owner` | |
| `approvers` | |
| `date` | |

## 1. OrganismBoundary（附一页纸或链接）

- [ ] 物种禁区已列  
- [ ] **系统进化域清单**已列（`D.*`；不得只用「N 个健康目标」代替）  
- [ ] 生产写模型已列  
- [ ] 审批人已列  

## 2. GenomePort

| 检查项 | 结果 |
|---|---|
| 能 `register` 至少 1 个 Genome（过 schema） | ☐ |
| `fields` 白名单非空；含 evaluation_profile / rollback / mutable | ☐ |
| `mutable:false` 时拒绝搜索 | ☐ |

附：Genome JSON 路径 `./examples/` 或宿主仓库路径：________

## 3. EvaluatePort

| 检查项 | 结果 |
|---|---|
| `evaluate(candidate, tune)` 返回 fitness + evidence | ☐ |
| `validate` 可用于选型 | ☐ |
| 进化过程 **不能** 读 holdout 标签（负向说明或测试） | ☐ |
| 硬约束违规 → 不进前沿 | ☐ |

附：复现命令：________

## 4. ApplyPort

| 检查项 | 结果 |
|---|---|
| `express(..., env=sandbox)` 成功 | ☐ |
| `express(..., env=production)` **无令牌失败** | ☐ |
| 有人批令牌后的生产表达路径已文档化（或明确「本演练不做」） | ☐ |
| `rollback(candidate_id)` 可执行或 `rollback_unavailable`+理由 | ☐ |

## 5. 一次完整 Candidate 旅程（最小）

```text
REGISTERED → EVALUATING → RANKED → SAFETY_PASSED → HUMAN_GATE
（本演练可在 HUMAN_GATE 停止；production_write 保持 false）
```

| 字段 | 值 |
|---|---|
| `candidate_id` | |
| `genome_id` | |
| 最终 `status` | |
| `e5_claimed` | false |
| `production_write` | false |

## 6. 签署

| 角色 | 姓名 | 日期 |
|---|---|---|
| 宿主 owner | | |
| 安全复核（建议非作者） | | |
