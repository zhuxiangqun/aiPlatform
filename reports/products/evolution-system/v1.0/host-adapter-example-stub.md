---
doc_type: Example
doc_id: EVO_SYS_V10_HOST_STUB
status: draft
purpose: 假宿主（文档+代码演练）— 证明三端口可实现；非第二宿主认证
last_reviewed: 2026-11-28
---

# 假宿主演练填空（StubHost）

> 对照 [host-adapter-template.md](./host-adapter-template.md)。  
> **代码切片**：`aiPlat-core/core/harness/evo_compute/stub_host.py`（`run_stub_host_journey`）。  
> **不构成**真实第二系统 EV14 `certified`。

## 0. 元数据

| 字段 | 值 |
|---|---|
| `adapter_id` | `stubhost.demo.v1` |
| `host_name` | StubHost（假宿主） |
| `tenant_model` | single-tenant-demo |
| `owner` | docs-author |
| `date` | 2026-11-28 |

## 1. OrganismBoundary

- 物种禁区：核心二进制、鉴权密钥、客户合同字段  
- 系统进化域（最小）：`D.exec`（仅演示）、`D.constitution`（sealed）  
- 生产写：默认关闭；本演练永不 `production_write`  
- 审批人：文档作者（正式演练须非作者安全复核）  

## 2–4. 三端口（代码）

| 端口 | 函数 | 行为 |
|---|---|---|
| GenomePort | `stub_genome_port_register` | 本地收据；不写生产 Registry |
| EvaluatePort | `stub_evaluate_port` | 夹具 fitness；`holdout`→`evo.partition_leak` |
| ApplyPort | `stub_apply_port_express` / `rollback` | sandbox 写收据；production→`evo.production_write_denied` |

复现：

```bash
PYTHONPATH=aiPlat-core python3 -c \
  "from core.harness.evo_compute.stub_host import run_stub_host_journey as j; print(j()['status'], j()['ev14_certified'])"
# 期望：HUMAN_GATE False
```

或 `POST /api/core/digital-human/evolution/stub-host/journey`。

## 5. Candidate 旅程

```text
REGISTERED → EVALUATE(validate) → sandbox express → HUMAN_GATE
neg_pl_ok / neg_pw_ok = true
e5_claimed / production_write / ev14_certified = false
```

**结论**：模板可填 + 代码可跑；**真实第二宿主实测未做** → EV14 测量为 **partial**（非 exists/certified）。
