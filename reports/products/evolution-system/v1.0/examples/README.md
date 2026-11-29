---
doc_type: Index
doc_id: EVO_SYS_V10_EXAMPLES
status: draft
purpose: 进化系统规范示例（非运行断言）
---

# 示例

| 文件 | 对应附录 |
|---|---|
| `genome.routing.weights.v1.example.json` | B Genome（含 `domain_id: D.exec`） |
| `genome.discrete.timeout.example.json` | B discrete + EV09 样例（非认证） |
| `genome.consultant.persona.v1.example.json` | D.interaction 顾问人格 Genome（批准仅回执；非认证） |
| `genome.evo.budget_limits.v1.example.json` | D.evolution 预算上限 Genome（草案回执；不改 policy；非认证） |
| `genome.pipeline.stage_combo.v1.example.json` | D.exec 阶段组合 Genome（沙箱回执；不改 Pipeline/全局路由；非认证） |
| `genome.retrieval.rrf_fusion.v1.example.json` | D.knowledge RRF 融合 Genome（沙箱回执；不改检索热路径；非认证） |
| `genome.evo.population_size.v1.example.json` | D.evolution 种群规模 Genome（草案回执；不改 orchestrator 默认；非认证） |
| `candidate.human_gate.example.json` | C Candidate + O 诚实锁 |
| `domain.D.exec.example.yaml` | K 单域注册卡 |
| `experiment.example.json` | L 实验对象（进化管理） |

校验（可选，需本机 `jsonschema`）：

```bash
# 结构完整性仍以标准包 validate_schemas_v1.0.py 为准
python3 docs/standards/evolution-system/v1.0/schemas/validate_schemas_v1.0.py
```

示例通过 ≠ 实现 certified。
