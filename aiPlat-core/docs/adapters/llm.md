---
doc_type: Reference
last_reviewed: 2026-11-30
status: active
authority: supporting
---

# 适配器层 (Adapters)（设计真值：以代码事实为准）

> LLM / Embedding / Rerank / Audio / OCR 等对外模型能力的适配边界。

## 一句话定义

**生产路径经 infra**：core 不维护 per-provider 适配器文件；统一 `Infra*Adapter` → `aiPlat-infra` ModelManager / LLMClient。

## As-Is 布局（2026-11-30）

```
core/harness/infrastructure/
├── infra_llm_adapter.py          # InfraLLMAdapter（生产 LLM）
├── infra_embedding_adapter.py
├── infra_reranker_adapter.py
├── infra_audio_adapter.py
├── infra_ocr_adapter.py
└── infra_bridge.py               # core→infra 桥

core/adapters/llm/                # 测试/脚本用，非生产多 provider 树
├── base.py
├── mock_adapter.py
└── scripted_adapter.py
```

**已删除 / 勿再写**：`openai_adapter.py` / `anthropic_adapter.py` / `local_adapter.py`；`harness/infrastructure/langchain/` 目录不存在。

OpenAI / DeepSeek / Qwen / LM Studio 等兼容协议在 **infra** 侧合并（如 `openai_compatible`），core 只选模与调用。

## 选模

- 统一：`best_model_for_purpose(purpose)` → 注入适配器  
- 禁止各模块直接读 `AIPLAT_*_MODEL` 碎片化路由（见跨层 / 根 CLAUDE 规约）

## 与 Harness 的关系

| 组件 | 关系 |
|------|------|
| `sys_llm_generate` | 经注入的 InfraLLMAdapter / 选模管道 |
| `execution/loop` | Loop 推理调用同一模型通道 |
| `core/adapters/llm` | mock/scripted 供单测与夹具 |

## 证据索引

- `core/harness/infrastructure/infra_llm_adapter.py`：`InfraLLMAdapter`
- `ls core/adapters/llm` → 仅 base/mock/scripted
- `test ! -d core/harness/infrastructure/langchain`

## 相关文档

- [架构总览](../architecture/index.md)
- [ARCHITECTURE_STATUS 增量对账](../ARCHITECTURE_STATUS.md)
- 根 `docs/architecture/system-architecture-contract.md`（模型层级 MUST）
