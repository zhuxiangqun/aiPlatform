# srs_delivery_review

| 阶段 | 状态 |
|------|------|
| R0 | 已冻结（rubric 1.0.1） |
| R1 | 已迁核：handler 唯一执行源；Facade 直连 Skill |
| R4 | gold fixtures + recorded + `run_gold.py`；`record_with_llm.py` 可真 LLM 重录 |
| 复用 | `apps.yaml` 已登记；`pipeline_stage.yaml`；小朱口令 `fde.srs_delivery_review` |
| 验收 | `fixtures/g_v22_acceptance.md` + `recorded/g_v22_acceptance_result.json` |

| 文件 | 作用 |
|------|------|
| `handler.py` | Step0–5 管线 + `review_requirement_for_delivery` |
| `excerpt.py` / `toc.py` / `normalize.py` | 精读 / 结构地图 / 归一校准 |
| `judge_prompt.md` | Step3 LLM 判定模板（唯一运行时 prompt） |
| `SKILL.md` / `rubric.yaml` / `schema.md`+`schema.json` | SOP / 数值 / 契约 |
| `eval/gold/manifest.yaml` | 量化断言（fixtures R4） |

旧路径：`apps/fde/service/requirement_review.py` 为 **deprecated 转调壳**；`apps/fde/prompts/requirement_review.md` 已废弃桩。

冲突裁决：`rubric.yaml` > `schema.md` > `SKILL.md`。
