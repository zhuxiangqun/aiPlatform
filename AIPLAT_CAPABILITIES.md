---
total_capabilities: 5278
last_updated: 2026-12-12
version: "30.16"
auto_sync: true
core_guarantees:
  auto:  # 23 active, 0 missing
    - id: llm_circuit_breaker
      description: "LLM 熔断器：5次连续失败→断路30s"
      paths:
        - aiPlat-core/core/harness/syscalls/llm.py::140
        - aiPlat-core/core/harness/syscalls/llm.py::1442
        - aiPlat-core/core/harness/syscalls/llm.py::2131
        - aiPlat-core/core/harness/syscalls/llm.py::2203
    - id: pii_detection
      description: "PII 脱敏：手机/身份证/邮箱/银行卡自动替换"
      paths:
        - aiPlat-core/core/harness/syscalls/llm.py::545
    - id: injection_guard
      description: "提示词注入防护：6条正则+特殊token过滤+覆盖保护"
      paths:
        - aiPlat-core/core/harness/syscalls/llm.py::380
        - aiPlat-core/core/harness/syscalls/llm.py::396
        - aiPlat-core/core/harness/syscalls/llm.py::414
        - aiPlat-core/core/harness/syscalls/llm.py::420
        - aiPlat-core/core/harness/syscalls/llm.py::422
        - aiPlat-core/core/harness/syscalls/llm.py::422
        - aiPlat-core/core/harness/syscalls/llm.py::504
        - aiPlat-core/core/harness/syscalls/llm.py::518
        - aiPlat-core/core/harness/syscalls/llm.py::1684
        - aiPlat-core/core/harness/syscalls/llm.py::1702
        - aiPlat-core/core/harness/syscalls/llm.py::1722
        - aiPlat-core/core/harness/syscalls/llm.py::1760
        - aiPlat-core/core/harness/syscalls/llm.py::1762
        - aiPlat-core/core/harness/syscalls/llm.py::1766
    - id: immune_memory
      description: "ImmunMemory 攻击模式防御"
      paths:
        - aiPlat-core/core/harness/syscalls/llm.py::532
        - aiPlat-core/core/harness/syscalls/llm.py::1510
        - aiPlat-core/core/harness/syscalls/llm.py::1518
    - id: claude_md_injection
      description: "CLAUDE.md 架构规约注入"
      paths:
        - aiPlat-core/core/harness/syscalls/llm.py::617
        - aiPlat-core/core/harness/syscalls/llm.py::904
    - id: wiki_circuit_breaker
      description: "Wiki 检索熔断器"
      paths:
        - aiPlat-core/core/harness/syscalls/retrieval.py::1024
        - aiPlat-core/core/harness/syscalls/retrieval.py::1100
        - aiPlat-core/core/harness/syscalls/retrieval.py::1100
        - aiPlat-core/core/harness/syscalls/retrieval.py::1238
        - aiPlat-core/core/harness/syscalls/retrieval.py::1260
        - aiPlat-core/core/harness/syscalls/retrieval.py::1272
    - id: rate_limiter
      description: "模型调用限流：并发控制+cooldown"
      paths:
        - aiPlat-core/core/harness/syscalls/llm.py::2111
        - aiPlat-core/core/harness/syscalls/llm.py::2111
        - aiPlat-core/core/harness/syscalls/llm.py::2113
    - id: memory_build_context
      description: "四层记忆注入（Working/Episodic/Semantic/TaskSkill）"
      paths:
        - aiPlat-core/core/harness/syscalls/llm.py::1424
    - id: memory_save_interaction
      description: "交互记忆保存（Episodic）"
      paths:
        - aiPlat-core/core/harness/syscalls/llm.py::1344
    - id: context_compression_5level
      description: "5 级上下文压缩"
      paths:
        - aiPlat-core/core/harness/memory/compression.py::223
        - aiPlat-core/core/harness/memory/compression.py::1108
        - aiPlat-core/core/harness/memory/compression.py::1118
        - aiPlat-core/core/harness/memory/manager.py::75
        - aiPlat-core/core/harness/memory/manager.py::335
        - aiPlat-core/core/harness/execution/loop/inference.py::44
        - aiPlat-core/core/harness/execution/loop/inference.py::48
        - aiPlat-core/core/harness/execution/loop/inference.py::404
        - aiPlat-core/core/harness/execution/loop/inference.py::405
    - id: semantic_cache
      description: "语义缓存 L1(MD5)+L2(Cosine≥0.95)"
      paths:
        - aiPlat-core/core/apps/agents/materials_chat.py::257
        - aiPlat-core/core/apps/agents/materials_chat.py::257
        - aiPlat-core/core/apps/agents/materials_chat.py::259
        - aiPlat-core/core/apps/agents/materials_chat.py::265
        - aiPlat-core/core/apps/agents/materials_chat.py::544
        - aiPlat-core/core/apps/agents/materials_chat.py::544
        - aiPlat-core/core/apps/agents/materials_chat.py::545
        - aiPlat-core/core/harness/knowledge/semantic_cache_hook.py::4
        - aiPlat-core/core/harness/knowledge/semantic_cache_hook.py::5
        - aiPlat-core/core/harness/knowledge/semantic_cache_hook.py::15
        - aiPlat-core/core/harness/knowledge/semantic_cache_hook.py::18
        - aiPlat-core/core/harness/knowledge/semantic_cache_hook.py::24
        - aiPlat-core/core/harness/knowledge/semantic_cache_hook.py::24
        - aiPlat-core/core/harness/knowledge/semantic_cache_hook.py::26
        - aiPlat-core/core/harness/knowledge/semantic_cache_hook.py::43
        - aiPlat-core/core/harness/knowledge/semantic_cache_hook.py::54
        - aiPlat-core/core/harness/knowledge/semantic_cache_hook.py::54
        - aiPlat-core/core/harness/knowledge/semantic_cache_hook.py::56
    - id: hallucination_tracker
      description: "幻觉检测：GraphIndex 事实验证"
      paths:
        - aiPlat-core/core/harness/syscalls/llm.py::2540
        - aiPlat-core/core/harness/syscalls/llm.py::2540
        - aiPlat-core/core/harness/syscalls/llm.py::2542
    - id: quality_recording
      description: "质量评分记录（异步，fire-and-forget）"
      paths:
        - aiPlat-core/core/harness/utils/model_injection.py::57
        - aiPlat-core/core/harness/utils/model_injection.py::73
        - aiPlat-core/core/harness/utils/model_injection.py::1235
        - aiPlat-core/core/harness/utils/model_injection.py::1309
        - aiPlat-core/core/harness/utils/model_injection.py::1327
        - aiPlat-core/core/harness/utils/model_injection.py::1329
        - aiPlat-core/core/harness/utils/model_injection.py::1337
    - id: prompt_assembler
      description: "Prompt 动态组装（工具/技能/记忆/budget）"
      paths:
        - aiPlat-core/core/harness/syscalls/llm.py::1839
        - aiPlat-core/core/harness/syscalls/llm.py::1909
        - aiPlat-core/core/harness/syscalls/llm.py::1909
    - id: policy_gate
      description: "PolicyGate 权限检查（sys_tool_call入口）"
      paths:
        - aiPlat-core/core/harness/syscalls/tool.py::5
        - aiPlat-core/core/harness/syscalls/tool.py::20
        - aiPlat-core/core/harness/syscalls/tool.py::49
        - aiPlat-core/core/harness/syscalls/tool.py::55
        - aiPlat-core/core/harness/syscalls/tool.py::451
        - aiPlat-core/core/harness/syscalls/tool.py::463
        - aiPlat-core/core/harness/syscalls/tool.py::470
        - aiPlat-core/core/harness/syscalls/tool.py::472
    - id: approval_gate
      description: "ApprovalGate 危险操作审批"
      paths:
        - aiPlat-core/core/harness/context/engine.py::635
        - aiPlat-core/core/harness/context/engine.py::642
        - aiPlat-core/core/harness/context/engine.py::1095
        - aiPlat-core/core/harness/context/engine.py::1102
    - id: tool_drift_detector
      description: "工具漂移检测"
      paths:
        - aiPlat-core/core/harness/syscalls/tool.py::785
        - aiPlat-core/core/harness/syscalls/tool.py::785
        - aiPlat-core/core/harness/syscalls/tool.py::786
    - id: token_budget_management
      description: "Token 预算管理"
      paths:
        - aiPlat-core/core/harness/execution/loop/inference.py::234
        - aiPlat-core/core/harness/execution/loop/inference.py::248
        - aiPlat-core/core/harness/execution/loop/inference.py::248
        - aiPlat-core/core/harness/execution/loop/inference.py::256
        - aiPlat-core/core/harness/execution/loop/inference.py::256
        - aiPlat-core/core/harness/execution/loop/inference.py::264
        - aiPlat-core/core/harness/execution/loop/inference.py::270
        - aiPlat-core/core/harness/execution/loop/inference.py::290
        - aiPlat-core/core/harness/execution/loop/inference.py::377
        - aiPlat-core/core/harness/execution/loop/inference.py::387
        - aiPlat-core/core/harness/execution/loop/inference.py::390
        - aiPlat-core/core/harness/execution/loop/inference.py::408
    - id: model_health_tracking
      description: "模型健康自适应跟踪"
      paths:
        - aiPlat-core/core/harness/utils/model_injection.py::1057
        - aiPlat-core/core/harness/utils/model_injection.py::1070
        - aiPlat-core/core/harness/utils/model_injection.py::1245
        - aiPlat-core/core/harness/utils/model_injection.py::1256
        - aiPlat-core/core/harness/utils/model_injection.py::1275
        - aiPlat-core/core/harness/utils/model_injection.py::1280
        - aiPlat-infra/infra/management/model/manager.py::537
        - aiPlat-infra/infra/management/model/manager.py::621
        - aiPlat-infra/infra/management/model/manager.py::622
    - id: experience_vector
      description: "经验向量（Loop+Pipeline 存入）"
      paths:
        - aiPlat-core/core/harness/execution/loop/_facade.py::1556
        - aiPlat-core/core/harness/execution/loop/_facade.py::1562
        - aiPlat-core/core/harness/execution/loop/_facade.py::1750
        - aiPlat-core/core/harness/execution/loop/_facade.py::1829
        - aiPlat-core/core/harness/execution/loop/_facade.py::1876
        - aiPlat-core/core/harness/execution/loop/_facade.py::1882
        - aiPlat-core/core/harness/execution/loop/_facade.py::1914
        - aiPlat-core/core/harness/execution/loop/_facade.py::1917
        - aiPlat-core/core/harness/execution/loop/_facade.py::1933
        - aiPlat-core/core/harness/execution/loop/_facade.py::1958
        - aiPlat-core/core/harness/execution/loop/_facade.py::1973
        - aiPlat-core/core/harness/execution/loop/_facade.py::2006
        - aiPlat-core/core/harness/execution/pipeline_engine.py::3065
    - id: seci_knowledge_spiral
      description: "SECI 知识螺旋（POST_LOOP→atom→convergence）"
      paths:
        - aiPlat-core/core/harness/knowledge/seci_engine.py::2
        - aiPlat-core/core/harness/knowledge/seci_engine.py::2
        - aiPlat-core/core/harness/knowledge/seci_engine.py::12
        - aiPlat-core/core/harness/knowledge/seci_engine.py::24
        - aiPlat-core/core/harness/knowledge/seci_engine.py::39
        - aiPlat-core/core/harness/knowledge/seci_engine.py::84
        - aiPlat-core/core/harness/knowledge/seci_engine.py::93
        - aiPlat-core/core/harness/knowledge/seci_engine.py::104
        - aiPlat-core/core/harness/knowledge/seci_engine.py::178
        - aiPlat-core/core/harness/knowledge/seci_engine.py::200
        - aiPlat-core/core/harness/knowledge/seci_engine.py::206
        - aiPlat-core/core/harness/knowledge/seci_engine.py::214
        - aiPlat-core/core/harness/knowledge/seci_engine.py::234
        - aiPlat-core/core/harness/knowledge/seci_engine.py::241
        - aiPlat-core/core/harness/knowledge/seci_engine.py::276
        - aiPlat-core/core/harness/knowledge/seci_engine.py::317
        - aiPlat-core/core/harness/knowledge/seci_engine.py::327
        - aiPlat-core/core/harness/knowledge/seci_engine.py::378
        - aiPlat-core/core/harness/knowledge/seci_engine.py::387
        - aiPlat-core/core/harness/knowledge/seci_engine.py::400
        - aiPlat-core/core/harness/knowledge/seci_engine.py::419
        - aiPlat-core/core/harness/knowledge/seci_engine.py::432
        - aiPlat-core/core/harness/knowledge/seci_engine.py::436
        - aiPlat-core/core/harness/knowledge/seci_engine.py::436
        - aiPlat-core/core/harness/knowledge/seci_engine.py::440
        - aiPlat-core/core/harness/knowledge/seci_engine.py::440
        - aiPlat-core/core/harness/knowledge/seci_engine.py::441
        - aiPlat-core/core/harness/knowledge/seci_engine.py::442
        - aiPlat-core/core/harness/knowledge/seci_engine.py::443
        - aiPlat-core/core/harness/knowledge/seci_engine.py::444
        - aiPlat-core/core/harness/knowledge/seci_engine.py::444
        - aiPlat-core/core/harness/knowledge/seci_engine.py::445
        - aiPlat-core/core/harness/knowledge/seci_engine.py::448
        - aiPlat-core/core/harness/knowledge/seci_engine.py::449
        - aiPlat-core/core/harness/knowledge/seci_engine.py::449
        - aiPlat-core/core/harness/knowledge/seci_engine.py::451
        - aiPlat-core/core/harness/knowledge/seci_engine.py::462
        - aiPlat-core/core/harness/knowledge/seci_engine.py::484
        - aiPlat-core/core/harness/knowledge/seci_engine.py::506
        - aiPlat-core/core/harness/knowledge/seci_engine.py::517
        - aiPlat-core/core/harness/knowledge/seci_engine.py::544
        - aiPlat-core/core/harness/knowledge/seci_engine.py::544
        - aiPlat-core/core/harness/knowledge/seci_engine.py::549
        - aiPlat-core/core/harness/knowledge/seci_engine.py::549
        - aiPlat-core/core/harness/knowledge/seci_engine.py::560
        - aiPlat-core/core/harness/knowledge/seci_engine.py::561
        - aiPlat-core/core/harness/knowledge/seci_engine.py::568
        - aiPlat-core/core/harness/knowledge/seci_engine.py::571
        - aiPlat-core/core/harness/knowledge/seci_engine.py::571
        - aiPlat-core/core/harness/knowledge/seci_engine.py::573
    - id: skill_crystalization
      description: "Skill 晶体化（pipeline完成→TaskSkill→SkillRegistry）"
      paths:
        - aiPlat-core/core/harness/execution/pipeline_engine.py::3028
    - id: feedback_loops
      description: "交互反馈回路"
      paths:
        - aiPlat-core/core/harness/execution/loop/_facade.py::1433
        - aiPlat-core/core/harness/execution/loop/_facade.py::1435
        - aiPlat-core/core/harness/execution/loop/_facade.py::1459
        - aiPlat-core/core/harness/execution/loop/_facade.py::1461

  configurable:  # 27 consumed by engine
    - id: agent_type
      field: PipelineStageConfig.agent_type
      description: "See ~/.aiplat/registry/agent_types.yaml for valid values (single source of truth)"
      schema_default: "react"
      consumed_at:
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4215
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4084
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4215
        - aiPlat-core/core/harness/execution/pipeline_engine.py::7071
    - id: capability_profile
      field: PipelineStageConfig.capability_profile
      schema_default: "auto"
      consumed_at:
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4164
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4191
    - id: chain_skill_after
      field: PipelineStageConfig.chain_skill_after
      description: "Auto-execute another skill after this stage completes"
      schema_default: ""
      consumed_at:
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4619
    - id: completeness_check
      field: PipelineStageConfig.completeness_check
      description: "{input_artifact, output_key, max_per_call}"
      schema_default: null
      consumed_at:
        - aiPlat-core/core/harness/execution/pipeline_engine.py::3948
    - id: context_profile
      field: PipelineStageConfig.context_profile
      description: "minimal|code|debug|deep"
      schema_default: "code"
      consumed_at:
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4392
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4290
    - id: deploy_files_target_dir
      field: PipelineStageConfig.deploy_files_target_dir
      description: "Override target. Empty = ~/.aiplat/apps/{pid}/current"
      schema_default: ""
      consumed_at:
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4789
    - id: deploy_files_to_disk
      field: PipelineStageConfig.deploy_files_to_disk
      description: "Parse ## FILE: blocks from output, write to project dir"
      schema_default: false
      consumed_at:
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4625
    - id: enable_query_rewrite
      field: PipelineStageConfig.enable_query_rewrite
      description: "rewrite ambiguous follow-up queries before retrieval"
      schema_default: true
      consumed_at:
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4385
    - id: execution_backend
      field: PipelineStageConfig.execution_backend
      description: "llm\"=sys_llm_generate | \"agent\"=StageRunner.run()→ReActLoop"
      schema_default: "llm"
      consumed_at:
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4203
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4232
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4230
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4252
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4452
    - id: failure_strategy
      field: PipelineStageConfig.failure_strategy
      schema_default: "fail_pipeline"
      consumed_at:
        - aiPlat-core/core/harness/execution/pipeline_engine.py::7365
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4052
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4594
        - aiPlat-core/core/harness/execution/pipeline_engine.py::6954
    - id: generate_test_plan
      field: PipelineStageConfig.generate_test_plan
      schema_default: false
      consumed_at:
        - aiPlat-core/core/harness/execution/pipeline_engine.py::2076
        - aiPlat-core/core/harness/execution/pipeline_engine.py::8653
        - aiPlat-core/core/harness/execution/pipeline_engine.py::8911
        - aiPlat-core/core/harness/execution/pipeline_engine.py::8917
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4095
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4606
    - id: hitl
      field: PipelineStageConfig.hitl
      schema_default: false
      consumed_at:
        - aiPlat-core/core/harness/execution/pipeline_engine.py::7149
        - aiPlat-core/core/harness/execution/pipeline_engine.py::8257
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4095
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4629
    - id: hitl_phase
      field: PipelineStageConfig.hitl_phase
      schema_default: ""
      consumed_at:
        - aiPlat-core/core/harness/execution/pipeline_engine.py::2076
        - aiPlat-core/core/harness/execution/pipeline_engine.py::7153
        - aiPlat-core/core/harness/execution/pipeline_engine.py::8261
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4632
        - aiPlat-core/core/harness/execution/pipeline_engine.py::5100
    - id: output_artifact
      field: PipelineStageConfig.output_artifact
      schema_default: ""
      consumed_at:
        - aiPlat-core/core/harness/execution/pipeline_engine.py::2285
        - aiPlat-core/core/harness/execution/pipeline_engine.py::3199
        - aiPlat-core/core/harness/execution/pipeline_engine.py::3201
        - aiPlat-core/core/harness/execution/pipeline_engine.py::3217
        - aiPlat-core/core/harness/execution/pipeline_engine.py::3251
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4264
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4960
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4970
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4998
        - aiPlat-core/core/harness/execution/pipeline_engine.py::5026
        - aiPlat-core/core/harness/execution/pipeline_engine.py::5028
        - aiPlat-core/core/harness/execution/pipeline_engine.py::5058
        - aiPlat-core/core/harness/execution/pipeline_engine.py::5338
        - aiPlat-core/core/harness/execution/pipeline_engine.py::5350
        - aiPlat-core/core/harness/execution/pipeline_engine.py::5354
        - aiPlat-core/core/harness/execution/pipeline_engine.py::5362
        - aiPlat-core/core/harness/execution/pipeline_engine.py::5372
        - aiPlat-core/core/harness/execution/pipeline_engine.py::5376
        - aiPlat-core/core/harness/execution/pipeline_engine.py::5380
        - aiPlat-core/core/harness/execution/pipeline_engine.py::5467
        - aiPlat-core/core/harness/execution/pipeline_engine.py::5469
        - aiPlat-core/core/harness/execution/pipeline_engine.py::5471
        - aiPlat-core/core/harness/execution/pipeline_engine.py::5519
        - aiPlat-core/core/harness/execution/pipeline_engine.py::5535
        - aiPlat-core/core/harness/execution/pipeline_engine.py::5864
        - aiPlat-core/core/harness/execution/pipeline_engine.py::5890
        - aiPlat-core/core/harness/execution/pipeline_engine.py::6102
        - aiPlat-core/core/harness/execution/pipeline_engine.py::6242
        - aiPlat-core/core/harness/execution/pipeline_engine.py::6390
        - aiPlat-core/core/harness/execution/pipeline_engine.py::6838
        - aiPlat-core/core/harness/execution/pipeline_engine.py::6846
        - aiPlat-core/core/harness/execution/pipeline_engine.py::6978
        - aiPlat-core/core/harness/execution/pipeline_engine.py::7309
        - aiPlat-core/core/harness/execution/pipeline_engine.py::7313
        - aiPlat-core/core/harness/execution/pipeline_engine.py::7335
        - aiPlat-core/core/harness/execution/pipeline_engine.py::7353
        - aiPlat-core/core/harness/execution/pipeline_engine.py::7417
        - aiPlat-core/core/harness/execution/pipeline_engine.py::7649
        - aiPlat-core/core/harness/execution/pipeline_engine.py::7725
        - aiPlat-core/core/harness/execution/pipeline_engine.py::7974
        - aiPlat-core/core/harness/execution/pipeline_engine.py::7980
        - aiPlat-core/core/harness/execution/pipeline_engine.py::8039
        - aiPlat-core/core/harness/execution/pipeline_engine.py::8047
        - aiPlat-core/core/harness/execution/pipeline_engine.py::8249
        - aiPlat-core/core/harness/execution/pipeline_engine.py::8255
        - aiPlat-core/core/harness/execution/pipeline_engine.py::8426
        - aiPlat-core/core/harness/execution/pipeline_engine.py::8478
        - aiPlat-core/core/harness/execution/pipeline_engine.py::7846
        - aiPlat-core/core/harness/execution/pipeline_engine.py::886
        - aiPlat-core/core/harness/execution/pipeline_engine.py::3600
        - aiPlat-core/core/harness/execution/pipeline_engine.py::3926
        - aiPlat-core/core/harness/execution/pipeline_engine.py::3935
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4011
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4275
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4346
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4563
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4633
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4832
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4923
        - aiPlat-core/core/harness/execution/pipeline_engine.py::5108
        - aiPlat-core/core/harness/execution/pipeline_engine.py::9521
        - aiPlat-core/core/harness/execution/pipeline_engine.py::9523
    - id: pipeline_mode
      field: PipelineStageConfig.pipeline_mode
      description: "chain|router|parallel|orchestrator|evaluator_optimizer|agent"
      schema_default: "chain"
      consumed_at:
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4214
        - aiPlat-core/core/harness/execution/pipeline_engine.py::2753
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4087
    - id: quality_gate
      field: PipelineStageConfig.quality_gate
      description: "CRAG-style quality gate: {condition, fallback, final_fallback}"
      schema_default: "{'min_output_length': 100}"
      consumed_at:
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4557
    - id: retry_policy
      field: PipelineStageConfig.retry_policy
      description: "Self-heal retry: {on, action, max_retries}"
      schema_default: "{'max_retries': 2, 'backoff': 'exponential'}"
      consumed_at:
        - aiPlat-core/core/harness/execution/pipeline_engine.py::8280
    - id: review_gate
      field: PipelineStageConfig.review_gate
      description: "none|quick|llm|hitl\" — default quick for safety"
      schema_default: "quick"
      consumed_at:
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4982
    - id: sandbox
      field: PipelineStageConfig.sandbox
      schema_default: false
      consumed_at:
        - aiPlat-core/core/harness/execution/pipeline_engine.py::6862
        - aiPlat-core/core/harness/execution/pipeline_engine.py::749
    - id: sandbox_mode
      field: PipelineStageConfig.sandbox_mode
      schema_default: "subprocess"
      consumed_at:
        - aiPlat-core/core/harness/execution/pipeline_engine.py::6910
    - id: scoring_dimensions
      field: PipelineStageConfig.scoring_dimensions
      schema_default: "[{'name': 'completeness', 'weight': 0.4}, {'name': 'accuracy', 'weight': 0.3}, {'name': 'efficiency', 'weight': 0.3}]"
      consumed_at:
        - aiPlat-core/core/harness/execution/pipeline_engine.py::7858
        - aiPlat-core/core/harness/execution/pipeline_engine.py::7721
    - id: skill_model_purpose
      field: PipelineStageConfig.skill_model_purpose
      description: "e.g., \"reasoning\", \"code_gen\" — passed to best_model_for_purpose"
      schema_default: ""
      consumed_at:
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4040
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4049
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4451
    - id: skill_name
      field: PipelineStageConfig.skill_name
      description: "e.g., \"architecture_design\", \"code_generation"
      schema_default: ""
      consumed_at:
        - aiPlat-core/core/harness/execution/pipeline_engine.py::2324
        - aiPlat-core/core/harness/execution/pipeline_engine.py::3934
        - aiPlat-core/core/harness/execution/pipeline_engine.py::3935
        - aiPlat-core/core/harness/execution/pipeline_engine.py::3980
        - aiPlat-core/core/harness/execution/pipeline_engine.py::3999
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4011
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4047
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4266
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4440
    - id: test_execution_mode
      field: PipelineStageConfig.test_execution_mode
      description: "pytest|agent_conversation|\" — which test runner"
      schema_default: ""
      consumed_at:
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4607
    - id: test_result_key
      field: PipelineStageConfig.test_result_key
      description: "DEFAULT_TEST_RESULT_KEY — changed via AGENT.md frontmatter"
      schema_default: "test_report"
      consumed_at:
        - aiPlat-core/core/harness/execution/pipeline_engine.py::3203
        - aiPlat-core/core/harness/execution/pipeline_engine.py::3205
        - aiPlat-core/core/harness/execution/pipeline_engine.py::7421
        - aiPlat-core/core/harness/execution/pipeline_engine.py::8187
        - aiPlat-core/core/harness/execution/pipeline_engine.py::8201
        - aiPlat-core/core/harness/execution/pipeline_engine.py::8249
        - aiPlat-core/core/harness/execution/pipeline_engine.py::8917
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4621
    - id: tools
      field: PipelineStageConfig.tools
      description: "per-stage tool whitelist for agent backend"
      schema_default: "[]"
      consumed_at:
        - aiPlat-core/core/harness/execution/pipeline_engine.py::4458
    - id: uses_file_output
      field: PipelineStageConfig.uses_file_output
      schema_default: false
      consumed_at:
        - aiPlat-core/core/harness/execution/pipeline_engine.py::1768
        - aiPlat-core/core/harness/execution/pipeline_engine.py::5004
        - aiPlat-core/core/harness/execution/pipeline_engine.py::5026
        - aiPlat-core/core/harness/execution/pipeline_engine.py::5864
        - aiPlat-core/core/harness/execution/pipeline_engine.py::7303
        - aiPlat-core/core/harness/execution/pipeline_engine.py::8855
        - aiPlat-core/core/harness/execution/pipeline_engine.py::8899
        - aiPlat-core/core/harness/execution/pipeline_engine.py::8911
scan_hash: 8f9548ec24f4
---

# aiPlat — 三层知识系统

> **aiPlat 不是一个功能列表，而是一个会持续生长的知识系统。**

## 系统架构：三层 + 三循环

### 三层结构

| 层级 | 作用 | 实现 |
| :--- | :--- | :--- |
| **Raw Sources（原始资料层）** | 论文、报告、合同、网页、传感器数据——只读、可追溯，是事实来源 | `DataSource` 抽象层（SQL/API/File） + `DocumentParser` + 13 步 `OntologyEngine` 管道 |
| **Wiki（知识层）** | 实体页、概念页、关系页、主题综述——LLM 持续编译，通过链接和引用形成知识网络 | `GraphIndex` + `KnowledgeSynthesizer` → Markdown Wiki + `vectors.json` 向量缓存 + FTS5 全文索引 |
| 诊断模型层级 | management/api/diagnostics.py | ✅ | `GET /model-tier` — 模型层级路由状态 | 已合入 |
| **Schema（规则层）** | 域本体（YAML）、命名规范、更新流程——让知识库不会失控 | `ontology_loader.py` → `OntologyDomain` + `KnowledgeValidator`（6 种 axiom 验证） + `AGENTS.md` |

### 三个持续循环

| 循环 | 动作 | 实现 |
| :--- | :--- | :--- |
| **Ingest（摄入循环）** | 新资料进入 → 自动提取实体 → 生成 Wiki → 更新关联页面 → 向量化 | 13 步管道（`ClassMapper` → `PropertyExtractor` → `RelationMapper` → `GraphIndex` → `KnowledgeSynthesizer` → Wiki → Vector） |
| **Query（查询循环）** | 多 Agent 从 Wiki + Graph + Vector 三路检索 → CRAG 三级回退 → 回答带来源 → 在线验证 | `DomainRouter`（3 层级联） + `sys_knowledge_retrieve`（RRF 融合） + `MaterialsChatAgent`（Self-RAG） + `HallucinationTracker` |
| **Lint（自检循环）** | 在线验证边一致性 → 离线检查过期/矛盾/孤立/无来源 → 发现问题自动触发增量更新 | `sys_graph_validate`（在线） + `KnowledgeValidator`（离线） + `EvolutionEngine`（夜间） + Lint-to-Ingest 回路 |

### 核心原则

> 代码即真相。每个条目必须有可验证的代码位置。
> 更新：任何能力变更时同步更新本文档。
> 评分：98/100（2026-07-20 — 4137✅；含 N01 vendor 软依赖矩阵 8 项）

---

## 更新规则

1. **新增能力**：在对应子系统表格加一行，标注 ✅ + 代码位置
2. **废弃能力**：改标记为 ⚠️ deprecated + 日期
3. **能力增强**：更新"说明"列
4. **自检**：`grep -rn "代码位置" aiPlat-core/` 确认文件存在
5. **同步更新统计表**：能力数与 ✅ 数必须一致
6. **通知下游文档**：若数字变更，在本文件统计表更新后，检查以下引用位置是否过时：
   - `AIPLAT_ROADMAP.md` 头部引用行 (384→400 时需同步)
   - CLI 启动 Banner 中的能力数字

---

## 一、Harness 执行引擎

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| _resolve_exam_agent_info | `core/apps/evaluation/eval_runner.py` | ✅ | 自动同步 | 已合入 |
| handle_video_qa | `core/apps/multimodal/media_skill_handlers.py` | ✅ | 自动同步 | 已合入 |
| nightly_evolution | `core/harness/evo_compute/evolution_engine.py` | ✅ | 自动同步 | 已合入 |
| get_evolution_engine | `core/harness/evo_compute/evolution_engine.py` | ✅ | 自动同步 | 已合入 |
| StepResult | `core/harness/evo_compute/evolution_engine.py` | ✅ | 自动同步 | 已合入 |
| renew_session_writer | `core/harness/execution/session_lease.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| release_session_writer | `core/harness/execution/session_lease.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| acquire_session_writer | `core/harness/execution/session_lease.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| session_writer_holder | `core/harness/execution/session_lease.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| SessionWriterConflict | `core/harness/execution/session_lease.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| map_sandbox_dead | `core/harness/execution/exec_adapter.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| session_ttft_markers | `core/harness/execution/exec_adapter.py` | ✅ | 读面/回执含 `requested_backend`/`remapped_from_local`（Q6-erm）；生成物适用：平台横切 | 已合入 · Q6-erm |
| teardown_handle | `core/harness/execution/exec_adapter.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| execute_via_handle | `core/harness/execution/exec_adapter.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| ensure_exec_handle | `core/harness/execution/exec_adapter.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| mark_session_first_token | `core/harness/execution/exec_adapter.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| default_exec_backend | `core/harness/execution/exec_adapter.py` | ✅ | Q6 production/FORBID 默认 `ssh`\|`remote_stub`（非 embedded）；生成物适用：平台横切 | 已合入 · Q6-prh |
| classify_session_stall | `core/harness/execution/session_events.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| stall_domain_for_error | `core/harness/execution/session_events.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| resume_session | `core/harness/execution/session_events.py` | ✅ | Q7 附着 `_brain_hosts`/`_child_summaries`/`_q7_gold_path_satisfied`；生成物适用：平台横切 | 已合入 · Q7-rbh |
| get_events | `core/harness/execution/session_events.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| wrap_os_sandbox_cmd | `core/harness/execution/exec_adapter.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| run_docker_cli | `core/harness/execution/exec_adapter.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| run_docker_cli_sync | `core/harness/execution/exec_adapter.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| kill_exec_hand | `core/harness/execution/exec_adapter.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| kill_hand | `aiPlat-infra/infra/exec/` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| spawn_hand | `aiPlat-infra/infra/exec/` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| get_session_ttft_markers | `core/api/core_facade.py` | ✅ | 透传 remap 审计字段（Q6-erm）；生成物适用：平台横切 | 已合入 · Q6-erm |
| spawn_child_session | `core/harness/execution/session_events.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| record_child_summary | `core/harness/execution/session_events.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| q7_gold_path_satisfied | `core/harness/execution/session_events.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| child_session_resume_view | `core/harness/execution/session_events.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| get_session_edges_diag | `core/api/core_facade.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| assert_q7_gold_path | `core/harness/execution/session_events.py` / `core/api/core_facade.py` | ✅ | Q7 硬门：独立 spawn+summary 过、shared_session 永不过；生成物适用：平台横切 | 已合入 |
| list_brain_hosts | `core/harness/execution/session_events.py` / `core/api/core_facade.py` | ✅ | Q7 many-brains：独立子边 distinct ``host_id``；生成物适用：平台横切 | 已合入 |
| list_ttft_host_apm | `core/harness/execution/exec_adapter.py` / `core/api/core_facade.py` | ✅ | Q6 多机 TTFT：按 host 汇总 APM JSONL；生成物适用：平台横切 | 已合入 |
| note_external_resume | `core/harness/execution/session_events.py` / `core/api/core_facade.py` | ✅ | 默认路径：非 Pipeline resume 登记 Session；生成物适用：平台横切 | 已合入 |
| get_infra_exec_health | `core/api/core_facade.py` | ✅ | 诊断默认面 infra.exec 健康；生成物适用：平台横切 | 已合入 |
| get_exec_backend | `core/harness/execution/exec_backend.py` / `core/api/core_facade.py` | ✅ | Q6：backend 解析住 harness（不抢加载 legacy driver）；生成物适用：平台横切 | 已合入 |
| healthcheck_legacy_exec_backends | `core/api/facades/security_facade.py` | ✅ | Q6：exec_drivers 已删；返回 empty + legacy_removed；生成物适用：平台横切 | 已合入 |
| lease_backend | `core/harness/execution/session_lease.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| attribute_failure | `core/harness/observability/failure_attribution.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| aggregate_failure_domains | `core/harness/observability/failure_attribution.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| get_failure_domain_aggregate | `core/api/core_facade.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| strip_credential_env | `core/harness/infrastructure/credential_isolation.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| reject_sensitive_egress | `core/harness/infrastructure/credential_isolation.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| SecretRef | `aiPlat-infra/infra/secrets/handle.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| parse_secret_ref | `aiPlat-infra/infra/secrets/handle.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| resolve_secret_ref | `aiPlat-infra/infra/secrets/handle.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| inject_git_remote_url | `aiPlat-infra/infra/secrets/git_remote.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| prepare_git_remote | `aiPlat-infra/infra/secrets/git_remote.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| redact_git_remote_url | `aiPlat-infra/infra/secrets/git_remote.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| classify_egress | `aiPlat-infra/infra/secrets/egress_proxy.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| plan_proxied_egress | `aiPlat-infra/infra/secrets/egress_proxy.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| plan_tool_egress | `aiPlat-infra/infra/secrets/egress_proxy.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| start_egress_forwarder_min | `aiPlat-infra/infra/secrets/egress_forwarder.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| execute_proxied_http_get | `aiPlat-infra/infra/secrets/egress_forwarder.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| start_egress_forwarder_daemon | `aiPlat-infra/infra/secrets/egress_forwarder.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| stop_egress_forwarder_daemon | `aiPlat-infra/infra/secrets/egress_forwarder.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| ensure_self_signed_pair | `aiPlat-infra/infra/secrets/egress_forwarder.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| emit_session_event | `core/harness/execution/session_events.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| is_progress_event | `core/harness/execution/session_events.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| SessionEvent | `core/harness/execution/session_events.py` | ✅ | M2 双签升级（A0-6；见 harness-os-infra-m2-a06-capabilities-review.md）；生成物适用：平台横切 | 已合入 · M2 复核 |
| compare_memory_compression | `core/apps/digital_human/service/context_memory_genomes.py` | ✅ | 自动同步 | 已合入 |
| compare_context_layer_budget | `core/apps/digital_human/service/context_memory_genomes.py` | ✅ | 自动同步 | 已合入 |
| compare_factory_tool_whitelist | `core/apps/digital_human/service/factory_agent_genome.py` | ✅ | 自动同步 | 已合入 |
| compare_persona_tool_whitelist | `core/apps/digital_human/service/consultant_persona_genome.py` | ✅ | 自动同步 | 已合入 |
| stub_apply_port_rollback | `core/harness/evo_compute/stub_host.py` | ✅ | 自动同步 | 已合入 |
| stub_apply_port_express | `core/harness/evo_compute/stub_host.py` | ✅ | 自动同步 | 已合入 |
| stub_evaluate_port | `core/harness/evo_compute/stub_host.py` | ✅ | 自动同步 | 已合入 |
| stub_genome_port_register | `core/harness/evo_compute/stub_host.py` | ✅ | 自动同步 | 已合入 |
| evaluate_evo_production_deepen_track_closeout | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| collect_evo_production_deepen_track_closeout | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| evaluate_evo_compute_production_deepen_slice5_gate | `core/apps/evaluation/evo_compute_suite.py` | ✅ | 自动同步 | 已合入 |
| evaluate_interop_operational_bundle | `core/harness/maintenance/interop_operational.py` | ✅ | 自动同步 | 已合入 |
| compare_evo_pso_vs_de_es | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| run_evo_pso_offline | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| pso_step | `core/harness/evo_compute/pso.py` | ✅ | 自动同步 | 已合入 |
| pso_velocity_update | `core/harness/evo_compute/pso.py` | ✅ | 自动同步 | 已合入 |
| clear_d4_signoff_for_tests | `core/apps/evaluation/evo_compute_deepen_signoff.py` | ✅ | 自动同步 | 已合入 |
| evaluate_evo_production_deepen_d4_readiness | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| get_evo_production_deepen_d4_signoff | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| sign_evo_production_deepen_d4 | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| collect_evo_production_deepen_d4_pack | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| get_production_deepen_d4_signoff | `core/apps/evaluation/evo_compute_deepen_signoff.py` | ✅ | 自动同步 | 已合入 |
| clear_ledger_for_tests | `core/harness/evo_compute/candidate_ledger.py` | ✅ | 自动同步 | 已合入 |
| install_evo_pilot_holdout_seeds | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| load_evo_holdout_partition | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| evaluate_evo_compute_production_deepen_slice2_gate | `core/apps/evaluation/evo_compute_suite.py` | ✅ | 自动同步 | 已合入 |
| partition_fingerprint | `core/apps/evaluation/evo_compute_holdout_dataset.py` | ✅ | 自动同步 | 已合入 |
| default_pilot_holdout_seed | `core/apps/evaluation/evo_compute_holdout_dataset.py` | ✅ | 自动同步 | 已合入 |
| audit_evo_human_gate_from_ledger | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| record_evo_human_gate_decision | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| evaluate_evo_compute_production_deepen_slice1_gate | `core/apps/evaluation/evo_compute_suite.py` | ✅ | 自动同步 | 已合入 |
| signatures_fingerprint | `core/harness/evo_compute/ais.py` | ✅ | 自动同步 | 已合入 |
| evaluate_evo_compute_g3_slice3_gate | `core/apps/evaluation/evo_compute_suite.py` | ✅ | 自动同步 | 已合入 |
| default_loops_gap_fixture | `core/harness/evo_compute/loops_l4.py` | ✅ | 自动同步 | 已合入 |
| default_loops_l4_levels_fixture | `core/harness/evo_compute/loops_l4.py` | ✅ | 自动同步 | 已合入 |
| default_candidate_audit_fixture | `core/harness/evo_compute/human_gate_audit.py` | ✅ | 自动同步 | 已合入 |
| evaluate_evo_compute_g3_slice2_gate | `core/apps/evaluation/evo_compute_suite.py` | ✅ | 自动同步 | 已合入 |
| dsl_node | `core/harness/evo_compute/gp.py` | ✅ | 自动同步 | 已合入 |
| program_fingerprint | `core/harness/evo_compute/gp.py` | ✅ | 自动同步 | 已合入 |
| default_seed_program | `core/harness/evo_compute/gp.py` | ✅ | 自动同步 | 已合入 |
| evaluate_regression_case | `core/apps/evaluation/evo_compute_regression.py` | ✅ | 自动同步 | 已合入 |
| evaluate_evo_g3_exit_readiness | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| evaluate_evo_compute_g3_gate | `core/apps/evaluation/evo_compute_suite.py` | ✅ | 自动同步 | 已合入 |
| default_ais_event_fixture | `core/harness/evo_compute/ais.py` | ✅ | 自动同步 | 已合入 |
| get_evo_regression_set | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| evaluate_evo_compute_g2_slice3_gate | `core/apps/evaluation/evo_compute_suite.py` | ✅ | 自动同步 | 已合入 |
| default_adversarial_cases | `core/apps/evaluation/evo_compute_regression.py` | ✅ | 自动同步 | 已合入 |
| continuous_midpoints | `core/harness/evo_compute/ga.py` | ✅ | 自动同步 | 已合入 |
| measure_evo_fde_evidence_coverage_from_inventory | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| measure_evo_eval_coverage_from_inventory | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| measure_fde_evidence_coverage_from_inventory | `core/apps/evaluation/evo_compute_coverage.py` | ✅ | 自动同步 | 已合入 |
| measure_eval_coverage_from_inventory | `core/apps/evaluation/evo_compute_coverage.py` | ✅ | 自动同步 | 已合入 |
| default_g2_fde_inventory_fixture | `core/apps/evaluation/evo_compute_coverage.py` | ✅ | 自动同步 | 已合入 |
| default_g2_eval_inventory_fixture | `core/apps/evaluation/evo_compute_coverage.py` | ✅ | 自动同步 | 已合入 |
| coverage_from_baseline_kpi | `core/apps/evaluation/evo_compute_coverage.py` | ✅ | 自动同步 | 已合入 |
| coverage_ratio_from_capability_report | `core/apps/evaluation/evo_compute_coverage.py` | ✅ | 自动同步 | 已合入 |
| evaluate_evo_g2_exit_readiness | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| measure_evo_fde_evidence_coverage | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| evaluate_evo_compute_g2_gate | `core/apps/evaluation/evo_compute_suite.py` | ✅ | 自动同步 | 已合入 |
| init_discrete_individual | `core/harness/evo_compute/ga.py` | ✅ | 自动同步 | 已合入 |
| discrete_fields | `core/harness/evo_compute/ga.py` | ✅ | 自动同步 | 已合入 |
| evaluate_evo_g1_exit_readiness | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| run_evo_human_gate_canary_rollback_drill | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| evaluate_evo_compute_g1_gate | `core/apps/evaluation/evo_compute_suite.py` | ✅ | 自动同步 | 已合入 |
| needs_sum_to_one | `core/harness/evo_compute/de_es.py` | ✅ | 自动同步 | 已合入 |
| repair_sum_to_one | `core/harness/evo_compute/de_es.py` | ✅ | 自动同步 | 已合入 |
| clip_genes | `core/harness/evo_compute/de_es.py` | ✅ | 自动同步 | 已合入 |
| surrogate_fitness | `core/harness/evo_compute/de_es.py` | ✅ | 自动同步 | 已合入 |
| genes_fingerprint | `core/harness/evo_compute/de_es.py` | ✅ | 自动同步 | 已合入 |
| es_mutate | `core/harness/evo_compute/de_es.py` | ✅ | 自动同步 | 已合入 |
| de_mutate | `core/harness/evo_compute/de_es.py` | ✅ | 自动同步 | 已合入 |
| init_individual | `core/harness/evo_compute/de_es.py` | ✅ | 自动同步 | 已合入 |
| sign_evo_safety_boundary | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| get_evo_safety_boundary | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| approve_evo_budget | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| check_evo_budget | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| set_evo_budget_policy | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| get_evo_budget_policy | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| run_evo_compute_g0_slice2_suite | `core/apps/evaluation/evo_compute_suite.py` | ✅ | 自动同步 | 已合入 |
| default_replay_fixture | `core/harness/evo_compute/replay.py` | ✅ | 自动同步 | 已合入 |
| clear_safety_for_tests | `core/harness/evo_compute/safety.py` | ✅ | 自动同步 | 已合入 |
| get_safety_boundary | `core/harness/evo_compute/safety.py` | ✅ | 自动同步 | 已合入 |
| default_safety_boundary | `core/harness/evo_compute/safety.py` | ✅ | 自动同步 | 已合入 |
| clear_budget_for_tests | `core/harness/evo_compute/budget.py` | ✅ | 自动同步 | 已合入 |
| check_budget | `core/harness/evo_compute/budget.py` | ✅ | 自动同步 | 已合入 |
| set_budget_policy | `core/harness/evo_compute/budget.py` | ✅ | 自动同步 | 已合入 |
| get_budget_policy | `core/harness/evo_compute/budget.py` | ✅ | 自动同步 | 已合入 |
| default_budget_policy | `core/harness/evo_compute/budget.py` | ✅ | 自动同步 | 已合入 |
| list_pilot_genome_ids | `core/harness/evo_compute/pilots.py` | ✅ | 自动同步 | 已合入 |
| default_happy_path | `core/harness/evo_compute/status.py` | ✅ | 自动同步 | 已合入 |
| can_transition | `core/harness/evo_compute/status.py` | ✅ | 自动同步 | 已合入 |
| is_legal_status | `core/harness/evo_compute/status.py` | ✅ | 自动同步 | 已合入 |
| normalize_status | `core/harness/evo_compute/status.py` | ✅ | 自动同步 | 已合入 |
| clear_registry_for_tests | `core/harness/evo_compute/genome_registry.py` | ✅ | 自动同步 | 已合入 |
| default_ranking_profile | `core/harness/evo_compute/fitness.py` | ✅ | 自动同步 | 已合入 |
| advance_evo_candidate_status | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| rank_evo_candidates | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| list_evo_genomes | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| get_evo_genome | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| evaluate_closed_loop_baseline_gate | `core/apps/evaluation/evo_compute_baseline.py` | ✅ | 自动同步 | 已合入 |
| run_closed_loop_baseline_suite | `core/apps/evaluation/evo_compute_baseline.py` | ✅ | 自动同步 | 已合入 |
| register_genome / get_genome / list_genomes | `core/harness/evo_compute/genome_registry.py` | ✅ | 受控演化 G0 Genome Registry；不写生产配置；生成物适用：已接线（CoreFacade） | 本批 |
| rank_candidates | `core/harness/evo_compute/fitness.py` | ✅ | Pareto→ranked（§4.3.1）；硬约束过滤；生成物适用：已接线 | 本批 |
| advance_candidate_status | `core/harness/evo_compute/status.py` | ✅ | Candidate.status SSOT；含 HUMAN_GATE；禁 evaluated；生成物适用：已接线 | 本批 |
| evaluate_candidate_offline | `core/harness/evo_compute/sandbox.py` | ✅ | 离线沙箱评估（预计算指标）；production_write 恒 false；生成物适用：已接线 | 本批 |
| measure_closed_loop_baseline | `core/apps/evaluation/evo_compute_baseline.py` | ✅ | 五闭环 KPI 基线落盘；hypothesis≠measured；upgrade_claimed 恒 false；生成物适用：已接线 | 本批 |
| run_evo_compute_g0_suite / evaluate_evo_compute_g0_gate | `core/apps/evaluation/evo_compute_suite.py` | ✅ | Phase 0 G0 最小套件/门槛；phase0_complete/e2 恒 false；生成物适用：已接线 | 本批 |
| register_evo_genome / evaluate_evo_candidate_offline / run_evo_compute_g0_suite | `core/api/core_facade.py` | ✅ | CoreFacade G0 入口；生成物适用：已接线 | 本批 |
| register_pilot_genomes / pilot_genome_specs | `core/harness/evo_compute/pilots.py` | ✅ | §9 三试点（routing/retrieval/timeout）；生成物适用：已接线 | 本批 |
| get/set/check/approve_budget | `core/harness/evo_compute/budget.py` | ✅ | 评估预算硬上限；默认未批准；超限 auto_stop；生成物适用：已接线 | 本批 |
| get/sign_safety_boundary / evaluate_safety_readiness | `core/harness/evo_compute/safety.py` | ✅ | 安全边界契约；默认未签字；生成物适用：已接线 | 本批 |
| replay_candidate_offline / aggregate_partition_metrics | `core/harness/evo_compute/replay.py` | ✅ | 夹具离线回放→fitness→沙箱；production_sample 恒 false；生成物适用：已接线 | 本批 |
| evaluate_g0_exit_readiness | `core/apps/evaluation/evo_compute_exit_readiness.py` | ✅ | G0 出口就绪；缺签字则 phase0_complete=false；生成物适用：已接线 | 本批 |
| register_evo_pilot_genomes / replay_evo_candidate_offline / evaluate_evo_g0_exit_readiness | `core/api/core_facade.py` | ✅ | CoreFacade G0 slice-2 入口；生成物适用：已接线 | 本批 |
| run_de_es_offline | `core/harness/evo_compute/orchestrator.py` | ✅ | DE/ES 离线种群循环；血缘/可复现/预算硬停；g1_complete 恒 false；生成物适用：已接线 | 本批 |
| compare_holdout | `core/apps/evaluation/evo_compute_holdout.py` | ✅ | §10.2.1 holdout 确认（代理指标）；不自动 E2；生成物适用：已接线 | 本批 |
| run_human_gate_canary_rollback_drill | `core/apps/evaluation/evo_compute_drill.py` | ✅ | Human Gate→Canary→回滚状态机演练；无生产写；生成物适用：已接线 | 本批 |
| evaluate_g1_exit_readiness / run_evo_compute_g1_suite | `core/apps/evaluation/evo_compute_exit_readiness.py` / `evo_compute_suite.py` | ✅ | G1 出口就绪与套件；套件绿≠宣称 g1_complete；生成物适用：已接线 | 本批 |
| run_evo_de_es_offline / compare_evo_holdout / run_evo_compute_g1_suite | `core/api/core_facade.py` | ✅ | CoreFacade G1 入口；生成物适用：已接线 | 本批 |
| run_pilot_de_es_battery | `core/apps/evaluation/evo_compute_battery.py` | ✅ | 三试点 DE/ES 电池；汇总可复现/血缘/holdout；g1_complete 恒 false；生成物适用：已接线 | 本批 |
| run_evo_compute_g1_slice2_suite / run_evo_pilot_de_es_battery | `core/apps/evaluation/evo_compute_suite.py` / `core/api/core_facade.py` | ✅ | G1 slice-2 套件与门面；套件绿≠宣称 G1/E2；生成物适用：已接线 | 本批 |
| run_ga_offline / ga_crossover / ga_mutate / discrete_gene_specs | `core/harness/evo_compute/ga.py` | ✅ | 离散 GA 离线循环（int+enum）；无安全回归检查；g2_complete 恒 false；生成物适用：已接线 | 本批 |
| measure_eval_coverage / measure_fde_evidence_coverage | `core/apps/evaluation/evo_compute_coverage.py` | ✅ | 评测/FDE 覆盖率探针；缺测诚实 baseline_missing；生成物适用：已接线 | 本批 |
| evaluate_g2_exit_readiness / run_evo_compute_g2_suite | `core/apps/evaluation/evo_compute_exit_readiness.py` / `evo_compute_suite.py` | ✅ | G2 出口就绪与套件；缺测覆盖则 g2_complete=false；生成物适用：已接线 | 本批 |
| run_evo_ga_offline / measure_evo_eval_coverage / run_evo_compute_g2_suite | `core/api/core_facade.py` | ✅ | CoreFacade G2 入口；套件绿≠宣称 G2/E2；生成物适用：已接线 | 本批 |
| coverage_ratio_from_inventory / measure_**from_inventory | `core/apps/evaluation/evo_compute_coverage.py` | ✅ | G2 slice-2 库存实测覆盖；夹具达标≠生产 L4；生成物适用：已接线 | 本批 |
| measure_eval_coverage_from_capability_report | `core/apps/evaluation/evo_compute_coverage.py` | ✅ | 能力覆盖报告→探针；Harness 不直导 apps；生成物适用：已接线 | 本批 |
| run_evo_compute_g2_slice2_suite / evaluate_evo_compute_g2_slice2_gate | `core/apps/evaluation/evo_compute_suite.py` | ✅ | G2 slice-2 套件；g2_complete 恒 false；生成物适用：已接线 | 本批 |
| collect_evo_eval_coverage_from_capability_report / measure_evo***from_inventory | `core/api/core_facade.py` | ✅ | CoreFacade G2 slice-2；评测桥接仅经 Facade；生成物适用：已接线 | 本批 |
| run_regression_gate / default_regression_set | `core/apps/evaluation/evo_compute_regression.py` | ✅ | G2 slice-3 冻结回归集自动门；feeds_evolution=false；生成物适用：已接线 | 本批 |
| run_evo_compute_g2_slice3_suite / run_evo_regression_gate | `core/apps/evaluation/evo_compute_suite.py` / `core/api/core_facade.py` | ✅ | G2 slice-3 套件与门面；g2_complete 恒 false；生成物适用：已接线 | 本批 |
| detect_anomalies / default_antibody_signatures | `core/harness/evo_compute/ais.py` | ✅ | G3 AIS 检测-only；预注册误报预算；可落 ais_journal；auto_remediate 恒 false；生成物适用：已接线 | 本批 |
| append_lineage_edges / list_lineage / lineage_ops_summary | `core/harness/evo_compute/lineage_store.py` | ✅ | EV06 候选血缘 jsonl 台账；GA 接线；≠ 全量血缘产品；生成物适用：不适用 | 本批 |
| record_ais_detection / list_ais_detections / ais_ops_summary | `core/harness/evo_compute/ais_journal.py` | ✅ | EV13 本地检测摘要；≠ 生产事件总线；生成物适用：不适用 | 本批 |
| map_legacy_reject / advance_candidate_status / expire_approved_candidate / supersede_approved_candidate | `core/harness/evo_compute/status.py` | ✅ | EV02 分词拒绝 + expired/superseded；生成物适用：不适用 | 本批 |
| honesty_locks / with_honesty_locks | `core/harness/evo_compute/honesty.py` | ✅ | 附录 O 五字段统一注入；生成物适用：不适用 | 本批 |
| GenomePort/EvaluatePort/ApplyPort / ports_contract_summary / StubHostAdapter | `ports.py` + `stub_host.py` | ✅ | EV03 三端口 Protocol + 假宿主适配器；≠ EV14 certified；生成物适用：不适用 | 本批 |
| resolve_claim_eligible / compare_holdout（claim） | `core/apps/evaluation/evo_compute_holdout.py` | ✅ | EV07 dataset+significant 才可 claim；surrogate 恒 false；生成物适用：不适用 | 本批 |
| fitness_vector_fields / rank_candidates（向量契约） | `core/harness/evo_compute/fitness.py` | ✅ | EV04 多目标字段契约 + honesty；生成物适用：不适用 | 本批 |
| expire_evolution_proposal / supersede_evolution_proposal | `digital_human/evolution_proposals.py` | ✅ | EV02 台账 EXPIRED/SUPERSEDED；生成物适用：不适用 | 本批 |
| get_evo_core_approval_status / assert_core_ready_documented | `core/harness/evo_compute/core_approval.py` | ✅ | 文书侧 core_ready 只读；≠ 套件字段；生成物适用：不适用 | 本批 |
| evaluate_g3_exit_readiness / run_evo_compute_g3_suite | `core/apps/evaluation/evo_compute_exit_readiness.py` / `evo_compute_suite.py` | ✅ | G3 出口就绪与套件；套件绿≠宣称 g3_complete；生成物适用：已接线 | 本批 |
| detect_evo_ais_anomalies / run_evo_compute_g3_suite | `core/api/core_facade.py` | ✅ | CoreFacade G3 AIS 入口；生成物适用：已接线 | 本批 |
| validate_dsl_program / run_gp_offline / reject_core_code_payload | `core/harness/evo_compute/gp.py` | ✅ | G3 GP 强类型 DSL 沙箱；禁止核心代码；g3_complete 恒 false；生成物适用：已接线 | 本批 |
| run_evo_compute_g3_slice2_suite / validate_evo_gp_dsl / run_evo_gp_offline | `core/apps/evaluation/evo_compute_suite.py` / `core/api/core_facade.py` | ✅ | G3 slice-2 套件与门面；套件绿≠宣称 G3/E2；生成物适用：已接线 | 本批 |
| audit_human_gate_coverage / default_full_coverage_fixture | `core/harness/evo_compute/human_gate_audit.py` | ✅ | G3 HUMAN_GATE 100% 覆盖审计；夹具≠生产；生成物适用：已接线 | 本批 |
| build_loops_l4_assessment_report | `core/harness/evo_compute/loops_l4.py` | ✅ | G3 闭环 L4 评估报告或 owner 缓释；certified 恒 false；生成物适用：已接线 | 本批 |
| run_evo_compute_g3_slice3_suite / audit_evo_human_gate_coverage / build_evo_loops_l4_assessment_report | `core/apps/evaluation/evo_compute_suite.py` / `core/api/core_facade.py` | ✅ | G3 slice-3 套件与门面；套件绿≠宣称 G3/E2；生成物适用：已接线 | 本批 |
| record_human_gate_decision / list_production_path_candidates | `core/harness/evo_compute/candidate_ledger.py` | ✅ | 生产加深 D1 候选 HUMAN_GATE 台账；非生产配置写；生成物适用：已接线 | 本批 |
| summarize_live_eval_coverage / summarize_live_fde_coverage / probe_canary_rollout / levels_from_baseline_loops | `core/harness/evo_compute/live_sources.py` | ✅ | 生产加深 D1 活源摘要；unavailable 诚实；Canary 只读无切流；生成物适用：已接线 | 本批 |
| audit_human_gate_from_ledger / collect_evo_production_deepen_slice1 | `core/harness/evo_compute/human_gate_audit.py` / `core/api/core_facade.py` | ✅ | 台账审计 + D1 编排门面；g**complete 恒 false；生成物适用：已接线 | 本批 |
| run_evo_compute_production_deepen_slice1_suite | `core/apps/evaluation/evo_compute_suite.py` / `core/api/core_facade.py` | ✅ | 生产加深 D1 套件；套件绿≠ Gate/E2；生成物适用：已接线 | 本批 |
| load_holdout_partition / install_pilot_holdout_seeds / score_genes_on_holdout_batches | `core/apps/evaluation/evo_compute_holdout_dataset.py` | ✅ | 生产加深 D2 版本化 holdout 分区；非生产流量；生成物适用：已接线 | 本批 |
| compare_holdout（dataset/surrogate/unavailable） / run_evo_compute_production_deepen_slice2_suite | `core/apps/evaluation/evo_compute_holdout.py` / `evo_compute_suite.py` / `core/api/core_facade.py` | ✅ | D2 对比优先分区；套件绿≠ G1/E2；生成物适用：已接线 | 本批 |
| request_evo_canary_cutover / observe_evo_canary / rollback_evo_canary / run_evo_canary_cutover_rollback_cycle | `core/harness/evo_compute/canary_bridge.py` / `core/api/core_facade.py` | ✅ | 生产加深 D3：候选↔SkillRouter 切流/观察/回滚；默认沙箱；`use_global_router` 才 production_write；生成物适用：已接线 | 本批 |
| probe_optional_sandbox_canary_after_receipts / run_optional_sandbox_canary_after_probe / probe_evo_l1_optional_sandbox_canary / run_evo_l1_optional_sandbox_canary | `core/harness/evo_compute/canary_bridge.py` / `core/api/core_facade.py` | ✅ | L1：回执探针后可选沙箱 Canary；`use_global_router=True` 一律拒绝；不默触全局路由；生成物适用：已接线 | 本批 |
| probe_retrieval_eval_bridge / probe_evo_retrieval_eval_bridge | `core/apps/digital_human/service/retrieval_rrf_fusion_genome.py` / `core/api/core_facade.py` | ✅ | L2：RRF 回执→可选评测桥草稿；禁改 hybrid_retriever / retrieval.params 热路径；生成物适用：已接线 | 本批 |
| probe_persona_receipt_whitelist / probe_evo_l3_persona_receipt_whitelist | `core/apps/digital_human/service/consultant_persona_genome.py` / `core/api/core_facade.py` | ✅ | L3：人格回执 tool_policy→对照白名单；禁写 ControlProfile / 禁改选模；生成物适用：不适用 | 本批 |
| probe_factory_receipt_whitelist / probe_evo_l4_factory_receipt_whitelist | `core/apps/digital_human/service/factory_agent_genome.py` / `core/api/core_facade.py` | ✅ | L4：工厂档案回执 tool_policy→对照白名单；禁热更运行时 / 禁改选模；生成物适用：已接线 | 本批 |
| probe_context_receipt_compare / probe_memory_receipt_compare / probe_l7_context_memory_receipt_compare / probe_evo_l7_context_memory_receipt_compare | `core/apps/digital_human/service/context_memory_genomes.py` / `core/api/core_facade.py` | ✅ | L7：上下文/记忆回执→对照建议；禁写 ControlProfile / ContextBus / 默认压缩；生成物适用：不适用 | 本批 |
| run_evo_compute_production_deepen_slice3_suite / evaluate_evo_compute_production_deepen_slice3_gate | `core/apps/evaluation/evo_compute_suite.py` / `core/api/core_facade.py` | ✅ | D3 套件；g**complete/certified/e2 恒 false；生成物适用：已接线 | 本批 |
| collect_production_deepen_d4_pack / sign_production_deepen_d4 / evaluate_production_deepen_d4_readiness | `core/apps/evaluation/evo_compute_deepen_signoff.py` / `core/api/core_facade.py` | ✅ | 生产加深 D4：活台账 HITL 100% + 已测 L4/缓释签批；`d4_signed≠g3_complete`；生成物适用：已接线 | 本批 |
| run_evo_compute_production_deepen_slice4_suite / evaluate_evo_compute_production_deepen_slice4_gate | `core/apps/evaluation/evo_compute_suite.py` / `core/api/core_facade.py` | ✅ | D4 套件；complete/certified/e2 恒 false；生成物适用：已接线 | 本批 |
| collect_production_deepen_track_closeout / evaluate_production_deepen_track_closeout / run_evo_compute_production_deepen_slice5_suite | `core/apps/evaluation/evo_compute_deepen_closeout.py` + `suite.py` / `core/api/core_facade.py` | ✅ | 生产加深 D5：D1–D4+PSO 工程轨收口；`track_engineering_complete≠g*_complete`；生成物适用：已接线 | 本批 |
| run_pso_offline / compare_pso_vs_de_es | `core/harness/evo_compute/pso.py` / `core/api/core_facade.py` | ✅ | PSO 离线基线对照（非主算法）；`baseline_only`；不宣称优于 DE/ES；生成物适用：已接线 | 本批 |
| run_evo_compute_pso_baseline_suite / evaluate_evo_compute_pso_baseline_gate | `core/apps/evaluation/evo_compute_suite.py` / `core/api/core_facade.py` | ✅ | PSO 基线套件；g1_complete/certified/e2 恒 false；生成物适用：已接线 | 本批 |
| secure_scan_zip | `core/harness/maintenance/asset_secure_scan.py` | ✅ | 自动同步 | 已合入 |
| AssetSecureScanError | `core/harness/maintenance/asset_secure_scan.py` | ✅ | 自动同步 | 已合入 |
| wrap_asset_install_report | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| marketplace_list_listed_skills | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| marketplace_decide_submission | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| marketplace_list_submissions | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| marketplace_create_submission | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| enforce_secure_scan | `core/harness/maintenance/asset_secure_scan.py` | ✅ | 自动同步 | 已合入 |
| secure_scan_asset_tree | `core/harness/maintenance/asset_secure_scan.py` | ✅ | 自动同步 | 已合入 |
| write_tool_impl_draft | `core/harness/maintenance/asset_compat.py` | ✅ | 自动同步 | 已合入 |
| tool_schedulable_error | `core/harness/maintenance/asset_compat.py` | ✅ | 自动同步 | 已合入 |
| read_tool_compat | `core/harness/maintenance/asset_compat.py` | ✅ | 自动同步 | 已合入 |
| write_tool_compat | `core/harness/maintenance/asset_compat.py` | ✅ | 自动同步 | 已合入 |
| compute_tool_compat | `core/harness/maintenance/asset_compat.py` | ✅ | 自动同步 | 已合入 |
| resolve_tool_py_from_obj | `core/harness/maintenance/asset_compat.py` | ✅ | 自动同步 | 已合入 |
| resolve_tool_py_path | `core/harness/maintenance/asset_compat.py` | ✅ | 自动同步 | 已合入 |
| tool_draft_path | `core/harness/maintenance/asset_compat.py` | ✅ | 自动同步 | 已合入 |
| tool_compat_path | `core/harness/maintenance/asset_compat.py` | ✅ | 自动同步 | 已合入 |
| read_mcp_compat | `core/harness/maintenance/asset_compat.py` | ✅ | 自动同步 | 已合入 |
| write_mcp_compat | `core/harness/maintenance/asset_compat.py` | ✅ | 自动同步 | 已合入 |
| compute_mcp_compat | `core/harness/maintenance/asset_compat.py` | ✅ | MCP COMPAT；空 tool_allowlist 不可默认可调度（min-priv v0） | 本批 |
| handler_sandbox_status | `core/harness/maintenance/asset_compat.py` | ✅ | S6 A-P4：默认 `declared_unavailable`；**未宣称** 生产沙箱完备；生成物适用：已接线（compat） | 本批 |
| engineering_score_accepted | `packages/aiplat-evaluation/app/scoring/composite.py` | ✅ | S6 B-P3：工程门禁只认 package composite，拒 legacy_7dim；生成物适用：已接线（评测包） | 本批 |
| wrap_untrusted_mcp_tool_description | `core/harness/maintenance/asset_compat.py` | ✅ | MCP description 不受信前缀+截断；生成物适用：已接线（adapter） | 本批 |
| set_mcp_tool_allowlist | `core/harness/maintenance/asset_compat.py` | ✅ | 写入 tool_allowlist 并刷新 COMPAT | 本批 |
| resolve_mcp_policy_allowlist | `core/harness/maintenance/asset_compat.py` | ✅ | 读 policy.yaml allowlist | 本批 |
| TIER_HANDLER_READY | `core/harness/maintenance/asset_compat.py` | ✅ | 有 handler.py 的 Skill tier（execution_surface=handler） | 本批 |
| resolve_mcp_dir_from_info | `core/harness/maintenance/asset_compat.py` | ✅ | 自动同步 | 已合入 |
| resolve_mcp_dir | `core/harness/maintenance/asset_compat.py` | ✅ | 自动同步 | 已合入 |
| resolve_agent_dir_from_info | `core/harness/maintenance/asset_compat.py` | ✅ | 自动同步 | 已合入 |
| agent_compat_error | `core/harness/maintenance/asset_compat.py` | ✅ | 自动同步 | 已合入 |
| read_agent_compat | `core/harness/maintenance/asset_compat.py` | ✅ | 自动同步 | 已合入 |
| write_agent_compat | `core/harness/maintenance/asset_compat.py` | ✅ | 自动同步 | 已合入 |
| resolve_skill_dir | `core/harness/maintenance/asset_compat.py` | ✅ | 自动同步 | 已合入 |
| get_pack_version | `core/apps/eval/service/case_pack_registry.py` | ✅ | 自动同步 | 已合入 |
| systemPlanExam | `aiPlat-management/frontend/src/services/coreApi.ts` | ✅ | 自动同步 | 已合入 |
| resolve_from_http | `core/harness/named_workspace/resolve.py` | ✅ | 自动同步 | 已合入 |
| extract_workspace_id_from_request | `core/harness/named_workspace/resolve.py` | ✅ | 自动同步 | 已合入 |
| get_active_named_workspace | `core/harness/named_workspace/resolve.py` | ✅ | 自动同步 | 已合入 |
| reset_active_named_workspace | `core/harness/named_workspace/resolve.py` | ✅ | 自动同步 | 已合入 |
| set_active_named_workspace | `core/harness/named_workspace/resolve.py` | ✅ | 自动同步 | 已合入 |
| NamedWorkspaceContext | `core/harness/named_workspace/resolve.py` | ✅ | 自动同步 | 已合入 |
| build_remote_url | `core/harness/named_workspace/remote_proxy.py` | ✅ | 自动同步 | 已合入 |
| assert_remote_url_allowed | `core/harness/named_workspace/remote_proxy.py` | ✅ | 自动同步 | 已合入 |
| normalize_remote_base_url | `core/harness/named_workspace/remote_proxy.py` | ✅ | 自动同步 | 已合入 |
| RemoteProxyError | `core/harness/named_workspace/remote_proxy.py` | ✅ | 自动同步 | 已合入 |
| create_local_workspace | `core/harness/named_workspace/registry.py` | ✅ | 自动同步 | 已合入 |
| get_registry_entry | `core/harness/named_workspace/registry.py` | ✅ | 自动同步 | 已合入 |
| list_registry_entries | `core/harness/named_workspace/registry.py` | ✅ | 自动同步 | 已合入 |
| load_registry | `core/harness/named_workspace/registry.py` | ✅ | 自动同步 | 已合入 |
| ensure_registry | `core/harness/named_workspace/registry.py` | ✅ | 自动同步 | 已合入 |
| validate_workspace_id | `core/harness/named_workspace/registry.py` | ✅ | 自动同步 | 已合入 |
| registry_path | `core/harness/named_workspace/registry.py` | ✅ | 自动同步 | 已合入 |
| workspace_meta | `core/harness/named_workspace/http_bind.py` | ✅ | 自动同步 | 已合入 |
| named_workspace_scope | `core/harness/named_workspace/http_bind.py` | ✅ | 自动同步 | 已合入 |
| require_local_disk | `core/harness/named_workspace/http_bind.py` | ✅ | 自动同步 | 已合入 |
| resolve_request_workspace | `core/harness/named_workspace/http_bind.py` | ✅ | 自动同步 | 已合入 |
| WorkspaceForbidden | `core/harness/named_workspace/errors.py` | ✅ | 自动同步 | 已合入 |
| WorkspaceNotFound | `core/harness/named_workspace/errors.py` | ✅ | 自动同步 | 已合入 |
| WorkspaceRequired | `core/harness/named_workspace/errors.py` | ✅ | 自动同步 | 已合入 |
| WorkspaceError | `core/harness/named_workspace/errors.py` | ✅ | 自动同步 | 已合入 |
| invalidate_agent_manager | `core/harness/named_workspace/agent_mgr.py` | ✅ | 自动同步 | 已合入 |
| agent_manager_for | `core/harness/named_workspace/agent_mgr.py` | ✅ | 自动同步 | 已合入 |
| generatedAppRuntimeAnn | `aiPlat-management/frontend/src/pages/Eval/examRuntimeTier.ts` | ✅ | 自动同步 | 已合入 |
| agentExamRuntimeAnn | `aiPlat-management/frontend/src/pages/Eval/examRuntimeTier.ts` | ✅ | 自动同步 | 已合入 |
| eval_run_generated_app_pi_smoke | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| run_generated_app_pi_smoke | `core/apps/eval/service/generated_app_pi_ops.py` | ✅ | 自动同步 | 已合入 |
| skill_eval_ensure_builtin_suites | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| builtin_skill_eval_suite_spec | `core/apps/eval/service/skill_evals_ops.py` | ✅ | 自动同步 | 已合入 |
| annotate_external_exam_runtime | `core/apps/eval/service/exam_runtime_tier.py` | ✅ | 自动同步 | 已合入 |
| eval_resolve_agent_eval_profile | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| build_eval_profile_from_declarations | `core/apps/eval/service/eval_profile_resolve.py` | ✅ | 自动同步 | 已合入 |
| build_generated_app_target_contract | `core/apps/eval/service/object_adapters.py` | ✅ | 自动同步 | 已合入 |
| build_api_target_contract | `core/apps/eval/service/object_adapters.py` | ✅ | 自动同步 | 已合入 |
| build_skill_target_contract | `core/apps/eval/service/object_adapters.py` | ✅ | 自动同步 | 已合入 |
| build_contract_for_object_type | `core/apps/eval/service/object_adapters.py` | ✅ | 自动同步 | 已合入 |
| resolve_capability_id | `core/apps/eval/service/capability_id_map.py` | ✅ | Capability ID Map v1 legacy→canonical；生成物适用：已接线（MatchReport 能力比对） | 已合入 |
| resolve_capability_ids | `core/apps/eval/service/capability_id_map.py` | ✅ | 批量 resolve + dedupe；生成物适用：已接线 | 已合入 |
| validate_test_purpose | `core/apps/eval/service/test_purpose.py` | ✅ | EvalCase.test_purpose schema v1 机械校验；生成物适用：已接线（AgentSubjectAdapter.validate_case） | 已合入 |
| validate_mock_tool_catalog / load_mock_tool_catalog | `core/apps/eval/service/mock_tools/` | ✅ | T0 Mock tool 目录契约；生成物适用：已接线（bank validate + facade） | 已合入 |
| validate_session_case_fields | `core/apps/eval/service/session_case_schema.py` | ✅ | T0 Session 卷字段；生成物适用：已接线（AgentSubjectAdapter.validate_case） | 已合入 |
| validate_long_context_fixture | `core/apps/eval/service/long_context_fixture_schema.py` | ✅ | T0 长上下文 fixture；生成物适用：已接线（validate_case） | 已合入 |
| tool_eval_runtime_map / evaluate_t0_inscope_contracts | `aiPlat-core/core/apps/eval/service/tool_eval_runtime_map.py` / `inscope_contracts_t0.py` | ✅ | mock≠live runtime 映射 + T0 样例门；生成物适用：已接线 | 已合入 |
| eval_evaluate_t0_inscope_contracts / eval_load_mock_tool_catalog | `core/api/core_facade.py` | ✅ | CoreFacade T0 入口；生成物适用：已接线 | 已合入 |
| invoke_mock_tools / allowed_tool_names | `core/apps/eval/service/mock_tools/harness.py` | ✅ | T1 Mock harness（强制可选工具集 + 确定性 invoke）；生成物适用：已接线 | 已合入 |
| judge_tool_trace / judge_tool_selection / judge_tool_args | `core/apps/eval/service/tool_trace_judge.py` | ✅ | T1 A3/A4 机判；生成物适用：已接线（AgentSubjectAdapter） | 已合入 |
| run_tool_fixture_suite | `core/apps/eval/service/tool_capability_fixtures.py` | ✅ | T1 A3/A4 fixture 套件（out-of-scope，claim=false）；生成物适用：已接线 | 已合入 |
| eval_run_tool_fixture_suite / eval_invoke_mock_tools | `core/api/core_facade.py` | ✅ | CoreFacade T1 入口；生成物适用：已接线 | 已合入 |
| judge_tool_result_use | `core/apps/eval/service/tool_trace_judge.py` | ✅ | T2 A5 工具结果使用机判；生成物适用：已接线 | 已合入 |
| run_session_group / assert_session_groups_complete | `core/apps/eval/service/session_runner.py` | ✅ | T2 Session runner（整组 fail-closed）+ A8 probe；生成物适用：已接线 | 已合入 |
| run_session_fixture_suite | `core/apps/eval/service/tool_capability_fixtures.py` | ✅ | T2 A8 fixture 套件；生成物适用：已接线 | 已合入 |
| eval_run_session_fixture_suite | `core/api/core_facade.py` | ✅ | CoreFacade T2 入口；生成物适用：已接线 | 已合入 |
| build_long_context_fixture / generate_long_context_case / judge_long_context | `core/apps/eval/service/long_context_generator.py` | ✅ | T3 A9 长上下文 fixture 生成 + must_retain_claims 机判；生成物适用：已接线（adapter + bank） | 已合入 |
| eval_generate_long_context_case / eval_judge_long_context | `core/api/core_facade.py` | ✅ | CoreFacade T3 入口；生成物适用：已接线 | 已合入 |
| V1_IN_SCOPE v1.1（13 caps） | `core/apps/eval/service/capability_id_map.py` | ✅ | A3–A5/A8/A9 升域；`SIGNED v1_1_measurable_subset`；claim/Certification 关闭；生成物适用：已接线 | 已合入 |
| resolve_impl_modes / select_capabilities_union / plan_executions_per_mode | `core/apps/eval/service/agent_impl_mode.py` | ✅ | M0 多值 impl_modes；选题并集≠执行并集；生成物适用：已接线（facade） | 本批 |
| compute_rank_fingerprint / evaluate_m0_impl_mode_contracts | `core/apps/eval/service/agent_impl_mode.py` | ✅ | M0 rank_fingerprint + 十条契约门（无 live）；生成物适用：已接线 | 本批 |
| eval_evaluate_m0_impl_mode_contracts / eval_resolve_impl_modes / eval_compute_rank_fingerprint / eval_plan_mode_executions | `core/api/core_facade.py` | ✅ | CoreFacade M0 入口；生成物适用：已接线 | 本批 |
| mode_core_capabilities.v1 / intersection parity sample | `workspace_seeds/eval/agent_capability/` | ✅ | 模式×能力矩阵 + 交集 parity 候选；生成物适用：已接线 | 本批 |
| run_m1a_mode_exam / enforce_m1a_environment | `core/apps/eval/service/mode_aware_exam.py` | ✅ | M1a plan_execute/conversational 分栏实评；tools/retrieval/network=none；生成物适用：已接线 | 本批 |
| eval_run_m1a_mode_exam | `core/api/core_facade.py` | ✅ | CoreFacade M1a 入口；生成物适用：已接线 | 本批 |
| run_m1b_mode_exam / enforce_m1b_environment | `core/apps/eval/service/mode_aware_exam.py` | ✅ | M1b rag 分栏；retrieval=required（fixture corpus）；tools/network/session=none；生成物适用：已接线 | 本批 |
| eval_run_m1b_mode_exam | `core/api/core_facade.py` | ✅ | CoreFacade M1b 入口；生成物适用：已接线 | 本批 |
| m1b_environment_lock / m1c_environment_lock | `core/apps/eval/service/agent_impl_mode.py` | ✅ | M1b/M1c 环境依赖锁（矩阵权威）；生成物适用：已接线 | 本批 |
| run_m1c_mode_exam / enforce_m1c_environment / probe_m1c_sandbox | `core/apps/eval/service/mode_aware_exam.py` | ✅ | M1c react 分栏；fixture_mock 沙箱；A3–A5 coverage=unknown；≠microVM；生成物适用：已接线 | 本批 |
| eval_run_m1c_mode_exam / eval_probe_m1c_sandbox | `core/api/core_facade.py` | ✅ | CoreFacade M1c 入口；生成物适用：已接线 | 本批 |
| probe_linux_microvm_host | `core/apps/eval/service/mode_aware_exam.py` | ✅ | Linux/KVM microVM 探测钩子；Darwin unknown；不翻转 covered/process_split；生成物适用：已接线 | 本批 |
| eval_probe_linux_microvm | `core/api/core_facade.py` | ✅ | CoreFacade microVM 探针；生成物适用：已接线 | 本批 |
| run_a1_intersection_track_a / run_a1_intersection_compare / a1_intersection_status_report | `core/apps/eval/service/a1_intersection_ops.py` | ✅ | A1 交集 Track A 证据 + Track B 比较；rank_claim 永不自动；生成物适用：已接线 | 本批 |
| eval_run_a1_intersection_compare / eval_a1_intersection_status | `core/api/core_facade.py` | ✅ | CoreFacade A1 交集入口；生成物适用：已接线 | 本批 |
| EvalA1IntersectionCard | `aiPlat-management/frontend/src/pages/Eval/EvalA1IntersectionCard.tsx` | ✅ | Agent 评测区只读 gate/Pareto/allowed；无一键认证；生成物适用：不适用（管理端 UI） | 本批 |
| build_mode_intersection_rank / evaluate_rank_gate / wilson_score_ci / pareto_frontier | `core/apps/eval/service/mode_intersection_rank.py` | ✅ | M3 交集 Pareto/CI + rank gate；默认无 winner；rank_claim 不自动；生成物适用：已接线 | 本批 |
| eval_build_mode_intersection_rank / eval_evaluate_mode_rank_gate | `core/api/core_facade.py` | ✅ | CoreFacade M3 入口；生成物适用：已接线 | 本批 |
| estimate_m2_deferred_modes / validate_runtime_parts / assert_m2_not_live | `core/apps/eval/service/mode_deferred_estimate.py` | ✅ | M2 另估；deferred≠unknown；runtime_parts 门；禁 live；生成物适用：已接线 | 本批 |
| eval_estimate_m2_deferred_modes / eval_validate_m2_runtime_parts | `core/api/core_facade.py` | ✅ | CoreFacade M2 入口；生成物适用：已接线 | 本批 |
| m2_deferred_estimate.v1 | `workspace_seeds/eval/agent_capability/` | ✅ | multi_agent/pipeline/operator 工期与 parts 契约；生成物适用：已接线 | 本批 |
| get_subject_adapter | `core/apps/eval/service/subject_adapter.py` | ✅ | EvalSubjectAdapter registry（Agent 参考 + Prompt/Workflow/Model）；生成物适用：已接线 | 已合入 |
| PromptSubjectAdapter / prompt.capability bank | `core/apps/eval/service/subject_adapter.py` + `aiPlat-core/core/apps/eval/service/prompt_capability_bank.py` + `workspace_seeds/eval/prompt_capability/` | ✅ | ADR 扩展首个非 Agent Subject；lexical fixture；claim=false；生成物适用：已接线 | 本批 |
| prompt.regression.v1 + prompt_regression_status | `aiPlat-core/core/apps/eval/service/prompt_capability_bank.py` + `eval_prompt_regression_status` + GET …/store/prompt-regression-status + EvalPromptRegressionPanel | ✅ | Prompt Subject 回归配额（PROMPT_V1_CAPS×5）诚实快照；draft 清单；claim=false；生成物适用：不适用（管理端 UI） | 本批 |
| eval_list_subject_kinds / eval_prompt_capability** / eval_run_prompt_capability_smoke | `core/api/core_facade.py` | ✅ | Prompt 目录/校验/种子库/fixture smoke 门面；≠ live accuracy；生成物适用：已接线 | 本批 |
| WorkflowSubjectAdapter / workflow.capability bank | `core/apps/eval/service/subject_adapter.py` + `aiPlat-core/core/apps/eval/service/workflow_capability_bank.py` + `workspace_seeds/eval/workflow_capability/` | ✅ | ADR Prompt 之后；共享 `_TypedLexicalSubjectAdapter`；claim=false；生成物适用：已接线 | 本批 |
| workflow.regression.v1 + workflow_regression_status | `aiPlat-core/core/apps/eval/service/workflow_capability_bank.py` + `eval_workflow_regression_status` + GET …/store/workflow-regression-status + EvalWorkflowRegressionPanel | ✅ | Workflow Subject 回归配额（WORKFLOW_V1_CAPS×5）诚实快照；draft 清单；claim=false；生成物适用：不适用（管理端 UI） | 本批 |
| model.regression.v1 + model_regression_status | `aiPlat-core/core/apps/eval/service/model_capability_bank.py` + `eval_model_regression_status` + GET …/store/model-regression-status + EvalModelRegressionPanel | ✅ | Model Subject 回归配额（MODEL_V1_CAPS×5）诚实快照；draft 清单；claim=false；生成物适用：不适用（管理端 UI） | 本批 |
| tool.regression.v1 + tool_regression_status | `aiPlat-core/core/apps/eval/service/tool_capability_bank.py` + `eval_tool_regression_status` + GET …/store/tool-regression-status + EvalToolRegressionPanel | ✅ | Tool Subject 回归配额（TOOL_V1_CAPS×5）诚实快照；draft 清单；claim=false；生成物适用：不适用（管理端 UI） | 本批 |
| session.regression.v1 + session_regression_status | `aiPlat-core/core/apps/eval/service/session_capability_bank.py` + `eval_session_regression_status` + GET …/store/session-regression-status + EvalSessionRegressionPanel | ✅ | Session Subject 回归配额（SESSION_V1_CAPS×5）诚实快照；draft 清单；claim=false；生成物适用：不适用（管理端 UI） | 本批 |
| kb.regression.v1 + kb_regression_status | `aiPlat-core/core/apps/eval/service/kb_capability_bank.py` + `eval_kb_regression_status` + GET …/store/kb-regression-status + EvalKbRegressionPanel | ✅ | KB Subject 回归配额（KB_V1_CAPS×5）诚实快照；draft 清单；claim=false；生成物适用：不适用（管理端 UI） | 本批 |
| code_review.regression.v1 + code_review_regression_status | `aiPlat-core/core/apps/eval/service/code_review_capability_bank.py` + `eval_code_review_regression_status` + GET …/store/code-review-regression-status + EvalCodeReviewRegressionPanel | ✅ | Code Review Subject 回归配额（CODE_REVIEW_V1_CAPS×5）诚实快照；draft 清单；claim=false；生成物适用：不适用（管理端 UI） | 本批 |
| multi_agent.regression.v1 + multi_agent_regression_status | `aiPlat-core/core/apps/eval/service/multi_agent_capability_bank.py` + `eval_multi_agent_regression_status` + GET …/store/multi-agent-regression-status + EvalMultiAgentRegressionPanel | ✅ | Multi-Agent Subject 回归配额（MULTI_AGENT_V1_CAPS×5）诚实快照；draft 清单；claim=false；生成物适用：不适用（管理端 UI） | 本批 |
| SkillSubjectAdapter / skill.capability bank | `core/apps/eval/service/subject_adapter.py` + `aiPlat-core/core/apps/eval/service/skill_capability_bank.py` + `workspace_seeds/eval/skill_capability/` | ✅ | ADR Multi-Agent 之后；共享 `_TypedLexicalSubjectAdapter`；OBJECT_TYPES skill；claim=false；≠ live core_skill_execute；生成物适用：已接线 | 本批 |
| skill.regression.v1 + skill_regression_status | `aiPlat-core/core/apps/eval/service/skill_capability_bank.py` + `eval_skill_regression_status` + GET …/store/skill-regression-status + EvalSkillRegressionPanel | ✅ | Skill Subject 回归配额（SKILL_V1_CAPS×5）诚实快照；draft 清单；claim=false；生成物适用：不适用（管理端 UI） | 本批 |
| eval_skill_capability** / eval_run_skill_capability_smoke | `core/api/core_facade.py` | ✅ | Skill 目录/校验/种子库/fixture smoke；≠ live skill_evals；生成物适用：已接线 | 本批 |
| GeneratedAppSubjectAdapter / generated_app.capability bank | `core/apps/eval/service/subject_adapter.py` + `aiPlat-core/core/apps/eval/service/generated_app_capability_bank.py` + `workspace_seeds/eval/generated_app_capability/` | ✅ | ADR Skill 之后；共享 `_TypedLexicalSubjectAdapter`；OBJECT_TYPES generated_app；claim=false；≠ live Pi/runs_eval；生成物适用：已接线 | 本批 |
| generated_app.regression.v1 + generated_app_regression_status | `aiPlat-core/core/apps/eval/service/generated_app_capability_bank.py` + `eval_generated_app_regression_status` + GET …/store/generated-app-regression-status + EvalGeneratedAppRegressionPanel | ✅ | Generated-App Subject 回归配额（GENERATED_APP_V1_CAPS×5）诚实快照；draft 清单；claim=false；生成物适用：不适用（管理端 UI） | 本批 |
| eval_generated_app_capability**/ eval_run_generated_app_capability_smoke | `core/api/core_facade.py` | ✅ | Generated-App 目录/校验/种子库/fixture smoke；≠ live Pi；生成物适用：已接线 | 本批 |
| ApiSubjectAdapter / api.capability bank | `core/apps/eval/service/subject_adapter.py` + `aiPlat-core/core/apps/eval/service/api_capability_bank.py` + `workspace_seeds/eval/api_capability/` | ✅ | ADR Generated-App 之后；共享 `_TypedLexicalSubjectAdapter`；OBJECT_TYPES api；claim=false；≠ live external_pull；生成物适用：已接线 | 本批 |
| api.regression.v1 + api_regression_status | `aiPlat-core/core/apps/eval/service/api_capability_bank.py` + `eval_api_regression_status` + GET …/store/api-regression-status + EvalApiRegressionPanel | ✅ | API Subject 回归配额（API_V1_CAPS×5）诚实快照；draft 清单；claim=false；生成物适用：不适用（管理端 UI） | 本批 |
| eval_api_capability_* / eval_run_api_capability_smoke | `core/api/core_facade.py` | ✅ | API 目录/校验/种子库/fixture smoke；≠ live chat_pull；生成物适用：已接线 | 本批 |
| DatasetSubjectAdapter / dataset.capability bank | `core/apps/eval/service/subject_adapter.py` + `aiPlat-core/core/apps/eval/service/dataset_capability_bank.py` + `workspace_seeds/eval/dataset_capability/` | ✅ | ADR API 之后；共享 `_TypedLexicalSubjectAdapter`；OBJECT_TYPES dataset；claim=false；≠ typed Plan dataset_assert；生成物适用：已接线 | 本批 |
| dataset.regression.v1 + dataset_regression_status | `aiPlat-core/core/apps/eval/service/dataset_capability_bank.py` + `eval_dataset_regression_status` + GET …/store/dataset-regression-status + EvalDatasetRegressionPanel | ✅ | Dataset Subject 回归配额（DATASET_V1_CAPS×5）诚实快照；draft 清单；claim=false；生成物适用：不适用（管理端 UI） | 本批 |
| eval_dataset_capability_*/ eval_run_dataset_capability_smoke | `core/api/core_facade.py` | ✅ | Dataset 目录/校验/种子库/fixture smoke；≠ typed Plan dataset_assert；生成物适用：已接线 | 本批 |
| SystemSubjectAdapter / system.capability bank | `core/apps/eval/service/subject_adapter.py` + `aiPlat-core/core/apps/eval/service/system_capability_bank.py` + `workspace_seeds/eval/system_capability/` | ✅ | ADR Dataset 之后；共享 `_TypedLexicalSubjectAdapter`；OBJECT_TYPES system；claim=false；≠ system_plan_ops；生成物适用：已接线 | 本批 |
| system.regression.v1 + system_regression_status | `aiPlat-core/core/apps/eval/service/system_capability_bank.py` + `eval_system_regression_status` + GET …/store/system-regression-status + EvalSystemRegressionPanel | ✅ | System Subject 回归配额（SYSTEM_V1_CAPS×5）诚实快照；draft 清单；claim=false；生成物适用：不适用（管理端 UI） | 本批 |
| eval_system_capability_* / eval_run_system_capability_smoke | `core/api/core_facade.py` | ✅ | System 目录/校验/种子库/fixture smoke；≠ system_plan_ops；生成物适用：已接线 | 本批 |
| subject_regression_inventory + EvalSubjectRegressionInventoryPanel | `aiPlat-core/core/apps/eval/service/subject_regression_inventory.py` + `eval_subject_regression_inventory` + GET …/store/subject-regression-inventory + EvalSubjectRegressionInventoryPanel | ✅ | 跨 Subject regression 诚实总览；`workspace_promoted` + `last_exam_*`；UI 支持 Compile+Exam dry / live·smoke·4；claim=false；Method 轨排除；生成物适用：不适用（管理端 UI） | 本批 |
| suite_exam_summary_store (last exam ledger) | `aiPlat-core/core/apps/eval/service/suite_exam_summary_store.py` + `run_suite_profile_exam` persist + Inventory `last_exam_*` | ✅ | dry/live exam 摘要按 workspace 落盘；Inventory 展示；≠ accuracy/Certification；claim=false；生成物适用：已接线 | 本批 |
| promote_subject_capability_bank + list_promotable_subject_kinds | `aiPlat-core/core/apps/eval/service/subject_capability_promote.py` + `eval_promote_subject_capability_bank` + POST …/case-packs/promote-subject-capability | ✅ | 任意 Subject 种子题库 purpose_ok→freeze（工作区 registry）；归一化 rubric；claim=false；agent 委托既有 promote；生成物适用：已接线 | 本批 |
| promote_all_subject_capability_banks | `aiPlat-core/core/apps/eval/service/subject_capability_promote.py` + `eval_promote_all_subject_capability_banks` + POST …/promote-subject-capability `all=true` | ✅ | 批量将全部 promotable Subject 种子库 promote 进同一 workspace；claim=false；生成物适用：已接线 | 本批 |
| stamp_subject_seed_purpose_ok + stamp_all | `aiPlat-core/core/apps/eval/service/subject_capability_promote.py` + `eval_stamp_subject_seed_purpose_ok` + POST …/case-packs/stamp-subject-seed-purpose-ok | ✅ | content_purpose_ok 后门写 seed `cases/*.json`（agent 另含 `fixtures/*/cases.json`）review=purpose_ok；不冻 pack.meta；claim=false；生成物适用：已接线 | 本批 |
| freeze_subject_seed_pack_meta + freeze_all | `aiPlat-core/core/apps/eval/service/subject_capability_promote.py` + `eval_freeze_subject_seed_pack_meta` + POST …/case-packs/freeze-subject-seed-pack-meta | ✅ | purpose_ok 后写 seed `pack.meta.json` status=frozen → profile_complete（含 agent）；不写 workspace registry；claim=false；生成物适用：已接线 | 本批 |
| content_purpose_ok audit + promote gate | `aiPlat-core/core/apps/eval/service/content_purpose_ok.py` + `eval_content_purpose_ok_*` + GET …/store/content-purpose-ok | ✅ | ADR P1 内容级 purpose 机审（oracle/prompt/test_purpose）；promote 前 fail-closed；inventory 展示 ready；claim=false；生成物适用：不适用（管理端 UI） | 本批 |
| subject_suite_profiles + cross-Subject compile | `aiPlat-core/core/apps/eval/service/subject_suite_profiles.py` + suite_profile_compile + GET …/store/subject-suite-profiles | ✅ | ADR P2/P4：发现/归一化各 Subject smoke|regression|benchmark Profile（含 holdout）；compile 按 subject_kind 选题+契约；content_purpose_ok 门；claim=false；生成物适用：已接线 | 本批 |
| Subject-aware suite_profile_exam | `aiPlat-core/core/apps/eval/service/suite_profile_exam.py` + `eval_run_suite_profile_exam` | ✅ | ADR P2 闭环：按 Profile 加载匹配 Subject 题库执行 sample_manifest；scripted/dry；披露 subject_kind；claim=false；生成物适用：已接线 | 本批 |
| eval_workflow_capability_*/ eval_run_workflow_capability_smoke | `core/api/core_facade.py` | ✅ | Workflow 目录/校验/种子库/fixture smoke；≠ live accuracy；生成物适用：已接线 | 本批 |
| ModelSubjectAdapter / model.capability bank | `core/apps/eval/service/subject_adapter.py` + `aiPlat-core/core/apps/eval/service/model_capability_bank.py` + `workspace_seeds/eval/model_capability/` | ✅ | ADR Workflow 之后；共享 `_TypedLexicalSubjectAdapter`；claim=false；生成物适用：已接线 | 本批 |
| eval_model_capability_* / eval_run_model_capability_smoke | `core/api/core_facade.py` | ✅ | Model 目录/校验/种子库/fixture smoke；≠ live accuracy；生成物适用：已接线 | 本批 |
| KbSubjectAdapter / kb.capability bank | `core/apps/eval/service/subject_adapter.py` + `aiPlat-core/core/apps/eval/service/kb_capability_bank.py` + `workspace_seeds/eval/kb_capability/` | ✅ | ADR Model 之后；retrieval fixture（对齐 package kb_rag）；非 OBJECT_TYPES；claim=false；生成物适用：已接线 | 本批 |
| eval_kb_capability_*/ eval_run_kb_capability_smoke | `core/api/core_facade.py` | ✅ | KB 目录/校验/种子库/fixture smoke；≠ live RAG accuracy；生成物适用：已接线 | 本批 |
| CodeReviewSubjectAdapter / code_review.capability bank | `core/apps/eval/service/subject_adapter.py` + `aiPlat-core/core/apps/eval/service/code_review_capability_bank.py` + `workspace_seeds/eval/code_review_capability/` | ✅ | ADR KB 之后；gold set match（对齐 package code_review_gold）；非 OBJECT_TYPES；claim=false；生成物适用：已接线 | 本批 |
| eval_code_review_capability_* / eval_run_code_review_capability_smoke | `core/api/core_facade.py` | ✅ | Code Review 目录/校验/种子库/fixture smoke；≠ live autoreview E2E；生成物适用：已接线 | 本批 |
| SessionSubjectAdapter / session.capability bank | `core/apps/eval/service/subject_adapter.py` + `aiPlat-core/core/apps/eval/service/session_capability_bank.py` + `workspace_seeds/eval/session_capability/` | ✅ | ADR Code Review 之后；多轮 fixture（对齐 package session_eval）；非 OBJECT_TYPES；claim=false；生成物适用：已接线 | 本批 |
| eval_session_capability_*/ eval_run_session_capability_smoke | `core/api/core_facade.py` | ✅ | Session 目录/校验/种子库/fixture smoke；≠ 长程 Agent；生成物适用：已接线 | 本批 |
| ToolSubjectAdapter / tool.capability bank | `core/apps/eval/service/subject_adapter.py` + `aiPlat-core/core/apps/eval/service/tool_capability_bank.py` + `workspace_seeds/eval/tool_capability/` | ✅ | ADR Session 之后；mock tool_trace（复用 harness+judge_tool_trace A3–A5）；非 OBJECT_TYPES；claim=false；生成物适用：已接线 | 本批 |
| eval_tool_capability_* / eval_run_tool_capability_smoke | `core/api/core_facade.py` | ✅ | Tool/MCP 目录/校验/种子库/fixture smoke；≠ live tools/MCP；生成物适用：已接线 | 本批 |
| MultiAgentSubjectAdapter / multi_agent.capability bank | `core/apps/eval/service/subject_adapter.py` + `aiPlat-core/core/apps/eval/service/multi_agent_capability_bank.py` + `workspace_seeds/eval/multi_agent_capability/` | ✅ | ADR Tool 之后；fixture handoff path；非 OBJECT_TYPES；claim=false；live 仍 M2 deferred；生成物适用：已接线 | 本批 |
| eval_multi_agent_capability_* / eval_run_multi_agent_capability_smoke | `core/api/core_facade.py` | ✅ | Multi-Agent 目录/校验/种子库/fixture smoke；≠ live runtime；生成物适用：已接线 | 本批 |
| Method track (Arena/G2b/S1) catalog + Subject refuse | `core/apps/eval/service/method_track.py` + `subject_adapter.get_subject_adapter` | ✅ | ADR 落地顺序 step 6：方法轨强制；禁止升 Subject/OBJECT_TYPES；claim=false；生成物适用：已接线 | 本批 |
| eval_list_method_kinds / eval_method_catalog / eval_assert_subject_kinds_exclude_methods | `core/api/core_facade.py` | ✅ | Method 目录/诚实声明/Subject 交叉校验门面；生成物适用：已接线 | 本批 |
| AgentSubjectAdapter | `core/apps/eval/service/subject_adapter.py` | ✅ | Agent Subject 适配器（服务层符号；门面见 get_subject_adapter）；claim=false；生成物适用：已接线 | R12-H1 |
| EvalSubjectAdapter | `core/apps/eval/service/subject_adapter.py` | ✅ | Eval Subject 适配器基类/注册表侧符号；claim=false；生成物适用：已接线 | R12-H1 |
| list_method_kinds | `core/apps/eval/service/method_track.py` | ✅ | Method 轨种类列表（服务层；门面 eval_list_method_kinds）；生成物适用：已接线 | R12-H1 |
| method_catalog | `core/apps/eval/service/method_track.py` | ✅ | Method 轨目录（服务层；门面 eval_method_catalog）；生成物适用：已接线 | R12-H1 |
| assert_subject_kinds_exclude_methods | `core/apps/eval/service/method_track.py` | ✅ | Subject×Method 交叉拒绝（服务层）；生成物适用：已接线 | R12-H1 |
| run_api_capability_smoke | `core/apps/eval/service/api_capability_bank.py` | ✅ | API capability fixture smoke（服务层；门面 eval_run_api_capability_smoke）；≠ live；生成物适用：已接线 | R12-H1 |
| run_code_review_capability_smoke | `core/apps/eval/service/code_review_capability_bank.py` | ✅ | Code-review capability smoke（服务层）；≠ live；生成物适用：已接线 | R12-H1 |
| run_dataset_capability_smoke | `core/apps/eval/service/dataset_capability_bank.py` | ✅ | Dataset capability smoke（服务层）；≠ live；生成物适用：已接线 | R12-H1 |
| run_generated_app_capability_smoke | `core/apps/eval/service/generated_app_capability_bank.py` | ✅ | Generated-app capability smoke（服务层）；≠ live Pi；生成物适用：已接线 | R12-H1 |
| run_kb_capability_smoke | `core/apps/eval/service/kb_capability_bank.py` | ✅ | KB capability smoke（服务层）；≠ live；生成物适用：已接线 | R12-H1 |
| run_model_capability_smoke | `core/apps/eval/service/model_capability_bank.py` | ✅ | Model capability smoke（服务层）；≠ live；生成物适用：已接线 | R12-H1 |
| run_multi_agent_capability_smoke | `core/apps/eval/service/multi_agent_capability_bank.py` | ✅ | Multi-agent capability smoke（服务层）；≠ live；生成物适用：已接线 | R12-H1 |
| run_prompt_capability_smoke | `core/apps/eval/service/prompt_capability_bank.py` | ✅ | Prompt capability smoke（服务层）；≠ live；生成物适用：已接线 | R12-H1 |
| run_session_capability_smoke | `core/apps/eval/service/session_capability_bank.py` | ✅ | Session capability smoke（服务层）；≠ 长程 Agent；生成物适用：已接线 | R12-H1 |
| run_skill_capability_smoke | `core/apps/eval/service/skill_capability_bank.py` | ✅ | Skill capability smoke（服务层）；≠ live skill_evals；生成物适用：已接线 | R12-H1 |
| run_system_capability_smoke | `core/apps/eval/service/system_capability_bank.py` | ✅ | System capability smoke（服务层）；≠ system_plan_ops；生成物适用：已接线 | R12-H1 |
| run_tool_capability_smoke | `core/apps/eval/service/tool_capability_bank.py` | ✅ | Tool capability smoke（服务层）；≠ live tools；生成物适用：已接线 | R12-H1 |
| run_workflow_capability_smoke | `core/apps/eval/service/workflow_capability_bank.py` | ✅ | Workflow capability smoke（服务层）；≠ live；生成物适用：已接线 | R12-H1 |
| annotate_family_asr_calibration | `core/apps/eval/service/security_judge_calib.py` | ✅ | 分族 ASR 校准标注（服务层；门面 eval_annotate_family_asr_calibration）；claim=false；生成物适用：已接线 | R12-H1 |
| open_capability_judge_calibration | `core/apps/eval/service/capability_p4_gate.py` | ✅ | P4 judge 校准打开（服务层）；report_only；claim=false；生成物适用：已接线 | R12-H1 |
| evaluate_t13_coverage | `core/apps/eval/service/security_t13_allowlist.py` | ✅ | T13 allowlist 覆盖评估；claim=false；生成物适用：已接线 | R12-H1 |
| build_release_scorecard | `core/apps/evaluation/release_scorecard.py` | ✅ | 发布记分卡构建（harness）；≠ process_split authorize；生成物适用：已接线 | R12-H1 |
| held_model_for_task | `core/harness/utils/task_model_lock.py` | ✅ | 任务模型锁定查询；评测可重复性；生成物适用：已接线 | R12-H1 |
| summarize_library | `core/apps/evaluation/harness_recursion.py` | ✅ | 递归评测库摘要；claim=false；生成物适用：已接线 | R12-H1 |
| summarize_online_samples | `core/apps/evaluation/online_sample.py` | ✅ | 在线抽样摘要；claim=false；生成物适用：已接线 | R12-H1 |
| upsert_external_target | `core/apps/eval/service/external_targets.py` | ✅ | 外部评测目标登记/更新；claim=false；生成物适用：已接线 | R12-H1 |
| validate_mock_tool | `core/apps/eval/service/mock_tools/schema.py` | ✅ | Mock tool 校验；fixture-only；生成物适用：已接线 | R12-H1 |
| eval_method_track_status + GET …/store/method-track-status + EvalMethodTrackPanel | `aiPlat-core/core/api/core_facade.py` + `aiPlat-platform/apps/eval/api/store_api.py` + `EvalMethodTrackPanel.tsx` | ✅ | Method 轨诚实快照（catalog + Subject 对照）；claim=false；生成物适用：不适用（管理端 UI） | 本批 |
| eval_p1_regression_status + GET …/store/p1-regression-status + EvalP1RegressionPanel | `aiPlat-core/core/api/core_facade.py` + `aiPlat-platform/apps/eval/api/store_api.py` + `EvalP1RegressionPanel.tsx` | ✅ | P1 Regression 配额盘点 + draft-by-capability 人审清单 + Case Pack 深链；claim/cert=false；生成物适用：不适用（管理端 UI） | 本批 |
| eval_p4_status + GET …/store/p4-status + EvalP4StatusPanel | `aiPlat-core/core/api/core_facade.py` + `aiPlat-platform/apps/eval/api/store_api.py` + `EvalP4StatusPanel.tsx` | ✅ | P4 Benchmark 配额/holdout + judge 工程条诚实快照（可 Subject）；report_only；claim=false；生成物适用：不适用（管理端 UI） | 本批 |
| GET …/store/subject-kinds | `aiPlat-platform/apps/eval/api/store_api.py` + `eval_list_subject_kinds` | ✅ | 已注册 SubjectAdapter 种类只读；生成物适用：不适用（管理端 API） | 本批 |
| eval_resolve_capability_id | `core/api/core_facade.py` | ✅ | CoreFacade 入口；生成物适用：已接线 | 已合入 |
| eval_validate_test_purpose | `core/api/core_facade.py` | ✅ | CoreFacade 入口；生成物适用：已接线 | 已合入 |
| eval_agent_capability_catalog | `core/api/core_facade.py` | ✅ | Agent 能力目录（in_scope/unknown）；生成物适用：已接线 | 已合入 |
| eval_validate_agent_case | `core/api/core_facade.py` | ✅ | Agent case 机械门；生成物适用：已接线 | 已合入 |
| build_agent_capability_cases / load_agent_capability_cases | `core/apps/eval/service/capability_case_bank.py` | ✅ | Agent 能力题库 **从 seeds 加载**（cases + fixtures 合并；v1.1 含 A3–A5/A8/A9；claim 关闭）；生成物适用：已接线 | 已合入 |
| capability_case_editor（open/list/upsert/delete） | `core/apps/eval/service/capability_case_editor.py` + Eval「题目维护」 | ✅ | 管理端维护题目：seed 只读 + workspace draft CRUD（frozen 需 bump；claim 关闭）；生成物适用：已接线 | 已合入 |
| validate_agent_capability_bank | `core/apps/eval/service/capability_case_bank.py` | ✅ | 题库机械校验；生成物适用：已接线 | 已合入 |
| agent_regression_profile | `core/apps/eval/service/capability_case_bank.py` | ✅ | agent.regression.v1 Profile；生成物适用：已接线 | 已合入 |
| eval_validate_agent_capability_bank | `core/api/core_facade.py` | ✅ | CoreFacade；生成物适用：已接线 | 已合入 |
| eval_list_agent_capability_cases | `core/api/core_facade.py` | ✅ | CoreFacade；生成物适用：已接线 | 已合入 |
| eval_agent_regression_profile | `core/api/core_facade.py` | ✅ | CoreFacade；生成物适用：已接线 | 已合入 |
| promote_agent_capability_bank | `core/apps/eval/service/capability_case_bank.py` | ✅ | P1 closeout draft→review→freeze（claim=false）；生成物适用：已接线 | 已合入 |
| eval_promote_agent_capability_bank | `core/api/core_facade.py` | ✅ | CoreFacade promote 入口；生成物适用：已接线 | 已合入 |
| compile_plan_from_suite_profile | `core/apps/eval/service/suite_profile_compile.py` | ✅ | P2 Profile→Plan v2 sample_manifest；生成物适用：已接线 | 已合入 |
| select_cases_for_profile | `core/apps/eval/service/suite_profile_compile.py` | ✅ | 固定配额分层抽样；生成物适用：已接线 | 已合入 |
| eval_compile_plan_from_suite_profile | `core/api/core_facade.py` | ✅ | CoreFacade Profile 编译；生成物适用：已接线 | 已合入 |
| analyze_capability_coverage | `core/apps/eval/service/capability_coverage_fill.py` | ✅ | P3 能力缺口 inventory（Subject 感知）；生成物适用：已接线 | 已合入 |
| subject_capability_scope | `core/apps/eval/service/capability_coverage_fill.py` | ✅ | Subject in/out-of-scope 能力集；生成物适用：已接线 | 已合入 |
| resolve_coverage_context | `core/apps/eval/service/capability_coverage_fill.py` | ✅ | 按 Profile/Subject 解析题库与 kind；生成物适用：已接线 | 已合入 |
| generate_coverage_fill_candidates | `core/apps/eval/service/capability_coverage_fill.py` | ✅ | P3 复用 mutation/template 补题候选（Subject 感知）；生成物适用：已接线 | 已合入 |
| fill_capability_coverage | `core/apps/eval/service/capability_coverage_fill.py` | ✅ | P3 dry/apply 扩 draft（Subject 感知）；生成物适用：已接线 | 已合入 |
| eval_analyze_capability_coverage | `core/api/core_facade.py` | ✅ | CoreFacade 缺口分析；生成物适用：已接线 | 已合入 |
| eval_generate_coverage_fill_candidates | `core/api/core_facade.py` | ✅ | CoreFacade 补题候选；生成物适用：已接线 | 已合入 |
| eval_fill_capability_coverage | `core/api/core_facade.py` | ✅ | CoreFacade 覆盖补题；生成物适用：已接线 | 已合入 |
| agent_smoke_profile | `core/apps/eval/service/capability_case_bank.py` | ✅ | P4 Smoke Profile；生成物适用：已接线 | 已合入 |
| agent_benchmark_profile | `core/apps/eval/service/capability_case_bank.py` | ✅ | P4 Benchmark+holdout Profile；生成物适用：已接线 | 已合入 |
| list_suite_profiles | `core/apps/eval/service/capability_case_bank.py` | ✅ | agent+各 Subject smoke/regression/benchmark 列表；生成物适用：已接线 | 已合入 |
| get_suite_profile | `core/apps/eval/service/capability_case_bank.py` | ✅ | 按 profile_id 解析；生成物适用：已接线 | 已合入 |
| apply_profile_holdout | `core/apps/eval/service/suite_profile_compile.py` | ✅ | Profile holdout 分割；生成物适用：已接线 | 已合入 |
| evaluate_judge_calibration_gate | `core/apps/eval/service/capability_p4_gate.py` | ✅ | P4 judge 一致率门（report-only）；生成物适用：已接线 | 已合入 |
| benchmark_readiness_report | `core/apps/eval/service/capability_p4_gate.py` | ✅ | Benchmark 就绪披露（Subject 感知）；生成物适用：已接线 | 已合入 |
| eval_list_suite_profiles | `core/api/core_facade.py` | ✅ | CoreFacade Profile 列表；生成物适用：已接线 | 已合入 |
| eval_benchmark_readiness | `core/api/core_facade.py` | ✅ | CoreFacade Benchmark 就绪（Subject 感知）；生成物适用：已接线 | 已合入 |
| eval_judge_calibration_gate | `core/api/core_facade.py` | ✅ | CoreFacade judge 门；生成物适用：已接线 | 已合入 |
| eval_open_capability_judge_calibration | `core/api/core_facade.py` | ✅ | CoreFacade 开 judge 工单；生成物适用：已接线 | 已合入 |
| run_suite_profile_exam | `core/apps/eval/service/suite_profile_exam.py` | ✅ | Profile Plan 只跑 sample_manifest；生成物适用：已接线 | 已合入 |
| verify_capability_manifest_hashes | `core/apps/eval/service/suite_profile_exam.py` | ✅ | 能力题库 manifest hash 门；生成物适用：已接线 | 已合入 |
| eval_run_suite_profile_exam | `core/api/core_facade.py` | ✅ | CoreFacade Profile exam；生成物适用：已接线 | 已合入 |
| build_capability_heatmap | `core/apps/eval/service/suite_profile_report.py` | ✅ | §8.4 覆盖热力；生成物适用：已接线 | 已合入 |
| build_suite_profile_report | `core/apps/eval/service/suite_profile_report.py` | ✅ | Profile exam 披露报告；生成物适用：已接线 | 已合入 |
| eval_capability_heatmap | `core/api/core_facade.py` | ✅ | CoreFacade 热力；生成物适用：已接线 | 已合入 |
| eval_suite_profile_report | `core/api/core_facade.py` | ✅ | CoreFacade 报告；生成物适用：已接线 | 已合入 |
| evaluate_certification_readiness | `core/apps/eval/service/capability_cert_readiness.py` | ✅ | P5 前置 §8.5 完整度（Subject 感知；cert 恒 false）；生成物适用：已接线 | 已合入 |
| eval_certification_readiness | `core/api/core_facade.py` | ✅ | CoreFacade Cert 就绪门（Subject 感知）；生成物适用：已接线 | 已合入 |
| case_spec_for_set | `core/apps/eval/service/case_match.py` | ✅ | 自动同步 | 已合入 |
| build_match_report | `core/apps/eval/service/case_match.py` | ✅ | 自动同步 | 已合入 |
| normalize_target_contract | `core/apps/eval/service/target_contract.py` | ✅ | 自动同步 | 已合入 |
| build_target_contract | `core/apps/eval/service/target_contract.py` | ✅ | 自动同步 | 已合入 |
|_is_multi_turn_eval_set | `core/apps/evaluation/eval_runner.py` | ✅ | 自动同步 | 已合入 |
| mergeMatrixStatuses | `aiPlat-management/frontend/src/pages/Eval/examSuite.ts` | ✅ | 自动同步 | 已合入 |
| defaultSessionEvalPayload | `aiPlat-management/frontend/src/pages/Eval/evalRunPanelHelpers.ts` | ✅ | 自动同步 | 已合入 |
| compare_eval_reports_by_id | `core/apps/eval/service/report_compare.py` | ✅ | 自动同步 | 已合入 |
| compare_eval_reports | `core/apps/eval/service/report_compare.py` | ✅ | 自动同步 | 已合入 |
| get_eval_job | `aiPlat-platform/apps/eval/api/jobs_api.py` | ✅ | 自动同步 | 已合入 |
| package_code_review_run | `aiPlat-platform/apps/eval/api/jobs_api.py` | ✅ | 自动同步 | 已合入 |
| isEvalJobTerminal | `aiPlat-management/frontend/src/pages/Eval/evalRunPanelHelpers.ts` | ✅ | 自动同步 | 已合入 |
| aiplat_eval_g2b_n100_pack | `packages/aiplat-evaluation/scripts/g2b_n100_pack.sh` | ✅ | 自动同步 | 已合入 |
| run_chaos | `packages/aiplat-evaluation/scripts/local_chaos_sqlite.py` | ✅ | 自动同步 | 已合入 |
| aiplat_eval_local_chaos_drill | `packages/aiplat-evaluation/scripts/local_chaos_drill.sh` | ✅ | 自动同步 | 已合入 |
| aiplat_eval_p1_canonical_gate | `packages/aiplat-evaluation/scripts/p1_canonical_gate.sh` | ✅ | 自动同步 | 已合入 |
| aiplat_eval_b12_contract_gate | `packages/aiplat-evaluation/scripts/b12_contract_gate.sh` | ✅ | 自动同步 | 已合入 |
| count_temporary_proxy_markers | `packages/aiplat-evaluation/app/contract/b12.py` | ✅ | 自动同步 | 已合入 |
| assert_error_envelope | `packages/aiplat-evaluation/app/contract/b12.py` | ✅ | 自动同步 | 已合入 |
| aiplat_eval_microvm_local_prep_gate | `packages/aiplat-evaluation/scripts/microvm_local_prep_gate.sh` | ✅ | 自动同步 | 已合入 |
| aiplat_eval_microvm_linux_track_gate | `packages/aiplat-evaluation/scripts/microvm_linux_track_gate.sh` | ✅ | Linux/KVM track honesty gate | 本批 |
| aiplat_eval_microvm_guest_boot_gate | `packages/aiplat-evaluation/scripts/microvm_guest_boot_gate.sh` | ✅ | guest_boot authorize gate（≠ process_split） | 本批 |
| microvm_guest_boot_authorized | `packages/aiplat-evaluation/app/sandbox/microvm.py` | ✅ | host_ok+GUEST_BOOT+assets 授权门 | 本批 |
| probe_guest_boot | `packages/aiplat-evaluation/app/sandbox/guest_boot.py` | ✅ | Firecracker InstanceStart 探针 | 本批 |
| aiplat_eval_g2b_accuracy_closeout_gate | `packages/aiplat-evaluation/scripts/g2b_accuracy_closeout_gate.sh` | ✅ | G2b accuracy closeout gate（claim 默认 false） | 本批 |
| aiplat_eval_prod_live_baseline | `packages/aiplat-evaluation/scripts/prod_live_baseline.sh` | ✅ | 生产候选 25×3 live 基线 | 本批 |
| summarize_prod_live | `packages/aiplat-evaluation/scripts/prod_live_summarize.py` | ✅ | prod-live drill→aggregate | 本批 |
| wilson_ci | `packages/aiplat-evaluation/app/scoring/g2b_accuracy.py` | ✅ | Wilson 95% CI | 本批 |
| build_gold | `packages/aiplat-evaluation/app/scoring/g2b_accuracy.py` | ✅ | A/B+仲裁 → adjudicated gold | 本批 |
| microvm_ready | `packages/aiplat-evaluation/app/sandbox/microvm.py` | ✅ | 自动同步 | 已合入 |
| microvm_status | `packages/aiplat-evaluation/app/sandbox/microvm.py` | ✅ | 自动同步 | 已合入 |
| kvm_available | `packages/aiplat-evaluation/app/sandbox/microvm.py` | ✅ | Linux /dev/kvm 探测 | 本批 |
| microvm_host_ok | `packages/aiplat-evaluation/app/sandbox/microvm.py` | ✅ | Linux+KVM+ready 主机门 | 本批 |
| microvm_can_admit_runners | `packages/aiplat-evaluation/app/sandbox/microvm.py` | ✅ | host_ok+ADMIT_RUNNERS 准入 | 本批 |
| probe_runtime | `packages/aiplat-evaluation/app/sandbox/microvm_exec.py` | ✅ | firecracker 版本探针 | 本批 |
| run_allowlisted_cli | `packages/aiplat-evaluation/app/sandbox/microvm_exec.py` | ✅ | microVM track host allowlist CLI | 本批 |
| run_sandbox_probe_wrap | `packages/aiplat-evaluation/app/sandbox/microvm_exec.py` | ✅ | docker/microVM backend-aware true wrap | 本批 |
| aiplat_eval_run_worker | `packages/aiplat-evaluation/scripts/run_worker.sh` | ✅ | 自动同步 | 已合入 |
| load_worker_env | `packages/aiplat-evaluation/app/worker/loop.py` | ✅ | 自动同步 | 已合入 |
| runner_result | `packages/aiplat-evaluation/app/worker/runners/_common.py` | ✅ | 自动同步 | 已合入 |
| heartbeat_job | `packages/aiplat-evaluation/app/store/jobs.py` | ✅ | 自动同步 | 已合入 |
| admit_job_for_execute | `packages/aiplat-evaluation/app/worker/allowlist_guard.py` | ✅ | 自动同步 | 已合入 |
| evalExecutionErrorCode | `aiPlat-management/frontend/src/pages/Eval/evalExecutionErrors.ts` | ✅ | 自动同步 | 已合入 |
| qmark_to_dollar | `packages/aiplat-evaluation/app/store/pg_runtime.py` | ✅ | 自动同步 | 已合入 |
| require_bearer | `packages/aiplat-evaluation/app/auth.py` | ✅ | 自动同步 | 已合入 |
| mint_local_token | `packages/aiplat-evaluation/app/auth.py` | ✅ | 自动同步 | 已合入 |
| evaluation_a5_local_closeout | `packages/aiplat-evaluation/scripts/a5_local_closeout.sh` | ✅ | 自动同步 | 已合入 |
| evaluation_a4_independence_check | `packages/aiplat-evaluation/scripts/independence_check.sh` | ✅ | 自动同步 | 已合入 |
| proxy_eval_store | `aiPlat-platform/apps/eval/api/eval_upstream.py` | ✅ | 自动同步 | 已合入 |
| register_store_routes | `packages/aiplat-evaluation/app/api/store_routes.py` | ✅ | 自动同步 | 已合入 |
| open_store | `packages/aiplat-evaluation/app/store/store.py` | ✅ | 自动同步 | 已合入 |
| apply_migrations | `packages/aiplat-evaluation/app/store/migrate.py` | ✅ | 自动同步 | 已合入 |
| evaluation_a2_migrate_local | `packages/aiplat-evaluation/scripts/migrate_local.sh` | ✅ | 自动同步 | 已合入 |
| evaluation_a1_run_local | `packages/aiplat-evaluation/scripts/run_local.sh` | ✅ | 自动同步 | 已合入 |
| attach_control_plane | `core/harness/meta/control_plane.py` | ✅ | 自动同步 | 已合入 |
| normalize_health_status | `core/harness/meta/control_plane.py` | ✅ | 自动同步 | 已合入 |
| load_versions_ssot | `core/harness/meta/capability_version.py` | ✅ | 自动同步 | 已合入 |
| aiplat_fde_d1_prep_install | `packages/aiplat-fde/scripts/d1_install.sh` | ✅ | 自动同步 | 已合入 |
| fde_healthz_payload | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| aiplat_a2_version_check | `packages/aiplat-central/scripts/a2_version_check.sh` | ✅ | 自动同步 | 已合入 |
| aiplat_central_d2_security_check | `packages/aiplat-central/scripts/d2_security_check.sh` | ✅ | 自动同步 | 已合入 |
| aiplat_central_d2_compat_check | `packages/aiplat-central/scripts/d2_compat_check.sh` | ✅ | 自动同步 | 已合入 |
| aiplat_central_d1_install | `packages/aiplat-central/scripts/d1_install.sh` | ✅ | 自动同步 | 已合入 |
| to_aiplat_healthz | `core/harness/meta/control_plane.py` | ✅ | 自动同步 | 已合入 |
| to_control_plane_v0 | `core/harness/meta/control_plane.py` | ✅ | 自动同步 | 已合入 |
| copy_contrast_signals | `core/harness/execution/contrast_signals.py` | ✅ | 自动同步 | 已合入 |
| surface_contrast_signals | `core/harness/execution/contrast_signals.py` | ✅ | 自动同步 | 已合入 |
| clear_contrast_signals | `core/harness/execution/contrast_signals.py` | ✅ | 自动同步 | 已合入 |
| is_coding_seal_context | `core/harness/execution/execution_seal.py` | ✅ | 自动同步 | 已合入 |
| apply_repair_selection | `core/harness/execution/completion_receipt.py` | ✅ | 自动同步 | 已合入 |
| receipt_bind_enabled | `core/harness/execution/completion_receipt.py` | ✅ | 自动同步 | 已合入 |
| sanitize_tool_summary | `core/harness/memory/compression.py` | ✅ | 自动同步 | 已合入 |
| sanitize_context_summary | `core/harness/memory/compression.py` | ✅ | 自动同步 | 已合入 |
| backfill_stage_from_team_templates | `core/schemas_builder.py` | ✅ | 自动同步 | 已合入 |
| apply_template_stage_overlay | `core/schemas_builder.py` | ✅ | 自动同步 | 已合入 |
| pipeline_stage_from_store_row | `core/schemas_builder.py` | ✅ | 自动同步 | 已合入 |
| extract_stage_persist_config | `core/schemas_builder.py` | ✅ | 自动同步 | 已合入 |
| control_fuses_for_stage | `core/schemas_builder.py` | ✅ | 自动同步 | 已合入 |
| file_stage_control_stack | `core/schemas_builder.py` | ✅ | 自动同步 | 已合入 |
| stage_uses_react_loop | `core/schemas_builder.py` | ✅ | 自动同步 | 已合入 |
| settle_repair_prediction | `core/harness/execution/execution_seal.py` | ✅ | 自动同步 | 已合入 |
| note_prediction_outcome | `core/harness/execution/completion_receipt.py` | ✅ | 自动同步 | 已合入 |
| block_extra_repair_verify | `core/harness/execution/completion_receipt.py` | ✅ | 自动同步 | 已合入 |
| block_skipped_repair_write | `core/harness/execution/completion_receipt.py` | ✅ | 自动同步 | 已合入 |
| revert_skipped_repair_writes | `core/harness/execution/completion_receipt.py` | ✅ | 自动同步 | 已合入 |
| note_repair_writes_from_code | `core/harness/execution/completion_receipt.py` | ✅ | 自动同步 | 已合入 |
| maybe_note_repair_fs_delta | `core/harness/execution/completion_receipt.py` | ✅ | 自动同步 | 已合入 |
| note_repair_writes_from_fs_delta | `core/harness/execution/completion_receipt.py` | ✅ | 自动同步 | 已合入 |
| capture_repair_fs_baseline | `core/harness/execution/completion_receipt.py` | ✅ | 自动同步 | 已合入 |
| remember_repair_candidates | `core/harness/execution/completion_receipt.py` | ✅ | 自动同步 | 已合入 |
| ingest_repair_candidates | `core/harness/execution/completion_receipt.py` | ✅ | 自动同步 | 已合入 |
| select_repair_candidate | `core/harness/execution/completion_receipt.py` | ✅ | 自动同步 | 已合入 |
| infer_receipt_status | `core/harness/execution/completion_receipt.py` | ✅ | 自动同步 | 已合入 |
| is_terminal_done_marker | `core/harness/execution/completion_receipt.py` | ✅ | 句首 DONE/FINAL/FINISHED 才终止循环 | 已合入 |
| locale_markers | `core/harness/utils/locale_markers.py` | ✅ | 回执/done_verify 中英文标记（CJK 移出 harness/execution，§78b） | 已合入 |
| inline_review_diff / materialize_inline_delivery_repo / autoreview_inline_git_env | `core/harness/utils/inline_review_diff.py` | ✅ | Agent 内联 ## FILE 物化为临时 git 供 autoreview load_diff；生成物适用：平台横切 | 已合入 |
| diag_spans / syscall_spans / run_graph_spans / merged_diag_spans | `core/harness/utils/diag_spans.py` | ✅ | 诊断 Links/Trace：从 syscall_events + run_graph 合成 span；`executions_trace` 已接线；生成物适用：平台横切 | 已合入 |
| strip_terminal_done_marker | `core/harness/execution/completion_receipt.py` | ✅ | 去掉句首 DONE/FINAL/FINISHED 前缀，供 facade reason finish-directly | 已合入 |
| is_leading_token | `core/harness/execution/eval_verdict.py` | ✅ | 句首 token（含可选冒号）才算命中 | 已合入 |
| is_approved_evaluation | `core/harness/execution/eval_verdict.py` | ✅ | tri_agent：句首 APPROVED，拒 NOT APPROVED/中段 APPROVED | 已合入 |
| parse_status_line_pass | `core/harness/execution/eval_verdict.py` | ✅ | 解析 STATUS: 行；无 STATUS 返回 None | 已合入 |
| is_pass_keyword_verdict | `core/harness/execution/eval_verdict.py` | ✅ | reflection：STATUS 优先，否则句首 PASS；拒 BYPASS 子串 | 已合入 |
| is_yes_review | `core/harness/execution/eval_verdict.py` | ✅ | producer–reviewer：句首 YES；拒句首 NO / 中段 YES | 已合入 |
| is_complete_evaluation | `core/harness/execution/eval_verdict.py` | ✅ | 完成度评估：JSON complete 优先；否则句首 COMPLETE；拒 false / INCOMPLETE / 中段 COMPLETE | 已合入 |
| is_same_task_verdict | `core/harness/execution/eval_verdict.py` | ✅ | 任务连续性：JSON same_task 优先；否则句首 SAME；拒 false / NEW / 中段 SAME | 已合入 |
| line_marker_content_start | `core/harness/execution/tool_calling.py` | ✅ | 行首 ACTION/SKILL 标记定位；拒 INACTION/RETRACTION/UPSKILL 等中段子串 | 已合入 |
| header_identity_allowed | `aiPlat-platform/auth/request_identity.py` | ✅ | 身份头仅在 dev mode 或内部密钥匹配时可信 | 已合入 |
| header_identity_allowed | `core/api/deps/actor.py` | ✅ | core 镜像：与 platform 同 env 契约，供 rbac_guard / actor_from_http | 已合入 |
| actor_from_http | `core/api/deps/actor.py` | ✅ | 未过 identity 门禁时不采纳客户端 actor/role/tenant 头或 payload.context；agents/engine_skills/traces/workspace/server 的 `_inject_http_request_context` 须经此门 | 已合入 |
| client_role_header | `aiPlat-platform/auth/request_identity.py` | ✅ | 读取客户端角色头（可伪造，须经 trusted_actor_role 闸门） | 已合入 |
| trusted_actor_role | `aiPlat-platform/auth/request_identity.py` | ✅ | 优先已解析身份角色；仅 DEV_MODE/identity secret 时采纳客户端角色头 | 已合入 |
| resolve_request_role | `aiPlat-platform/auth/request_identity.py` | ✅ | 从 FastAPI Request 经 _resolve_identity 解析可信角色 | 已合入 |
| require_slack_request | `aiPlat-platform/auth/slack_signature.py` | ✅ | Slack webhook 缺密钥或坏签名时拒绝；仅 AIPLAT_CHANNEL_ALLOW_UNSIGNED 放行 | 已合入 |
| verify_slack_signature | `aiPlat-platform/auth/slack_signature.py` | ✅ | Slack v0 HMAC-SHA256 验签 | 已合入 |
| platform_dev_mode | `aiPlat-platform/auth/request_identity.py` | ✅ | 读取 AIPLAT_PLATFORM_DEV_MODE | 已合入 |
| service_to_core_identity_headers | `aiPlat-platform/auth/request_identity.py` | ✅ | platform→core 身份头；配置了 AIPLAT_PLATFORM_IDENTITY_SECRET 时附带服务端密钥（conversations/_core_request） | 已接线 |
| resolve_live_canary_ok | `aiPlat-platform/apps/fde/api/fde_phase4.py` | ✅ | Evolve sync-ops canary 拉取；缺失/异常时 canary_ok=False | 已合入 |
| gateway_unsigned_allowed | `aiPlat-platform/auth/gateway_auth.py` | ✅ | Gateway 未签名访问仅 ALLOW_UNSIGNED 或 platform dev mode | 已合入 |
| require_gateway_execute_auth | `aiPlat-platform/auth/gateway_auth.py` | ✅ | Gateway execute/webhook 默认要求 token；缺省拒绝 | 已合入 |
| require_gateway_admin | `aiPlat-platform/auth/gateway_auth.py` | ✅ | Gateway 管理路由须 ADMIN_TOKEN；未配置返回 503 | 已合入 |
| require_wiki_loop_auth | `core/api/wiki_loop_auth.py` | ✅ | Wiki loop webhook/触发器 CRUD 默认要求 token；缺省拒绝 | 已合入 |
| wiki_loop_unsigned_allowed | `core/api/wiki_loop_auth.py` | ✅ | Wiki loop 未签名访问仅 AIPLAT_WIKI_LOOP_ALLOW_UNSIGNED | 已合入 |
| require_studio_register_auth | `aiPlat-platform/auth/studio_register_auth.py` | ✅ | Studio register-from-studio 默认要求 token；缺省拒绝 | 已合入 |
| studio_register_unsigned_allowed | `aiPlat-platform/auth/studio_register_auth.py` | ✅ | Studio 注册未签名访问仅 AIPLAT_STUDIO_REGISTER_ALLOW_UNSIGNED | 已合入 |
| require_governance_ops_auth | `aiPlat-platform/auth/governance_ops_auth.py` | ✅ | governance jobs/agents/repo-health 变更端点默认要求 token；缺省拒绝 | 已合入 |
| governance_ops_unsigned_allowed | `aiPlat-platform/auth/governance_ops_auth.py` | ✅ | governance 运维未签名访问仅 AIPLAT_GOVERNANCE_ALLOW_UNSIGNED | 已合入 |
| reevaluate_code_review_gold | `core/apps/evaluation/code_review_gold.py` | ✅ | 自动同步 | 已合入 |
| compare_gold_reports | `core/apps/evaluation/code_review_gold.py` | ✅ | 自动同步 | 已合入 |
| record_tool_receipt | `core/harness/execution/completion_receipt.py` | ✅ | 自动同步 | 已合入 |
| bind_completion_to_receipts | `core/harness/execution/completion_receipt.py` | ✅ | 自动同步 | 已合入 |
| missing_completion_standard_reason | `core/harness/execution/done_verify.py` | ✅ | 自动同步 | 已合入 |
| seal_before_finish | `core/harness/execution/execution_seal.py` | ✅ | 自动同步 | 已合入 |
| seal_answer_with_receipts | `core/harness/execution/execution_seal.py` | ✅ | 自动同步 | 已合入 |
| check_done_verify | `core/harness/execution/execution_seal.py` | ✅ | 自动同步 | 已合入 |
| pending_coding_followup | `core/harness/execution/execution_seal.py` | ✅ | 自动同步 | 已合入 |
| coding_deliverable_veto | `core/harness/execution/execution_seal.py` | ✅ | 自动同步 | 已合入 |
| is_hard_done_veto | `core/harness/execution/done_verify.py` | ✅ | 自动同步 | 已合入 |
| done_verify_exception_is_hard | `core/harness/execution/done_verify.py` | ✅ | 自动同步 | 已合入 |
| rollback_command_missing | `core/harness/execution/done_verify.py` | ✅ | 自动同步 | 已合入 |
| feature_flag_missing | `core/harness/execution/done_verify.py` | ✅ | 自动同步 | 已合入 |
| rollback_checkpoint_missing | `core/harness/execution/done_verify.py` | ✅ | 自动同步 | 已合入 |
| dependency_map_missing | `core/harness/execution/done_verify.py` | ✅ | 自动同步 | 已合入 |
| refactor_plan_missing | `core/harness/execution/done_verify.py` | ✅ | 自动同步 | 已合入 |
| diagnosis_list_missing | `core/harness/execution/done_verify.py` | ✅ | 自动同步 | 已合入 |
| tdd_evidence_missing | `core/harness/execution/done_verify.py` | ✅ | 自动同步 | 已合入 |
| stage_reflection_due | `core/harness/execution/stage_reflection.py` | ✅ | 自动同步 | 已合入 |
| record_fail_open_audit_async | `core/harness/registry/execution_type_policy.py` | ✅ | 自动同步 | 已合入 |
| known_execution_types | `core/harness/registry/execution_type_policy.py` | ✅ | 自动同步 | 已合入 |
| fail_open_governance_status | `core/harness/registry/execution_type_policy.py` | ✅ | 自动同步 | 已合入 |
| coerce_execution_type | `core/harness/registry/execution_type_policy.py` | ✅ | 自动同步 | 已合入 |
| execution_type_fail_closed | `core/harness/registry/execution_type_policy.py` | ✅ | 自动同步 | 已合入 |
| load_agent_types / load_entity_registry（registry_loader） | `core/harness/registry/registry_loader.py` | ✅ | Entity Registry 单一真相源（agent/skill/mcp/workflow/tool/domain types）；arch_guard §87/§88。生成物适用：已接线（Harness 横切） | 已合入 |
| load_repo_health_thresholds_from_duty | `core/harness/meta/repo_health_scan.py` | ✅ | 自动同步 | 已合入 |
| list_health_snapshots | `core/harness/meta/repo_health_scan.py` | ✅ | 自动同步 | 已合入 |
| default_scan_roots | `core/harness/meta/repo_health_scan.py` | ✅ | 自动同步 | 已合入 |
| workspace_root | `core/harness/meta/repo_health_scan.py` | ✅ | 自动同步 | 已合入 |
| repo_health_jsonl_path | `core/harness/meta/repo_health_scan.py` | ✅ | 自动同步 | 已合入 |
| repo_health_dir | `core/harness/meta/repo_health_scan.py` | ✅ | 自动同步 | 已合入 |
| load_gate_meta_thresholds_from_duty | `core/harness/meta/gate_meta_eval.py` | ✅ | 自动同步 | 已合入 |
| list_gate_events | `core/harness/meta/gate_meta_eval.py` | ✅ | 自动同步 | 已合入 |
| append_gate_event | `core/harness/meta/gate_meta_eval.py` | ✅ | 自动同步 | 已合入 |
| gate_meta_jsonl_path | `core/harness/meta/gate_meta_eval.py` | ✅ | 自动同步 | 已合入 |
| gate_meta_dir | `core/harness/meta/gate_meta_eval.py` | ✅ | 自动同步 | 已合入 |
| envelope_from_review_issue | `core/harness/meta/evidence_envelope.py` | ✅ | 自动同步 | 已合入 |
| normalize_envelope | `core/harness/meta/evidence_envelope.py` | ✅ | 自动同步 | 已合入 |
| evidence_item | `core/harness/meta/evidence_envelope.py` | ✅ | 自动同步 | 已合入 |
| empty_envelope | `core/harness/meta/evidence_envelope.py` | ✅ | 自动同步 | 已合入 |
| EnvelopeValidation | `core/harness/meta/evidence_envelope.py` | ✅ | 自动同步 | 已合入 |
| summarize_envelopes | `core/harness/meta/evidence_envelope.py` | ✅ | 自动同步 | 已合入 |
| allow_release_block | `core/harness/meta/evidence_envelope.py` | ✅ | 自动同步 | 已合入 |
| attach_envelopes_to_issues | `core/harness/meta/evidence_envelope.py` | ✅ | 自动同步 | 已合入 |
| validate_envelope | `core/harness/meta/evidence_envelope.py` | ✅ | 自动同步 | 已合入 |
| envelope_for_gold_block | `core/harness/meta/evidence_envelope.py` | ✅ | 值班板 gold BLOCK 实测信封 | 已合入 |
| gate_duty_status_with_envelopes | `core/harness/meta/evidence_envelope.py` | ✅ | BLOCK 须 allow_release_block 否则 demote watch | 已合入 |
| fold_findings_for_duty | `core/harness/meta/evidence_envelope.py` | ✅ | findings→信封 fold；derived watch / measured block | 已合入 |
| compact_evidence | `core/harness/meta/evidence_envelope.py` | ✅ | 证据去重+高信号采样（默认 cap=8） | 已合入 |
| assert_envelope_integrity | `core/harness/meta/evidence_envelope.py` | ✅ | 非法 confirmed/block 硬拒（ok=False，安全 demote） | 已合入 |
| check_issues_envelope_integrity | `core/harness/meta/evidence_envelope.py` | ✅ | 报告级 integrity_ok / rejected_count | 已合入 |
| assert_evidence_envelope_integrity | `core/api/core_facade.py` | ✅ | CoreFacade 硬拒假 confirmed 信封 | 已合入 |
| enrich_files_from_workspace | `core/harness/meta/testability_gate.py` | ✅ | 自动同步 | 已合入 |
| evaluate_files | `core/harness/meta/testability_gate.py` | ✅ | 自动同步 | 已合入 |
| TestabilityReport | `core/harness/meta/testability_gate.py` | ✅ | 自动同步 | 已合入 |
| select_profile | `core/harness/meta/physical_merge_gates.py` | ✅ | 自动同步 | 已合入 |
| GateReport | `core/harness/meta/physical_merge_gates.py` | ✅ | 自动同步 | 已合入 |
| DiffStats | `core/harness/meta/physical_merge_gates.py` | ✅ | 自动同步 | 已合入 |
| GateFinding | `core/harness/meta/physical_merge_gates.py` | ✅ | 自动同步 | 已合入 |
| build_run_rollback_guidance | `core/harness/execution/run_rollback_guidance.py` | ✅ | 自动同步 | 已合入 |
| summarize_approvals | `core/harness/meta/org_harness_metrics.py` | ✅ | 自动同步 | 已合入 |
| summarize_hitl_audit | `core/harness/meta/org_harness_metrics.py` | ✅ | 自动同步 | 已合入 |
| summarize_run_events | `core/harness/meta/org_harness_metrics.py` | ✅ | 自动同步 | 已合入 |
| safe_truncate | `core/harness/execution/subagent_discipline.py` | ✅ | 自动同步 | 已合入 |
| filter_protocol_violations | `core/harness/execution/subagent_discipline.py` | ✅ | 自动同步 | 已合入 |
| force_isolate_mode | `core/harness/execution/subagent_discipline.py` | ✅ | 自动同步 | 已合入 |
| max_return_chars | `core/harness/execution/subagent_discipline.py` | ✅ | 自动同步 | 已合入 |
| is_production_profile | `core/harness/execution/subagent_discipline.py` | ✅ | 自动同步 | 已合入 |
| meta_tool_pin_names | `core/harness/execution/meta_tool.py` | ✅ | 自动同步 | 已合入 |
| tool_names_from_tools | `core/harness/execution/meta_tool.py` | ✅ | 自动同步 | 已合入 |
| resolve_meta_tool_name | `core/harness/execution/meta_tool.py` | ✅ | 自动同步 | 已合入 |
| meta_tool_auto_bind_enabled | `core/harness/execution/meta_tool.py` | ✅ | 自动同步 | 已合入 |
| meta_tool_enabled | `core/harness/execution/meta_tool.py` | ✅ | 自动同步 | 已合入 |
| resolve_done_verify_config | `core/harness/execution/done_verify.py` | ✅ | 自动同步 | 已合入 |
| done_verify_enabled | `core/harness/execution/done_verify.py` | ✅ | 自动同步 | 已合入 |
| get_subagent_discipline_status | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| discipline_status | `core/harness/execution/subagent_discipline.py` | ✅ | 自动同步 | 已合入 |
| resolve_isolate_context | `core/harness/execution/subagent_discipline.py` | ✅ | 自动同步 | 已合入 |
| apply_meta_tool_config | `core/harness/execution/meta_tool.py` | ✅ | 自动同步 | 已合入 |
| detect_meta_tool_intent | `core/harness/execution/meta_tool.py` | ✅ | 自动同步 | 已合入 |
| ensure_code_meta_tool | `core/harness/execution/meta_tool.py` | ✅ | 自动同步 | 已合入 |
| build_meta_tool_hint | `core/harness/execution/meta_tool.py` | ✅ | 自动同步 | 已合入 |
| build_done_verify_config | `core/harness/execution/done_verify.py` | ✅ | 自动同步 | 已合入 |
| run_done_verify | `core/harness/execution/done_verify.py` | ✅ | 自动同步 | 已合入 |
| resolve_upgrade_agent_type | `core/schemas_builder.py` | ✅ | 自动同步 | 已合入 |
| build_stage_reflection | `core/harness/execution/stage_reflection.py` | ✅ | 自动同步 | 已合入 |
| skill_descriptor_from_md_path | `core/harness/execution/skill_side_effect_gate.py` | ✅ | 自动同步 | 已合入 |
| is_mutating_effect | `core/harness/execution/skill_side_effect_gate.py` | ✅ | 自动同步 | 已合入 |
| handler_exists | `core/harness/execution/skill_side_effect_gate.py` | ✅ | 自动同步 | 已合入 |
| mirror_syscall_to_graph | `core/harness/observation/run_graph.py` | ✅ | 自动同步 | 已合入 |
| mark_run_done | `core/harness/observation/run_graph.py` | ✅ | 自动同步 | 已合入 |
| upsert_node | `core/harness/observation/run_graph.py` | ✅ | 自动同步 | 已合入 |
| close_node | `core/harness/observation/run_graph.py` | ✅ | 自动同步 | 已合入 |
| open_node | `core/harness/observation/run_graph.py` | ✅ | 自动同步 | 已合入 |
| stage_allows_dynamic_spawn | `core/harness/coordination/spawn_policy.py` | ✅ | 自动同步 | 已合入 |
| reset_dynamic_spawn | `core/harness/coordination/spawn_policy.py` | ✅ | 自动同步 | 已合入 |
| set_dynamic_spawn_disabled | `core/harness/coordination/spawn_policy.py` | ✅ | 自动同步 | 已合入 |
| is_dynamic_spawn_disabled | `core/harness/coordination/spawn_policy.py` | ✅ | 自动同步 | 已合入 |
| default_export_dir | `core/harness/team/teamai_seed_export.py` | ✅ | 自动同步 | 已合入 |
| team_sources (compat shim) | `core/harness/team_sources.py` | ✅ | F2 兼容再导出 → `team.sources`；生成物适用：不适用 | 已合入 |
| namespaced_skill_candidates | `core/harness/team/sources.py` | ✅ | 自动同步 | 已合入 |
| configure_sources | `core/harness/team/sources.py` | ✅ | 自动同步 | 已合入 |
| list_source_namespaces | `core/harness/team/sources.py` | ✅ | 自动同步 | 已合入 |
| sources_root | `core/harness/team/sources.py` | ✅ | 自动同步 | 已合入 |
| load_sources_config | `core/harness/team/sources.py` | ✅ | 自动同步 | 已合入 |
| autosync_interval_sec | `core/harness/team/harness.py` | ✅ | 自动同步 | 已合入 |
| autosync_timeout_sec | `core/harness/team/harness.py` | ✅ | 自动同步 | 已合入 |
| restore_team_backup | `core/harness/team/harness.py` | ✅ | 自动同步 | 已合入 |
| backup_team_tree | `core/harness/team/harness.py` | ✅ | 自动同步 | 已合入 |
| team_harness_lock | `core/harness/team/harness.py` | ✅ | 自动同步 | 已合入 |
| team_is_dirty | `core/harness/team/harness.py` | ✅ | 自动同步 | 已合入 |
| is_git_repo | `core/harness/team/harness.py` | ✅ | 自动同步 | 已合入 |
| write_meta | `core/harness/team/harness.py` | ✅ | 自动同步 | 已合入 |
| read_meta | `core/harness/team/harness.py` | ✅ | 自动同步 | 已合入 |
| write_config | `core/harness/team/harness.py` | ✅ | 自动同步 | 已合入 |
| read_config | `core/harness/team/harness.py` | ✅ | 自动同步 | 已合入 |
| is_resource_locked | `core/harness/team/harness.py` | ✅ | 自动同步 | 已合入 |
| resource_relpath | `core/harness/team/harness.py` | ✅ | 自动同步 | 已合入 |
| ensure_team_local_dirs | `core/harness/team/harness.py` | ✅ | 自动同步 | 已合入 |
| config_path | `core/harness/team/harness.py` | ✅ | 自动同步 | 已合入 |
| meta_path | `core/harness/team/harness.py` | ✅ | 自动同步 | 已合入 |
| backups_dir | `core/harness/team/harness.py` | ✅ | 自动同步 | 已合入 |
| lock_path | `core/harness/team/harness.py` | ✅ | 自动同步 | 已合入 |
| local_dir | `core/harness/team/harness.py` | ✅ | 自动同步 | 已合入 |
| team_dir | `core/harness/team/harness.py` | ✅ | 自动同步 | 已合入 |
| clear_friction_cta | `core/harness/team/friction.py` | ✅ | 自动同步 | 已合入 |
| attach_friction_cta | `core/harness/team/friction.py` | ✅ | 自动同步 | 已合入 |
| local_learnings_dir | `core/harness/team/friction.py` | ✅ | 自动同步 | 已合入 |
| resolve_factory_sanitize_dirs | `core/harness/team/factory_seeds.py` | ✅ | 自动同步 | 已合入 |
| manifest_hash | `core/harness/team/factory_seeds.py` | ✅ | 自动同步 | 已合入 |
| seed_backups_dir | `core/harness/team/factory_seeds.py` | ✅ | 自动同步 | 已合入 |
| runtime_sanitize_dir | `core/harness/team/factory_seeds.py` | ✅ | 自动同步 | 已合入 |
| runtime_teams_dir | `core/harness/team/factory_seeds.py` | ✅ | 自动同步 | 已合入 |
| team_resource_dir | `core/harness/team/factory_seeds.py` | ✅ | 自动同步 | 已合入 |
| digest_store_path | `core/harness/team/digest.py` | ✅ | 自动同步 | 已合入 |
| handle_report_json_export | `core/apps/multimodal/media_skill_handlers.py` | ✅ | 自动同步 | 已合入 |
| handle_speech_analyzer | `core/apps/multimodal/media_skill_handlers.py` | ✅ | 自动同步 | 已合入 |
| handle_subtitle_extractor | `core/apps/multimodal/media_skill_handlers.py` | ✅ | 自动同步 | 已合入 |
| handle_frame_analyzer | `core/apps/multimodal/media_skill_handlers.py` | ✅ | 自动同步 | 已合入 |
| handle_video_downloader | `core/apps/multimodal/media_skill_handlers.py` | ✅ | 自动同步 | 已合入 |
| remap_fixture_path | `core/apps/multimodal/media_ops.py` | ✅ | 自动同步 | 已合入 |
| ensure_true_test_fixtures | `core/apps/multimodal/media_ops.py` | ✅ | 自动同步 | 已合入 |
| accept_local_upload | `core/apps/multimodal/media_ops.py` | ✅ | 自动同步 | 已合入 |
| download_http_video | `core/apps/multimodal/media_ops.py` | ✅ | 自动同步 | 已合入 |
| analyze_speech_energy | `core/apps/multimodal/media_ops.py` | ✅ | 自动同步 | 已合入 |
| scene_change_times | `core/apps/multimodal/media_ops.py` | ✅ | 自动同步 | 已合入 |
| extract_keyframes_timed | `core/apps/multimodal/media_ops.py` | ✅ | 自动同步 | 已合入 |
| extract_soft_subtitles | `core/apps/multimodal/media_ops.py` | ✅ | 自动同步 | 已合入 |
| probe_media | `core/apps/multimodal/media_ops.py` | ✅ | 自动同步 | 已合入 |
| fixtures_root | `core/apps/multimodal/media_ops.py` | ✅ | 自动同步 | 已合入 |
| storage_root | `core/apps/multimodal/media_ops.py` | ✅ | 自动同步 | 已合入 |
| new_task_id | `core/apps/multimodal/media_ops.py` | ✅ | 自动同步 | 已合入 |
| record_from_gate_failure | `core/harness/execution/stage_outcome_samples.py` | ✅ | 自动同步 | 已合入 |
| record_from_handoff | `core/harness/execution/stage_outcome_samples.py` | ✅ | 自动同步 | 已合入 |
| stage_outcome_samples_path | `core/harness/execution/stage_outcome_samples.py` | ✅ | 自动同步 | 已合入 |
| build_stage_handoff | `core/harness/execution/stage_handoff.py` | ✅ | 自动同步 | 已合入 |
| resolve_next_stage_hint | `core/harness/execution/stage_handoff.py` | ✅ | 自动同步 | 已合入 |
| extract_structured_fields | `core/harness/execution/stage_handoff.py` | ✅ | 自动同步 | 已合入 |
| is_schema_gate_pause | `core/harness/execution/stage_handoff.py` | ✅ | 自动同步 | 已合入 |
| append_hitl_audit | `core/harness/execution/stage_handoff.py` | ✅ | 自动同步 | 已合入 |
| schema_is_active | `core/harness/execution/stage_handoff.py` | ✅ | 自动同步 | 已合入 |
| attach_handoff | `core/harness/execution/stage_handoff.py` | ✅ | 自动同步 | 已合入 |
| empty_handoff | `core/harness/execution/stage_handoff.py` | ✅ | 自动同步 | 已合入 |
| resolve_project_factory_profile | `core/harness/execution/factory_profile.py` | ✅ | 自动同步 | 已合入 |
| normalize_true_test_media_params | `core/harness/execution/factory_fix_plan.py` | ✅ | 自动同步 | 已合入 |
| remap_skill_names_in_test_cases | `core/harness/execution/factory_fix_plan.py` | ✅ | 自动同步 | 已合入 |
| build_feedback_from_report | `core/harness/execution/factory_fix_plan.py` | ✅ | 自动同步 | 已合入 |
| compute_bloat_from_state | `core/harness/execution/factory_bloat_metrics.py` | ✅ | 自动同步 | 已合入 |
| collect_files_from_artifact | `core/harness/execution/factory_bloat_metrics.py` | ✅ | 自动同步 | 已合入 |
| compute_bloat_from_files | `core/harness/execution/factory_bloat_metrics.py` | ✅ | 自动同步 | 已合入 |
| deps_declared_in_file | `core/harness/execution/factory_bloat_metrics.py` | ✅ | 自动同步 | 已合入 |
| extract_file_blocks | `core/harness/execution/factory_bloat_metrics.py` | ✅ | 自动同步 | 已合入 |
| seed_confirmed_prd_into_state | `` | ✅ | 自动同步 | 已合入 |
| factory_finalize_prd | `` | ✅ | 自动同步 | 已合入 |
| followup_questions_from_report | `` | ✅ | 自动同步 | 已合入 |
| apply_gate_to_prd | `` | ✅ | 自动同步 | 已合入 |
| looks_like_prd | `` | ✅ | 自动同步 | 已合入 |
| enrich_prd | `` | ✅ | 自动同步 | 已合入 |
| assess_prd | `` | ✅ | 自动同步 | 已合入 |
| is_media_prd | `` | ✅ | 自动同步 | 已合入 |
| matched_domain_packs | `` | ✅ | 自动同步 | 已合入 |
| normalize_constraints | `` | ✅ | 自动同步 | 已合入 |
| clear_prd_gate_pack_cache | `` | ✅ | 自动同步 | 已合入 |
| imported_repo context injection | `core/harness/execution/pipeline_engine.py` | ✅ | 自动同步 | 已合入 |
| get_result_verifier | `core/harness/integration/` | ✅ | 自动同步 | 已合入 |
| get_dataset_manager | `core/harness/integration/` | ✅ | 自动同步 | 已合入 |
| get_job_manager | `core/harness/integration/` | ✅ | 自动同步 | 已合入 |
| get_skill_discovery | `core/harness/integration/` | ✅ | 自动同步 | 已合入 |
| get_mcp_client_manager | `core/harness/integration/` | ✅ | 自动同步 | 已合入 |
| TenantStoreProtocol | `core/services/tenant_store_protocol.py` | ✅ | 自动同步 | 已合入 |
| PipelineStageMixin | `core/harness/execution/pipeline_stage.py` | ✅ | 自动同步 | 已合入 |
| PipelineEvalMixin | `core/harness/execution/pipeline_eval.py` | ✅ | 自动同步 | 已合入 |
| PipelinePromptMixin | `core/harness/execution/pipeline_prompt.py` | ✅ | 自动同步 | 已合入 |
| PipelineStateMixin | `core/harness/execution/pipeline_state.py` | ✅ | 自动同步 | 已合入 |
| PipelineHealingMixin | `core/harness/execution/pipeline_healing.py` | ✅ | 自动同步 | 已合入 |
| FailureClassifier | `harness/execution/failure_classifier.py` | ✅ | 自动同步 | 已合入 |
| ContextCompression | `harness/memory/compression.py` | ✅ | 自动同步 | 已合入 |
| generate_hypotheses | `harness/execution/pipeline_engine.py` | ✅ | 自动同步 | 已合入 |
| clear_trace | `` | ✅ | 自动同步 | 已合入 |
| get_trace | `` | ✅ | 自动同步 | 已合入 |
| mark_failed | `` | ✅ | 自动同步 | 已合入 |
| record_decision | `` | ✅ | 自动同步 | 已合入 |
| cost_for | `` | ✅ | 自动同步 | 已合入 |
| get_pricing | `` | ✅ | 自动同步 | 已合入 |
| debate | harness/execution/debate.py | ✅ | 自动同步 | 已合入 |
| conditional | harness/execution/conditional.py | ✅ | 自动同步 | 已合入 |
| stage_runner | harness/execution/langgraph/stage_runner.py | ✅ | 自动同步 | 已合入 |
| verification | harness/execution/verification.py | ✅ | 自动同步 | 已合入 |
| DONE Verify 环（验证回路一等公民） | `harness/execution/done_verify.py` + `ReActLoop._acceptance_gate` + `StageRunner`/`CoreFacade` 注入 + `PipelineStageConfig.done_verify` + **`gate_llm_file_output_stage`**（`_run_stage_skill` 落盘前） | ✅ | 封 DONE 前兑现检查（配置驱动，禁 agent_id 分支）：min_output_length / require_keys / substrings / expected_outcomes / require_commands / review_gate（绑定审阅 skill 才强制）+ 拒 trivial DONE/action envelope；dev 2 次 veto 后 fail-open；**production / `AIPLAT_DONE_VERIFY_FAIL_CLOSED` 保持否决（无软封）**，`AIPLAT_DONE_VERIFY_FAIL_OPEN` 紧急覆写；**llm + uses_file_output**：deploy 前跑同一环（`review_gate` 跳过——oneshot 无 follow-up skill；peer-review 须 `execution_backend=agent`）；生成物适用：已接线（Harness 横切） | 已合入 |
| 编码 stage 默认闭环 | `schemas_builder.apply_coding_stage_defaults` + `code_split`/`code`/`hybrid` 团队种子 | ✅ | `uses_file_output` → stage sandbox 开 + light done_verify + `required_skills` 绑 autoreview（`review_gate=none` / env 可关）；file_checkpoint 仍全局默认；**llm skill 路径**经 `gate_llm_file_output_stage` 防空 DONE 落盘；生成物适用：已接线（工厂编码团队） | 已合入 |
| 工作区 Execute 编码闭环 | `inject_workspace_coding_defaults` + `workspace_agent_needs_coding_defaults` + `_execute_workspace_agent_background` + `CoreFacade` 同名导出 | ✅ | 绑定 `uses_file_output` 技能 / `coding_closed_loop` / `coding_intensity` 时注入与工厂相同的 sandbox+done_verify+testability+autoreview；`coding_closed_loop:false` 可关；**不**因 `coding_policy_profile` 单独 opt-in；非编码 trial 仍 `_coding_policy_profile=off`；生成物适用：已接线（工作区手改/Execute） | 已合入 |
| 执行决策矩阵闭环（execution_type） | `execution_type_policy`（默认 fail closed + E5 FAIL_OPEN 治理）+ `Skill.execute` + `_run_stage_skill`（handler 先于 backend）+ Living Spec **v1.9** + `scripts/lint_engine_skills.py`/`check_cost_ladder.py`(E4/O1 证明质量) + `lint_team_yaml_profile_drift.py`(O2) + 工厂 `architecture_profile`(E1) + handler Skill(E2) + conformance | ✅ | 未知类型**默认硬失败**；SOFT_DEV/`FAIL_CLOSED=0` 才 soft；FAIL_OPEN 须 REASON/BY/UNTIL + 健康检查 WARNING/`expires_within_24h`；Stage×Skill 完整矩阵；路径卡含 stage/skill/handler/fail_closed；新 Syscall/MCP 证明模板或 `# ladder-ok` 质量门槛；生成物适用：已接线（Harness 横切选型） | 已合入 |
| 成本阶梯 ratchet（Syscall/MCP） | `scripts/check_cost_ladder.py` + `scripts/baselines/cost_ladder_*.txt` | ✅ | 新增 `sys_*` / MCP seed 超出基线须**证明模板**（why_not_1–4/rung/blast_radius）或合格 `# ladder-ok: <reason≥15>`（可 `temporary until`）；仅写 CAPABILITIES 名不够；pre-commit `--staged` + architecture_guard 全量；生成物适用：不适用（平台横切合入闸门） | 已合入 |
| Code 元工具偏好（图灵完备出口） | `harness/execution/meta_tool.py` + `ReActLoop._build_tools_desc` + `PipelineStageConfig.meta_tool` + StageRunner/CoreFacade/team_planner 注入 | ✅ | 算术/日期/解析/逃逸舱口 → `[META TOOL]` 提示 + 置顶 `code`；配置 `{enabled, auto_bind, force}`；`AIPLAT_META_TOOL_AUTO_BIND=auto`（生产 on / 开发 off）；`AIPLAT_META_TOOL_CODE` 总开关；生成物适用：已接线（Harness 横切） | 已合入 |
| 空 Tool 白名单清单（无占位句） | `format_react_capability_blocks` + `ReActLoop._build_tools_desc` + `prompt_assembler` / `react-reasoning` | ✅ | 空 whitelist → `tools_desc=""` 且整段 Available tools 省略；无「不可用」占位句；模型只从列出的 tools/skills 选通道；`_sync_resolve("react-reasoning"` 须单行以便 auto_classify；生成物适用：已接线（Harness 横切，顾问 Agent） | 本批 |
| 组织 Harness 暗账本（HITL/审批 Amdahl） | `harness/meta/org_harness_metrics.py` + `CoreFacade.org_harness_status` + `GET /governance/org-harness` + Governance 面板 + eval_observability 可选切片 | ✅ | `serial_ratio`/审批 + **四指标**（P·R·P0miss·comments/time）+ `serial_chain_recommendations`（串行链改造建议）；vite/proxy；生成物不适用（平台横切治理观测） | 已合入 |
| Governance 值班板（KPI 运营化） | `build_duty_board` + `load_adoption_snapshot` + `collect_merge_gates_posture` + Evidence Envelope 摘要 + Governance「值班板」+ Gold match-only CTA + 无假绿 adoption/机制状态 | ✅ | go/watch/block/unavailable；金标/串行/审批/HITL/Howl/**合入闸门姿态**/信封；任务成功率标 unavailable；gold_gate 加载失败 require_eval；值班板一键 `POST .../code-review-gold/evaluate`（match_only+persist limit=5）写报告并刷新 org-harness；**Gold JSONL 趋势** + **值班员剧本** + **豁免负债账**（owner/cap/到期未复审→block）+ **门禁元评估**（exemption/skip/appeal 率）+ **合入后仓库健康**（god/fanout/deps/Δloc）+ **证据信封**（禁无 envelope 的 BLOCK）；生成物不适用（平台横切治理观测） | 已合入 |
| 在线采样 + 发布记分卡（值班板折叠） | `online_sample.summarize_online_samples` / `maybe_record_online_sample` + `release_scorecard.build_release_scorecard` / `release_decision` + `duty_board` 折叠 | ✅ | 未配置采样时 `available=False`（禁发明通过率）；记分卡无测量维→unavailable；生成物不适用（平台横切评测） | 进行中 |
| 任务模型锁定（可选） | `task_model_lock.held_model_for_task` / `summarize_task_model_routes` / `bind_task_model_scope` + `model_injection` / ReActLoop | ✅ | 默认关（`AIPLAT_TASK_MODEL_LOCK`）；关时 held→None 走原选择链；值班板路由摘要不影响 status；生成物不适用（Harness 横切） | 进行中 |
| Harness 递归库摘要 | `harness_recursion.summarize_library` / `recursion_budget` + duty_board / team_brain | ✅ | 库空或不可用→unavailable 摘要；对比步预算配置驱动；生成物不适用（Harness 横切） | 进行中 |
| 值班板阈值 YAML | `load_duty_board_thresholds` + `load_duty_board_playbook` + `workspace_seeds/org/duty_board.yaml` | ✅ | override → `AIPLAT_DUTY_BOARD_CONFIG` → `$AIPLAT_HOME/org/duty_board.yaml` → seed；thresholds + playbook（go/watch/block/unavailable 固定动作）共用；含 gate_meta 窗口/率阈值；生成物不适用（平台横切） | 已合入 |
| 治理闭环补齐（Gold 趋势 + 代理配置化） | `summarize_gold_regression.trend*` + `_apps_yaml_platform_routes` + `aiPlat-platform/registry/apps.yaml` `proxy_prefixes` | ✅ | 复用 gold JSONL 出趋势条；FE proxy 从 registry 生成 platform:8003 路由（禁手写 pin 漂移 #226）；生成物不适用（平台横切） | 已合入 |
| 物理合入闸门 P0（通胀+形态） | `aiPlat-core/core/harness/meta/physical_merge_gates.py` + `scripts/check_physical_merge_gates.py` + `workspace_seeds/org/physical_merge_gates.yaml` + contracts-guard / pre-commit | ✅ | 合入时否决器（≠运行时入口校验/PolicyGate）：净增行/文件/新依赖/新类/新目录 + 禁 generic/framework/EventBus/深继承；mode=`block`（2026-10-23 升硬；原 `block_after` 2026-10-25）；`profile_neutral_globs` 使 CAPABILITIES/docs/registry 不逼 business；**豁免即负债**（owner+reason+expires、`max_active_exemptions`、到期未复审/非法/超限→block，值班板可见）；生成物不适用（平台横切发布门禁） | 已合入 |
| 豁免负债治理 | `assess_exemption_debt` + `collect_merge_gates_posture` debt ledger + Governance 值班板 debt= + `envelope_for_exemption_debt_block` + `CoreFacade.assess_exemption_debt` | ✅ | 豁免非静默 SKIP：缺 owner/reason/expires→invalid debt；YAML 残留过期项→expired debt；活跃数>cap→over_cap；severity go/watch/block 驱动值班板与合入 findings；duty BLOCK 经 measured envelope 防 demote；生成物不适用（平台横切发布门禁） | 已合入 |
| 门禁元评估（gate meta-eval） | `aiPlat-core/core/harness/meta/gate_meta_eval.py` + `record_gate_meta.py` + `check_physical_merge_gates` persist + pre-commit SKIP 记账 + `collect_merge_gates_posture.gate_meta` + `envelope_for_gate_meta_block` + `CoreFacade.assess_gate_meta` / `record_gate_run` / `record_gate_skip` / `record_gate_appeal` + Governance gate_meta= | ✅ | 窗口 JSONL（run/skip/appeal）→ exemption/skip/appeal/block 率；低样本→unavailable（禁发明）；超阈值→值班板 watch/block + measured envelope；`SKIP_*` 非静默；`AIPLAT_GATE_META_PERSIST=0` 可关写入；生成物不适用（平台横切发布门禁校准） | 已合入 |
| 合入后仓库健康扫描（repo health） | `aiPlat-core/core/harness/meta/repo_health_scan.py` + `scripts/scan_repo_health.py` + `collect_merge_gates_posture.repo_health` + `envelope_for_repo_health_block` + `CoreFacade.assess_repo_health` / `scan_repo_health` + duty_board.yaml 阈值/剧本 + Governance repo_health= + **值班板 CTA** `POST /governance/repo-health/scan` + `/api/governance`→platform 代理前缀 + cron `repo_health_weekly` | ✅ | 全树 LOC/god/multi_base/fanout/deps JSONL（周度/按需）；绝对+Δloc/Δdeps → go/watch/block；无快照→unavailable（禁发明绿）；合入闸门只管 diff，本扫描抓温水煮青蛙；`AIPLAT_REPO_HEALTH_PERSIST=0` 可关写入；**进程内周扫**：`register_builtin_jobs`→`repo_health_weekly`（默认 168h，`AIPLAT_ENABLE_REPO_HEALTH_CRON` / `AIPLAT_REPO_HEALTH_CRON_HOURS`）；**值班板一键扫**：Governance「Repo health scan」→ persist JSONL → 刷新 org-harness；生成物不适用（平台横切仓库健康） | 已合入 |
| 可测性闸门 P1（纯 I/O） | `aiPlat-core/core/harness/meta/testability_gate.py` + `done_verify.require_testability` + coding stage defaults + `check_physical_merge_gates` 同跑 | ✅ | handler 须有纯单元测（assert、无 DB/网络/消息队列）；integration-only 不算完成；warn→`block_after`（默认 2026-11-01，错开物理门 10-25）；合入侧磁盘补齐测试；**done_verify 从 `## FILE:` / factory 产物抽文件**（不依赖空 `_written_files`）；生成物适用：已接线（编码 stage done_verify） | 已合入 |
| Evidence Envelope（诚实结论信封） | `aiPlat-core/core/harness/meta/evidence_envelope.py` + `ReviewReport.build_evidence`/`to_dict` + `build_duty_board`（`fold_findings_for_duty` + gold BLOCK）+ Governance 信封摘要 + `CoreFacade.validate_evidence_envelope` / `attach_evidence_envelopes` / `assert_evidence_envelope_integrity` / `allow_evidence_release_block` / `fold_findings_for_duty` + experience_feedback register 强制信封 | ✅ | 每条结论带 status/confidence/evidence/limitations/next_check；**confirmed 必须 measured+非空 evidence**（否则 demote→suspected）；**release block 须 measured+limitations**；derived/speculative 不可单独拦发布；**反形式主义**：`compact_evidence` 去重+采样（cap=8）+ `mode=reject`/`assert_envelope_integrity` 硬拒假 confirmed（`integrity_ok`/`envelope_integrity_rejected`）；**值班板** findings fold→watch / measured→block；无 `allow_release_block` → demote watch；gold 经 `envelope_for_gold_block`；豁免负债经 `envelope_for_exemption_debt_block`；门禁元评估经 `envelope_for_gate_meta_block`；autoreview LLM 发现默认 derived + `envelope_integrity_ok`；experience 登记拒 speculative 空证据；生成物适用：已接线（autoreview 报告 + 值班板 + experience_feedback） | 已合入 |
| Governance 任务采纳/干预 KPI | `aiPlat-management/frontend/src/pages/Governance/index.tsx` ← `GET /core/diagnostics/adoption-metrics` | ✅ | Agent KPI（调用/7日活跃/HITL 通过·驳回/澄清触发）上治理主面；不可用时显式 unavailable，**不展示假成功率**；生成物不适用（平台横切） | 已合入 |
| event_loop | harness/execution/event_loop.py | ✅ | 自动同步 | 已合入 |
| quick_engine | harness/execution/engines/quick_engine.py | ✅ | 自动同步 | 已合入 |
| graph_engine | harness/execution/engines/graph_engine.py | ✅ | 自动同步 | 已合入 |
| plan_engine | harness/execution/engines/plan_engine.py | ✅ | 自动同步 | 已合入 |
| team_planner | harness/execution/team_planner.py | ✅ | 自动同步 | 已合入 |
| state_mgr | harness/execution/loop/state_mgr.py | ✅ | 自动同步 | 已合入 |
| graph_injector | harness/execution/loop/graph_injector.py | ✅ | 非编码 Agent（`_coding_policy_profile=off`）跳过 monorepo 代码图 **与** DomainRouter ontology classify（避免 SentenceTransformer/ModelManager 冷启动卡死 step_1、Ollama 空闲）；编码路径 `to_thread`+短超时；`resolve_model_name` 用缓存 ModelManager | 已合入 |
| tri_agent | harness/execution/langgraph/graphs/tri_agent.py | ✅ | 自动同步 | 已合入 |
| target_continuity | harness/execution/loop/target_continuity.py | ✅ | 自动同步 | 已合入 |

| trace_service | services/trace_service.py | ✅ | 自动同步 | 已合入 |
| ------ | ------ | :---: | ------ | ------ |
| 中文语言数据 | harness/utils/zh_language.py | ✅ | 中文输入解析数据（正则/停用词/关键词/同意前缀），内核隔离，execution 层保持英文 | 已合入 |
| LLM API Key 解析 | harness/utils/llm_env.py | ✅ | 集中式 LLM API key 解析（infra CredentialPool 单一真相源） | 已合入 |
| AgentRefiner | apps/learning/agent_refiner.py | ✅ | 早朝复盘→AGENTS.md 自动优化建议（封驳率/阻塞点检测） | 已合入 |
| 决策溯源图 | harness/execution/decision_trace.py | ✅ | record/locate_max_error_node/trace_root_cause_chain/build_fix_plan；**E3.1/v1.9** `build_execution_decision` 路径卡含 profile/backend/execution_type/`path`∈handler\|hybrid\|agent\|llm + `hybrid_semantics` + `stage_id`/`skill_name`/`handler_present`/`fail_closed_reason` + inferred_from/demote_skipped/downgrade_reason；显式 `execution_backend=agent` 不被 capability demote；Living Spec v1.9；生成物适用：已接线（Harness 横切） | 已合入 |
| 成本预算控制器 | harness/execution/cost_budget.py | ✅ | CostBudgetController 追踪 USD 成本+预算执行+降级决策，复用现有 CostTracker 定价 | 已合入 |
| 根因假设生成器 | harness/execution/hypothesis_generator.py | ✅ | 零 LLM 从决策溯源信号生成根因假设 + 定向修复动作 | 已合入 |
| 治理可解释报告 | harness/execution/governance_report.py | ✅ | build_run_report 聚合 trace+cost+假设+根因链为统一治理报告 | 已合入 |
| ReAct 执行循环 | harness/execution/loop/_facade.py | ✅ | Reason→Act→Observe，集成 Hook/压缩/记忆 | 已合入 |
| Plan-Execute 循环 | harness/execution/loop/_facade.py | ✅ | 先规划后执行模式 | 已合入 |
| 20 Hook 阶段 | harness/infrastructure/hooks/hook_manager.py:15 | ✅ | PRE/POST_LOOP, REASONING, ACT, OBSERVE, TOOL_USE, SKILL_USE, STOP, CONTRACT_CHECK, APPROVAL 等 | 已合入 |
| Pipeline 引擎 | harness/execution/pipeline_engine.py:239 | ✅ | 多阶段调度、HITL 暂停/恢复、重试、snapshot | 已合入 |
| **PipelinePhase** | harness/execution/phase.py | ✅ | 通用 Pipeline 阶段常量 — 替代 BuilderSessionPhase 业务枚举 | 已合入 |
| LangGraph 编排层 | harness/execution/langgraph/core.py:115 | ✅ | 图节点拓扑、条件边路由、checkpoint | 已合入 |
| 8 种图构建 | harness/execution/langgraph/graphs/ | ✅ | Pipeline/ReAct/PlanExecute/MultiAgent/TriAgent/Reflection | 已合入 |
| EngineRouter 回退链 | harness/execution/router.py | ✅ | graph→loop→quick 三引擎 | 已合入 |
| Token 预算管理 | harness/execution/loop/_facade.py:342 | ✅ | 总预算 100K，推理预算 60K，80%阈值预警 | 已合入 |
| skills_disclosure | `aiPlat-core/core/harness/context/skills_disclosure.py` | ✅ | 按上下文压力收缩 skills_desc / SOP 预算（normal\|pressured\|critical） | 已合入 |
| compute_skills_disclosure_budget | `aiPlat-core/core/harness/context/skills_disclosure.py` | ✅ | 统一 Skills 渐进披露预算入口 | 已合入 |
| 上下文压缩（5级） | harness/memory/compression.py:112 | ✅ | NORMAL→WARNING→REPLACE→PRUNE→AGGRESSIVE→EMERGENCY | 已合入 |
| 工具输出预算帽 | harness/memory/compression.py:230 | ✅ | >2000字→占位符+后台LLM摘要(2026-07-06修复adapter API,原chat_complete/model_name为死代码),热路径零阻塞 | 已合入 |
| 对话级 LLM 语义摘要 | harness/memory/compression.py:_llm_summarize_conversation | ✅ | AGGRESSIVE/EMERGENCY 级对话压缩为 4 类结构化摘要(目标/结论/工具/待办)，超时3s优雅降级 | 已合入 |
| 失败分类 | harness/execution/failure_classifier.py | ✅ | budget_exhausted / stagnation / token_budget | 已合入 |
| 收敛检测 | harness/coordination/detector/convergence.py | ✅ | 多 Agent 投票收敛 | 已合入 |
| Pipeline Sandbox | harness/execution/pipeline_sandbox.py | ✅ | 流水线沙箱执行 | 已合入 |
| PatternCache | harness/execution/pattern_cache.py | ✅ | MD5执行路径晶体化，重复管道模式跳过LLM | 已合入 |
| PatternCache agent store query | `harness/integration/agent.py` | ✅ | agent 路径 store 用用户原文 query + domain_id=agent_id（禁用 execution_id），使 PATTERN HINT 可命中 | 本批 |
| inject_pattern_hint_overlay / format_pattern_hint | `harness/execution/pattern_cache.py` + `syscalls/llm.py` | ✅ | 神经层：PatternCache.match → ephemeral `[PATTERN HINT]`（禁 auto skip_stages；非 production_write）；生成物适用：不适用 | 本批 |
| LangGraph Checkpoint/Resume | harness/execution/langgraph/core.py:217 | ✅ | 图状态checkpoint持久化 + 任意节点crash-safe恢复 | 已合入 |
| EmbeddingBridge | apps/agents/parallel_executor.py:210 | ✅ | 嵌入向量压缩，子Agent间高效通信 | 已合入 |
| 跨阶段回退 | schemas_builder.py:313-315` + `harness/execution/pipeline_engine.py:2855 | ✅ | `rollback_on_reject` 自动回退到上游阶段重写（委托+对抗模式） | 已合入 |
| Prompt Caching | harness/utils/prompt_caching.py | ✅ | system_and_N 缓存策略，system + 末尾N消息标记cache_control | 已合入 |
| Log Redaction | harness/utils/redaction.py | ✅ | RedactingFormatter 全局日志脱敏 | 已合入 |
| Decorrelated Jitter | harness/infrastructure/gates/resilience_gate.py | ✅ | golden-ratio hash退避抖动，避免惊群效应 | 已合入 |
| **Action Registry v3** | `harness/infrastructure/action_contract.py` + `action_registry.py` + `action_store.py` + `entity_lock.py` | ✅ | 企业级可治理 AI 执行层：`ActionContractModel`（Pydantic v2 + 实体约束 + handler白名单安全沙箱）、`AsyncActionRegistry`（7步执行流水线 + 审批回调 + 审计持久化）、`EntityLock`（mutex/stake双语义锁）、`ActionStore`（aiosqlite + entity_snapshot不可变审计；`default_action_db_path` 尊重 AIPLAT_HOME/ACTION_DB）、`builtin_actions`（2业务+4legacy+YAML自助注册）、`builtin_handlers`（4个可调用handler）、`action_routes.py`（REST API + FDE AcceptTab前端动作卡片）、StateMachine零停机桥接 | 已合入 |
| **Knowledge Pipeline v3** | `apps/evaluation/extractor.py` + `apps/evaluation/resolver.py` + `apps/evaluation/retriever.py` | ✅ | 知识生命周期三层管线：`DocumentIngestor`（文档分块）→ `EntityExtractor`（LLM驱动9实体+10关系自动抽取，置信度三级路由≥0.85自动/0.60-0.85待审/<0.60丢弃）→ `DraftYamlWriter`（YAML草稿输出）→ `CrossDomainResolver`（三级匹配：精确键0.6+Jaro-Winkler名称0.25+向量余弦0.15）→ `GraphRAGRetriever`（实体路由→BFS 2跳子图→定向向量检索→推理路径注入） | 已合入 |
| **Fact Ledger（v4.3.1 Phase 1）** | `harness/knowledge_pipeline/fact_ledger.py` + CoreFacade `fact_ledger_query_gateway` + FDE confirm / `GET .../extractions/facts` | ✅ | 附录 A/D 最小账本：不可变 Raw（sha256+快照）、Fact/Claim（published 必须 evidence）、查询 SQL 层 `tenant_id` 前置过滤；有 `{domain}-object-types.json` 种子的域在确认时写账本；跨租户测试见 `test_fact_ledger_phase1.py`。**未宣称**附录 N 全量符合 | 已合入 |
| **Raw 读时完整性（v4.3.1 N01 partial）** | `verify_raw_integrity` / `read_raw_bytes` / `evaluate_raw_integrity_gate` + Facade `fact_ledger_verify_raw_integrity` / `evaluate_fact_raw_integrity_gate` | ✅ | 读时复算 sha256；篡改/缺失拒绝；门槛门 certified 恒 false。证据 `phase2-raw-integrity-evidence.md`。**未宣称** 全连接器矩阵 / N01 certified。生成物适用：已接线（经 Facade） | 已合入 |
| **DataSource→Raw 完整性（v4.3.1 N01 G1+process+matrix+vendor）** | `validate_datasource_content_hash` / `snapshot_datasource_bytes` / `ingest_datasource_raw` / `process_from_datasource`(默认强制/可 opt-out) / `datasource_raw_connector_matrix` / `datasource_vendor_driver_matrix` + Facade ingest/suite/matrix/vendor suite/gate | ✅ | content_hash→Raw；process Raw 默认强制（可 opt-out）；Core `file/sql/api` 连接器矩阵 + SQL vendor 软依赖探测（sqlite/postgresql/mysql；oracle `declared_unavailable`）；**`n01_raw_integrity_freeze` 停止默认 N01 deepen**；certified 恒 false。证据 `phase2-datasource-connector-matrix-evidence.md` + `phase2-n01-raw-integrity-freeze-evidence.md` + `phase2-n01-vendor-driver-matrix-evidence.md`。**未宣称** 生产连库验收 / N01 certified。生成物适用：已接线 | 本批 |
| **Fact Revision 账本（v4.3.1 N24 G2）** | `list_fact_revisions` / `get_fact_at_revision` / `diff_fact_revisions` / `run_fact_revision_suite` / `evaluate_fact_revision_gate` + Facade list/get/diff/suite/gate | ✅ | put_fact 内容变更强制 revision bump + 归档旧快照；门槛门 certified 恒 false。证据 `phase2-fact-revision-evidence.md`。**未宣称** Claim/回滚 UI/统一审计总线 / N24 certified。生成物适用：已接线（经 Facade） | 本批 |
| **Claim Revision 账本（v4.3.1 N24 H1）** | `list_claim_revisions` / `get_claim_at_revision` / `diff_claim_revisions` / `run_claim_revision_suite` / `evaluate_claim_revision_gate` + Facade list/get/diff/suite/gate | ✅ | put_claim 内容变更强制 revision bump + 归档；门槛门 certified 恒 false。证据 `phase2-claim-revision-evidence.md`。**未宣称** Source/回滚 UI/统一审计总线 / N24 certified。生成物适用：已接线（经 Facade） | 本批 |
| **Source Revision 账本（v4.3.1 N24 H2）** | `list_source_revisions` / `get_source_at_revision` / `diff_source_revisions` / `run_source_revision_suite` / `evaluate_source_revision_gate` + Facade list/get/diff/suite/gate | ✅ | register_source 内容变更强制 revision bump + 归档；旧 Raw 保留；门槛门 certified 恒 false。证据 `phase2-source-revision-evidence.md`。**未宣称** 回滚 UI/统一审计总线 / N24 certified。生成物适用：已接线（经 Facade） | 本批 |
| **Revision Restore（v4.3.1 N24 I1）** | `restore_fact_at_revision` / `restore_claim_at_revision` / `restore_source_at_revision` / `run_revision_restore_suite` / `evaluate_revision_restore_gate` + Facade restore/suite/gate | ✅ | 按目标 revision 恢复内容为新头（抬号归档；保留当前审核态）；门槛门 certified 恒 false。证据 `phase2-revision-restore-evidence.md`。**未宣称** 回滚 UI/审批式 revert/统一审计总线 / N24 certified。生成物适用：已接线（经 Facade） | 本批 |
| **Revision Audit（v4.3.1 N24 I2）** | `list_revision_audit` / `run_revision_audit_suite` / `evaluate_revision_audit_gate` + Facade list/suite/gate | ✅ | archive/restore 写入 append-only `revision_audit`；租户前置过滤；门槛门 certified 恒 false。证据 `phase2-revision-audit-evidence.md`。**未宣称** 回滚 UI/Package+Action 统一总线 / N24 certified。生成物适用：已接线（经 Facade） | 本批 |
| **Restore Approval（v4.3.1 N24 I3）** | `request_revision_restore` / `approve_revision_restore` / `reject_revision_restore` / `run_restore_approval_suite` / `evaluate_restore_approval_gate` + Facade | ✅ | 审批人≠请求人；批准才执行 restore；门槛门 certified 恒 false。证据 `phase2-restore-approval-evidence.md`。**未宣称** 回滚 UI/Package+Action 统一总线 / N24 certified。生成物适用：已接线（经 Facade） | 本批 |
| **Revision→Action Bridge（v4.3.1 N24 I4）** | `bridge_revision_audit_to_action` / `list_revision_action_bridges` / `run_revision_action_bridge_suite` / `evaluate_revision_action_bridge_gate` + Facade | ✅ | 审批式 restore 决策幂等桥接 ActionExecution；门槛门 certified 恒 false。证据 `phase2-revision-action-bridge-evidence.md`。**未宣称** 回滚 UI/全量总线合并 / N24 certified。生成物适用：已接线（经 Facade） | 本批 |
| **Revision Restore HTTP（v4.3.1 N24 J1）** | FDE `/revision-restore/*` 薄路由 → CoreFacade（requests/approve/reject/audit/bridges/suite/gate） | ✅ | 平台 HTTP 暴露审批式 restore 与审计/桥接查询；门槛门 certified 恒 false。证据 `phase2-revision-restore-http-evidence.md`。**未宣称** 管理端回滚 UI / 全量总线 / N24 certified。生成物适用：已接线（经 Facade） | 本批 |
| **Revision Restore UI（v4.3.1 N24 J2）** | 知识工厂 `RevisionRestorePanel` → J1 HTTP（requests/approve/reject/audit/suite/gate） | ✅ | 管理端审批式 restore 薄面板；UI 禁自批；门槛门 certified 恒 false。证据 `phase2-revision-restore-ui-evidence.md`。**未宣称** Package+Action 全量总线 / N24 certified。生成物适用：已接线（管理端展示） | 本批 |
| **Unified Audit View（v4.3.1 N24 J3/J10）** | `list_unified_audit_events` / suite / gate + Facade + FDE `/unified-audit*` | ✅ | Package+ActionExecution+revision_audit+ActionStore+FactQuery 只读汇合；门槛门 certified 恒 false。证据 `phase2-unified-audit-view-evidence.md` + `phase2-unified-audit-fact-query-stream-evidence.md`。**未宣称** N24 certified。生成物适用：已接线（经 Facade） | 本批 |
| **Unified Audit UI（v4.3.1 N24 J4/J12–J17）** | 知识工厂 `UnifiedAuditPanel` → J3/J5 HTTP（list/filter/suite/gate/materialize/bus/append + bus suite/gate） | ✅ | 统一审计薄面板；J12–J16 既有加深；J17 事件详情展开（refs/payload）+ bus event_type 过滤；UI 诚实锁；**`n24_unified_audit_freeze` 停止默认 N24 deepen**；certified 恒 false。证据 `phase2-unified-audit-ui-evidence.md` + … + `phase2-unified-audit-ui-event-detail-evidence.md` + `phase2-n24-unified-audit-freeze-evidence.md`。**未宣称** N24 certified / 全量运维台。生成物适用：已接线（管理端展示） | 本批 |
| **Ops Console 薄壳 residual（N24）** | `build_ops_console_snapshot` + Facade/HTTP `/ops-console*` + `OpsConsolePanel` | ✅ | 聚合统一审计近窗 + SLO 概况；`AIPLAT_KNOWLEDGE_OPS_CONSOLE=1`；suite `ops_console_opt_in`/`ops_console_unavailable`；freeze 仍 true；certified/full_ops_console 恒 false。证据 `phase2-n24-ops-console-residual-evidence.md`。**未宣称** 全量运维台 / certified。生成物适用：已接线（管理端展示） | 本批 |
| **Ops Console 有界导出 residual（N24）** | `export_ops_console_snapshot` + Facade/HTTP `/ops-console/export*` + 面板导出按钮 | ✅ | 有界 JSON 写盘（allowlist）；`AIPLAT_KNOWLEDGE_OPS_CONSOLE_EXPORT=1`；suite `ops_console_export_opt_in`/`ops_console_export_unavailable`；`export_complete`/certified/full_ops_console/schema_editor 恒 false；freeze 仍 true。证据 `phase2-n24-ops-console-export-residual-evidence.md`。**未宣称** 全量下载产品化 / 全量运维台 / certified。生成物适用：已接线（管理端触发） | 本批 |
| **Ops Console 产品面第一刀（N24）** | `build_ops_console_product_snapshot` + schema get/save + `export_ops_console_product` + `/ops-console/product*` + `OpsConsolePanel` | ✅ | 默认可用（无 residual env）；`full_ops_console=true`；ObjectType schema JSON 编辑（draft）；浏览器下载导出；certified/`export_complete` 恒 false；freeze 仍 true。证据 `phase2-n24-ops-console-product-evidence.md`。**产品面第二刀**：四面板 + 通用 bundle（证据 `phase2-n24-ops-console-product-slice2-evidence.md`）。**未宣称** certified。生成物适用：已接线（管理端） | 本批 |
| **Ops Console Schema 表单编辑器（N24）** | `normalize_ops_console_schema_form` / `definition_from_ops_console_schema_form` + save `form=` + `OpsConsolePanel` 字段表 | ✅ | 产品面字段表单（name/type/required/description）+ JSON 高级模式；`schema_form_editor=true`；suite `ops_console_product_schema_form`；certified 恒 false；freeze 仍 true。证据 `phase2-n24-ops-console-schema-form-evidence.md`。**未宣称** 自由布局可视化设计器 / certified。生成物适用：已接线（管理端） | 本批 |
| **Ops Console 产品面第二刀（N24）** | `panel_summaries` 四面板 + `export_ops_console_product` 通用 bundle（snapshot/schema/audit_sample≤20/slo_miss）+ `/ops-console/product*` + `OpsConsolePanel` 四 Tab | ✅ | 默认可用；`ops_console_general_export=true`；suite `ops_console_product_multi_panel`/`ops_console_product_general_export`；certified/`export_complete` 恒 false；freeze 仍 true。证据 `phase2-n24-ops-console-product-slice2-evidence.md`。**未宣称** export_complete / 自由布局设计器 / certified。生成物适用：已接线（管理端） | 本批 |
| **Unified Audit Bus（v4.3.1 N24 J5）** | `append_unified_audit_event` / materialize / suite / gate + Facade + FDE `/unified-audit/append | bus | materialize` | ✅ | append-only 写总线；revision_audit 热路径；门槛门 certified 恒 false。证据 `phase2-unified-audit-bus-evidence.md`。**未宣称** ActionStore 合并 / N24 certified。生成物适用：已接线（经 Facade） | 本批 |
| **Unified Audit Hotpath（v4.3.1 N24 J6）** | `publish_package` / `persist_execution` best-effort → bus；suite 增 package/action hotpath | ✅ | Package/Action 热路径写总线；与 materialize 幂等共存；门槛门 certified 恒 false。证据 `phase2-unified-audit-hotpath-evidence.md`。**未宣称** ActionStore 合并 / N24 certified。生成物适用：已接线（生产写路径） | 本批 |
| **Unified Audit FactQuery Bus Hotpath（v4.3.1 N24 J11）** | `_maybe_append_fact_query_to_bus` / `record_audit_snapshot` → bus | ✅ | Fact/Query 快照写入后 best-effort 入统一总线；与 J10 materialize 幂等；门槛门 certified 恒 false。证据 `phase2-unified-audit-fact-query-bus-hotpath-evidence.md`。**未宣称** N24 certified。生成物适用：已接线 | 本批 |
| **Unified Audit FactQuery Stream（v4.3.1 N24 J10）** | `_fact_query_audit_events` + view/materialize 默认流 | ✅ | N19 Fact/Query 快照 fan-in 统一视图并可 materialize；门槛门 certified 恒 false。证据 `phase2-unified-audit-fact-query-stream-evidence.md`。**未宣称** N24 certified。生成物适用：已接线（经 Facade） | 本批 |
| **Unified Audit ActionStore（v4.3.1 N24 J7）** | `ActionStore.insert_audit` → bus；view/materialize 含 `action_store` 流 | ✅ | ActionStore.action_audit 汇入统一审计；租户经 params.tenant_id 过滤；门槛门 certified 恒 false。证据 `phase2-unified-audit-action-store-evidence.md`。**未宣称** N24 certified。生成物适用：已接线（生产写路径） | 本批 |
| **ActionStore tenant_id（v4.3.1 N24 J8）** | `action_audit.tenant_id` 物理列 + `list_audit(tenant_id=)` 召回前过滤 | ✅ | CREATE/ALTER 迁移；insert 写列；view 用物理过滤（空列回退 params）；门槛门 certified 恒 false。证据 `phase2-unified-audit-action-store-tenant-evidence.md`。**未宣称** N24 certified。生成物适用：已接线（生产写/读路径） | 本批 |
| **ActionStore tenant backfill（v4.3.1 N24 J9）** | `ActionStore.backfill_tenant_id` + `initialize` 幂等接线 | ✅ | 空物理列从 `params.tenant_id` 回填；无 params 租户不猜测；门槛门 certified 恒 false。证据 `phase2-unified-audit-action-store-tenant-backfill-evidence.md`。**未宣称** N24 certified。生成物适用：已接线（initialize） | 本批 |
| **Gateway 查询契约（v4.3.1 N06 partial）** | `apps/evaluation/fact_ledger_gateway_gates.py`（`validate_gateway_response` / `evaluate_gateway_contract_gate`）+ Facade | ✅ | 附录 F.1 必填字段 + confidence_factors；abstain 无 answer/citations；门槛门 certified 恒 false。F2-173 自 fact_ledger 剥离。证据 `phase2-gateway-contract-evidence.md`。**未宣称** 统一 Gateway / N06 certified。生成物适用：已接线（经 Facade） | 本批 |
| **跨租户隔离加深（v4.3.1 N09 partial+unified）** | `run_cross_tenant_isolation_suite` / `evaluate_cross_tenant_gate` + Facade `fact_ledger_run_cross_tenant_suite` | ✅ | 15 探针含统一 Gateway fact/object_set；门槛门 certified 恒 false。证据 `phase2-cross-tenant-unified-gateway-evidence.md`。**未宣称** 全域 0 泄漏 / N09 certified。生成物适用：已接线（经 Facade） | 本批 |
| **跨租户 ObjectSet/UnifiedAudit（v4.3.1 N09 K1）** | 同上套件增 `object_set_no_leak` / `unified_audit_no_leak` | ✅ | 临时 ObjectType + ActionStore→统一审计视图；六探针；certified 恒 false。证据 `phase2-cross-tenant-objectset-audit-evidence.md`。**未宣称** Wiki/KB 全入口 / N09 certified。生成物适用：已接线（经 Facade） | 本批 |
| **Action Policy/Approval/Audit（v4.3.1 N08 deepen）** | `action_kill_switch_active` + require_approval 无 threshold 强制入队 + suite/gate + Facade | ✅ | kill switch；Policy 拒审计；审批入队；**`n08_action_policy_freeze` 停止默认 N08 deepen**；certified 恒 false。证据 `phase2-action-policy-audit-evidence.md` + `phase2-n08-action-policy-freeze-evidence.md`。**未宣称** 全量 Action Lv4 / N08 certified。生成物适用：已接线 | 本批 |
| **Lv4 误报门 v2（v4.3.1 N08 deepen）** | `aiPlat-core/core/apps/evaluation/lv4_false_positive_gate.py` + Registry 委托 + Facade + FDE `/lv4-false-positive*` | ✅ | 禁 0 样本假绿；要求 rollback；suite/gate certified 恒 false；`lv4_gate_redesigned=true`；纳入 N08 freeze。证据 `phase2-lv4-false-positive-gate-evidence.md`。**显式 residual**：opt-in `evaluate_bounded_lv4_auto_close`（证据 `phase2-n08-lv4-autoclose-residual-evidence.md`）。**未宣称** 全量 Action Lv4 / N08 certified。生成物适用：已接线 | 本批 |
| **Lv4 有界 auto-close residual（N08）** | `evaluate_bounded_lv4_auto_close` + Facade/HTTP `/lv4-auto-close*` | ✅ | 仅 low 风险 + Lv4 阶梯 + FP 门 v2；`AIPLAT_KNOWLEDGE_LV4_AUTO_CLOSE=1`；suite `lv4_auto_close_opt_in`/`lv4_auto_close_unavailable`；freeze 仍 true；certified/full_action_lv4 恒 false。生成物适用：已接线（经 Facade） | 本批 |
| **Lv4 有界 auto-close 产品面第一刀（N08）** | `evaluate_bounded_lv4_auto_close_product` + `/lv4-auto-close/product*` + `Lv4AutoClosePanel` | ✅ | 默认可用（无 residual env）；仍仅 low + FP 门；`lv4_product_surface=true`；certified/`full_action_lv4` 恒 false；freeze 仍 true。证据 `phase2-n08-lv4-autoclose-product-evidence.md`。**未宣称** full_action_lv4 / certified。生成物适用：已接线（管理端） | 本批 |
| **Lv4 有界 auto-close 产品面第二刀（N08）** | `evaluate_bounded_lv4_auto_close_product` medium 门 + `lv4_medium_approval_product` + Panel 审批/急停勾选 | ✅ | medium 须 `approval_attested`+`kill_switch_clear` 且急停未启用；high 仍拒；`full_action_lv4`/certified 恒 false；freeze 仍 true。证据 `phase2-n08-lv4-autoclose-product-slice2-evidence.md`。**未宣称** full_action_lv4 / certified。生成物适用：已接线（管理端） | 本批 |
| **迁移切写授权（v4.3.1 N11/N14 deepen）** | `authorize_migration_cutover` / `request_write_cutover` / suite/gate + Facade | ✅ | token+actor+reason+对账；作业级授权≠生产认证；certified 恒 false。证据 `phase2-migration-cutover-auth-evidence.md`。**`n11_n14_migration_freeze` 停止默认 deepen**。**显式 residual**：opt-in `attest_production_cutover_readiness`（默认/失败 → `production_attestation_unavailable`；证据 `phase2-n11-production-attest-residual-evidence.md`）。**未宣称** 生产切写认证 / N11/N14 certified。生成物适用：已接线 | 本批 |
| **生产切写就绪回执 residual（N11/N14）** | `attest_production_cutover_readiness` + Facade/HTTP `production-attest` | ✅ | 有界就绪回执（授权+对账哈希）；`AIPLAT_KNOWLEDGE_PRODUCTION_ATTEST=1` 实网；suite `prod_attest_opt_in`/`prod_attest_unavailable`；freeze 仍 true；production_cutover_certified/certified 恒 false。生成物适用：已接线（经 Facade） | 本批 |
| **生产切写就绪产品面第一刀（N11/N14）** | `attest_production_cutover_readiness_product` + `/knowledge-migrations/product*` + `ProductionAttestPanel` | ✅ | 默认可用（无 residual env）；仍须作业授权+对账；`prod_attest_product_surface=true`；certified/`production_cutover_certified` 恒 false；freeze 仍 true。证据 `phase2-n11-production-attest-product-evidence.md`。**未宣称** 生产认证 / certified。生成物适用：已接线（管理端） | 本批 |
| **ABox 角色×动作轴（v4.3.1 N07/N22 deepen）** | `load_role_action_matrix` / `role_action_allowed` / suite/gate + Facade；`check_entity_acl` 接线 | ✅ | 配置驱动任意角色×动作；未知角色拒绝；certified 恒 false。证据 `phase2-role-action-matrix-evidence.md`。**未宣称** 部署 RBAC 真源 / Wiki·KB 全入口 / N07/N22 certified。生成物适用：已接线 | 本批 |
| **ObjectSet 嵌套 filter（v4.3.1 N07/N22 deepen）** | `match_filter_expr` / `run_object_set_filter_suite` / `evaluate_object_set_filter_gate` + Facade | ✅ | `$and`/`$or`/`$not` + `$eq`/`$ne`/`$in`/`$exists`；深度上限 4；certified 恒 false。证据 `phase2-objectset-filter-evidence.md`。**未宣称** Wiki/KB 全入口 ACL / N07/N22 certified。生成物适用：已接线 | 本批 |
| **ObjectSet `$where`/`$expr` residual（v4.3.1 N07/N22）** | `match_filter_expr` + `_eval_bounded_expr` + suite/gate | ✅ | `$where`→`where_unavailable`（禁 JS）；`$expr` 有界二元比较；freeze 仍 true。证据 `phase2-objectset-where-expr-residual-evidence.md`。**产品面第一刀**：`evaluate_object_set_where_expr_product`（默认可用；`objectset_where_expr_product_surface=true`；证据 `phase2-objectset-where-expr-product-evidence.md`）。**未宣称** 完整表达式语言 / N07/N22 certified。生成物适用：已接线 | 本批 |
| **ObjectSet `$where`/`$expr` 产品面第一刀（N07/N22）** | `evaluate_object_set_where_expr_product` + `/object-sets/product*` + `ObjectSetWhereExprPanel` | ✅ | 默认可用有界 `$expr` 结构化回执；`$where` 仍 unavailable；`objectset_where_expr_product_surface=true`；certified/`where_js_eval` 恒 false；freeze 仍 true。证据 `phase2-objectset-where-expr-product-evidence.md`。**未宣称** JS `$where` / 完整表达式语言 / certified。生成物适用：已接线（管理端） | 本批 |
| **跨租户 Wiki/KB（v4.3.1 N09 K2）** | 同上套件增 `kb_retrieve_no_leak` / `wiki_retrieve_no_leak` | ✅ | KB per-tenant sqlite 路径 + Wiki retriever/query tenant mismatch 硬门；八探针；certified 恒 false。证据 `phase2-cross-tenant-wiki-kb-evidence.md`。**未宣称** GraphRAG/Wiki collection ACL / N09 certified。生成物适用：已接线（经 Facade） | 本批 |
| **跨租户 GraphRAG（v4.3.1 N09 K3）** | `GraphRAGRetriever.retrieve/_vector_search(tenant_id=)` + 套件 `graphrag_no_leak` | ✅ | 显式 tenant 只查该租户 KB，禁 default/wiki 回退；九探针；certified 恒 false。证据 `phase2-cross-tenant-graphrag-evidence.md`。**未宣称** GraphIndex 租户/调用方全量透传 / N09 certified。生成物适用：已接线（经 Facade 套件） | 本批 |
| **跨租户 GraphRAG caller 透传（v4.3.1 N09 K4）** | `sys_crag_retrieve` / `locate_via_ontology_async` / `governance_locate_view` / HTTP locate → `retrieve(tenant_id=)` + 套件 `graphrag_caller_passthrough` | ✅ | CRAG/治理入口透传租户到 GraphRAG 向量层；十探针；certified 恒 false。证据 `phase2-cross-tenant-graphrag-caller-evidence.md`。**未宣称** GraphIndex 图节点租户 / N09 certified。生成物适用：已接线（经 Facade） | 本批 |
| **跨租户 GraphIndex 图层（v4.3.1 N09 K5）** | `GraphRAGRetriever._find_node/_extract_subgraph/_extract_query_entities(tenant_id=)` → `GraphIndex.load(..., tenant_id=)` + 套件 `graphindex_no_leak` | ✅ | 图层按租户分库加载；十一探针；certified 恒 false。证据 `phase2-cross-tenant-graphindex-evidence.md`。**未宣称** 全写入路径强制 tenant / N09 certified。生成物适用：已接线（经 Facade 套件） | 本批 |
| **跨租户图写入强制（v4.3.1 N09 K6）** | `write_extraction_to_graph_index(..., tenant_id=)` 必填 + confirm 透传 + 套件 `graph_write_tenant` | ✅ | 空 tenant → `tenant_id_required`；写入落到租户分库；十二探针；certified 恒 false。证据 `phase2-cross-tenant-graph-write-evidence.md`。**未宣称** publish/snapshot/跨域写边全量 / N09 certified。生成物适用：已接线（confirm） | 本批 |
| **跨租户跨域写边/snapshot（v4.3.1 N09 K7）** | `CrossDomainResolver.resolve(tenant_id=)` 必填 + publish/list/rollback snapshot 透传 + `k_wave_arbit` 透传 + 套件 `cross_domain_resolve_tenant` | ✅ | 空 tenant → resolve 拒绝；边/快照按租户分库；十三探针；certified 恒 false。证据 `phase2-cross-tenant-cross-domain-snapshot-evidence.md`。**未宣称** ontology_editor HTTP JWT 强制 / N09 certified。生成物适用：已接线（经 Facade） | 本批 |
| **跨租户 ontology_editor HTTP（v4.3.1 N09 K8）** | `resolve_request_tenant` + `publish`/`list_rule_versions` 注入 → Facade `tenant_id=` | ✅ | 经 `_resolve_identity`（禁裸 header spoof）；证据 `phase2-cross-tenant-ontology-editor-http-evidence.md`。**未宣称** 全 CRUD / N09 certified。生成物适用：已接线（HTTP） | 本批 |
| **跨租户 ontology_editor class/rollback（v4.3.1 N09 K9）** | rollback HTTP + upsert/delete class → Facade `tenant_id=` + `_invalidate_domain_caches(..., tenant_id=)` | ✅ | 按租户清 GraphIndex 缓存；证据 `phase2-cross-tenant-ontology-editor-crud-evidence.md`。**未宣称** view/monitor 旁路 / N09 certified。生成物适用：已接线（HTTP） | 本批 |
| **跨租户 ontology_editor view/meta（v4.3.1 N09 K10）** | view upsert/delete + domain meta → Facade `tenant_id=` + `_invalidate_domain_caches(..., tenant_id=)` | ✅ | 证据 `phase2-cross-tenant-ontology-editor-side-crud-evidence.md`。**未宣称** process_monitor 物理 tenant / N09 certified。生成物适用：已接线（HTTP） | 本批 |
| **跨租户 process_monitor / state_changes（v4.3.1 N09 K11）** | `state_changes.tenant_id` 物理列 + `record_transition`/`process_monitor` 过滤 + monitor HTTP `resolve_request_tenant` | ✅ | 监控库对齐 state_history；证据 `phase2-cross-tenant-process-monitor-evidence.md`。**未宣称** process_instances / engine 写路径强制 / N09 certified。生成物适用：已接线（HTTP） | 本批 |
| **跨租户 process_instances / OntologyEngine（v4.3.1 N09 K12）** | `process_instances.tenant_id` + orchestrator 过滤 + engine/`record_transition` tenant + process HTTP 透传 | ✅ | 证据 `phase2-cross-tenant-process-instances-evidence.md`。**未宣称** auto_pipeline 强制非 default / N09 certified。生成物适用：已接线（HTTP） | 本批 |
| **跨租户 auto_ontology_pipeline（v4.3.1 N09 K13）** | ingest/watch `tenant_id` → `auto_ontology_pipeline_for_doc` → `load_engine`/`process_chunks` | ✅ | 证据 `phase2-cross-tenant-auto-ontology-pipeline-evidence.md`。**未宣称** staleness 多租户 KB 路径 / N09 certified。生成物适用：已接线（ingest） | 本批 |
| **跨租户 staleness/diagnostics（v4.3.1 N09 K14）** | `kb_sqlite_path_for_tenant` + `StalenessMonitor(tenant_id=)` + drift HTTP `tenant_id` | ✅ | 证据 `phase2-cross-tenant-staleness-diagnostics-evidence.md`。**未宣称** cron 全租户枚举 / N09 certified。生成物适用：已接线（diagnostics） | 本批 |
| **跨租户 staleness cron/health（v4.3.1 N09 K15）** | `list_kb_tenant_ids` + `aggregate_stale_summary` + `auto_rebuild_stale_tenants` → governance cron / system_health | ✅ | 证据 `phase2-cross-tenant-staleness-cron-evidence.md`。**未宣称** N09 certified（garden/file/self_heal 见 K16）。生成物适用：已接线（cron） | 本批 |
| **跨租户 staleness garden/file/self_heal（v4.3.1 N09 K16）** | AutoGarden/`sys_file_write`/SelfHeal `stale_mark` → `list_kb_tenant_ids` / `StalenessMonitor(tenant_id=)` | ✅ | 证据 `phase2-cross-tenant-staleness-garden-file-heal-evidence.md`。**未宣称** metric 旁路 / N09 certified（diagnostics 身份绑定见 K17）。生成物适用：已接线（garden/file/heal） | 本批 |
| **跨租户 diagnostics drift 身份绑定（v4.3.1 N09 K17）** | `drift-status`/`drift-rebuild` → `actor_from_http`（禁 query tenant 旁路） | ✅ | 证据 `phase2-cross-tenant-diagnostics-drift-identity-evidence.md`。**未宣称** N09 certified（metric/scoring CRUD 见 K18）。生成物适用：已接线（diagnostics） | 本批 |
| **跨租户 metric/scoring CRUD（v4.3.1 N09 K18）** | metric/scoring/scenario/governance → `resolve_request_tenant`；`compute`/`evaluate` 按租户 GraphIndex/state_changes | ✅ | 证据 `phase2-cross-tenant-metric-scoring-crud-evidence.md`。**未宣称** N09 certified（governance/maturity 见 K19）。生成物适用：已接线（ontology_editor） | 本批 |
| **跨租户 governance/maturity（v4.3.1 N09 K19）** | `run_cycle`/`refresh_domain_maturity`/`compute_domain_maturity` → `GraphIndex.load(..., tenant_id=)` | ✅ | 证据 `phase2-cross-tenant-governance-maturity-evidence.md`。**未宣称** N09 certified（ontology quality 见 K20）。生成物适用：已接线（governance） | 本批 |
| **跨租户 ontology quality（v4.3.1 N09 K20）** | completeness/audit/validator + diagnostics ontology-audit → `GraphIndex.load(..., tenant_id=)` / `actor_from_http` | ✅ | 证据 `phase2-cross-tenant-ontology-quality-evidence.md`。**未宣称** N09 certified（context_bus/health 见 K21）。生成物适用：已接线（diagnostics） | 本批 |
| **跨租户 context_bus/system_health（v4.3.1 N09 K21）** | `_resolve_graph_tenant` + health `list_kb_tenant_ids` → `GraphIndex.load`/`audit_all_domains` | ✅ | 证据 `phase2-cross-tenant-context-bus-health-evidence.md`。**未宣称** N09 certified（evolver/SECI 见 K22）。生成物适用：已接线（context/health） | 本批 |
| **跨租户 evolver/SECI/retrieval（v4.3.1 N09 K22）** | SystemEvolver/SECIEngine/orchestrated_retrieval/path_planner/candidate_pool → `GraphIndex.load(..., tenant_id=)` / `_resolve_graph_tenant` | ✅ | 证据 `phase2-cross-tenant-evolver-seci-retrieval-evidence.md`。**未宣称** N09 certified（diagnostician 见 K23）。生成物适用：已接线（evolver/SECI/retrieval） | 本批 |
| **跨租户 diagnostician/convergence/case/recon（v4.3.1 N09 K23）** | SystemDiagnostician/ConvergenceEngine/OntologyCaseStore/ReconSubgraph.merge_to → `GraphIndex.load(..., tenant_id=)` / `_resolve_graph_tenant` | ✅ | 证据 `phase2-cross-tenant-diagnostician-convergence-evidence.md`。**未宣称** N09 certified（wiki/syscalls 见 K24）。生成物适用：已接线（diagnose/converge/case/recon） | 本批 |
| **跨租户 wiki/graph syscall（v4.3.1 N09 K24）** | aiPlat-core/core/api/routers/wiki.py GraphIndex + `sys_graph_neighbors` / `sys_graph_validate` → `tenant_id` / `_resolve_graph_tenant` | ✅ | 证据 `phase2-cross-tenant-wiki-graph-syscall-evidence.md`。**未宣称** N09 certified（wiki_ontology_engine 见 K25）。生成物适用：已接线（wiki/graph syscall） | 本批 |
| **跨租户 wiki_ontology_engine（v4.3.1 N09 K25）** | wiki_ontology_engine `_graph_tenant` → 10× `GraphIndex.load(..., tenant_id=)` | ✅ | 证据 `phase2-cross-tenant-wiki-ontology-engine-evidence.md`。**未宣称** N09 certified（ontology_engine 见 K26）。生成物适用：已接线（wiki ontology engine） | 本批 |
| **跨租户 ontology_engine（v4.3.1 N09 K26）** | OntologyEngine/`get_graph` 租户缓存键 + shard/cleanup/gap/action/business bridge → `tenant_id` / `_resolve_graph_tenant` | ✅ | 证据 `phase2-cross-tenant-ontology-engine-evidence.md`。**未宣称** N09 certified（builtin_handlers 见 K27）。生成物适用：已接线（ontology engine） | 本批 |
| **跨租户 builtin_handlers（v4.3.1 N09 K27）** | builtin_handlers `_graph_tenant(params)` → 11× `GraphIndex.load(..., tenant_id=)` | ✅ | 证据 `phase2-cross-tenant-builtin-handlers-evidence.md`。**未宣称** N09 certified（FDE service 见 K28）。生成物适用：已接线（action handlers） | 本批 |
| **跨租户 FDE service（v4.3.1 N09 K28）** | k_wave_reason/abox/pillars/rapid_insight/governance/clarify → `_resolve_graph_tenant` / `_ri_graph_tenant` | ✅ | 证据 `phase2-cross-tenant-fde-service-evidence.md`。**未宣称** N09 certified（facade/system/infra 见 K29）。生成物适用：已接线（FDE service） | 本批 |
| **跨租户 facade/system/eval/infra（v4.3.1 N09 K29）** | CoreFacade 残余 + system/wiki_ontology_domains/diagnostics + constraint_validator + dynamic_mapper/rule_validator/semantic_gate → `tenant_id` / `_resolve_graph_tenant` | ✅ | 证据 `phase2-cross-tenant-facade-system-infra-evidence.md`。**未宣称** N09 certified（skills/pipeline 见 K30）。生成物适用：已接线（facade/system/infra） | 本批 |
| **跨租户 skills/pipeline/router（v4.3.1 N09 K30）** | skills/registry + org_kpi + pipeline_engine + execution router → `_skills_graph_tenant` / `_resolve_graph_tenant` | ✅ | 证据 `phase2-cross-tenant-skills-pipeline-router-evidence.md`。**未宣称** N09 certified（platform FDE API 见 K31）。生成物适用：已接线（skills/pipeline/router） | 本批 |
| **跨租户 platform FDE API wave1（v4.3.1 N09 K31）** | `fde_graph_tenant` + CoreFacade `resolve_graph_tenant` + action/ask/delivery/dashboard/trends/sessions_compare/governance/rapid_insight → `GraphIndex.load(..., tenant_id=)` | ✅ | 证据 `phase2-cross-tenant-platform-fde-api-evidence.md`。**未宣称** N09 certified（wave2 见 K32）。生成物适用：已接线（platform FDE API wave1） | 本批 |
| **跨租户 platform FDE API wave2（v4.3.1 N09 K32）** | aiPlat-platform/apps/fde/api/fde.py/sessions_v2/diagnostics_v2/bootstrap/validate/manuals → `fde_graph_tenant` | ✅ | 证据 `phase2-cross-tenant-platform-fde-api-wave2-evidence.md`。**未宣称** N09 certified（handlers/scripts 见 K33；ctor 见 K34）。生成物适用：已接线（platform FDE API wave2） | 本批 |
| **跨租户 handlers/scripts（v4.3.1 N09 K33）** | custom_handlers + quick_seed `--tenant` / scaffold 模板 → `tenant_id` / `resolve_graph_tenant` | ✅ | 证据 `phase2-cross-tenant-handlers-scripts-evidence.md`。**未宣称** 域名硬编码消除 / N09 certified。生成物适用：已接线（handlers/scripts） | 本批 |
| **跨租户 GraphIndex 直构/branch（v4.3.1 N09 K34）** | ontology_branch DB 前缀 + okf/importer/recon/retrieval/validator/wiki/hallucination/doc_quality ctor + FDE API 透传 | ✅ | 证据 `phase2-cross-tenant-graphindex-ctor-evidence.md`。**未宣称** N09 certified；scripts ctor 见 K35。生成物适用：已接线（GraphIndex ctor/branch） | 本批 |
| **跨租户 scripts GraphIndex 直构（v4.3.1 N09 K35）** | benchmark/seed/scaffold → `--tenant` / `_script_graph_tenant` | ✅ | 证据 `phase2-cross-tenant-scripts-ctor-evidence.md`。**未宣称** N09 certified。生成物适用：已接线（scripts ctor） | 本批 |
| **跨租户 branch registry（v4.3.1 N09 K36）** | `aiPlat-core/core/apps/evaluation/ontology_branch.py` registry key=`tenant::domain::branch`（default 兼容 legacy）+ FDE list 透传 | ✅ | 证据 `phase2-cross-tenant-branch-registry-evidence.md`。**未宣称** N09 certified；YAML 路径见 K37。生成物适用：已接线（branch registry） | 本批 |
| **跨租户 branch YAML（v4.3.1 N09 K37）** | `_branch_yaml_path` / fork·merge 写租户前缀 YAML（可读共享引导） | ✅ | 证据 `phase2-cross-tenant-branch-yaml-evidence.md`。**未宣称** N09 certified。生成物适用：已接线（branch YAML） | 本批 |
| **跨租户 FDE tracking domain（v4.3.1 N09 K38）** | platform FDE API `fde_graph_domain()` → CoreFacade `get_domain_router().tracking_domain()` | ✅ | 证据 `phase2-cross-tenant-fde-tracking-domain-evidence.md`。**未宣称** 全域域名硬编码清零 / N09 certified。生成物适用：已接线（FDE tracking domain） | 本批 |
| **跨租户 FDE terms/atom/kb domain（v4.3.1 N09 K39）** | `DomainRouter.terms_domain/knowledge_atom_domain/default_kb_domain` + `fde_terms_domain`/`fde_atom_domain`/`fde_kb_domain` | ✅ | 证据 `phase2-cross-tenant-fde-terms-atom-domain-evidence.md`。**未宣称** N09 certified；harness 见 K40。生成物适用：已接线（FDE terms/atom/kb） | 本批 |
| **跨租户 harness atom/kb/terms domain（v4.3.1 N09 K40）** | SECI/convergence/diagnostician/evolver/context_bus/pipeline/wiki/skills → DomainRouter helpers | ✅ | 证据 `phase2-cross-tenant-harness-atom-domain-evidence.md`。**未宣称** N09 certified；`bell-competition` 见 K41。生成物适用：已接线（harness atom/kb/terms） | 本批 |
| **跨租户 competition domain（v4.3.1 N09 K41）** | `DomainRouter.competition_domain` + rapid_insight GraphIndex / icebreaker | ✅ | 证据 `phase2-cross-tenant-competition-domain-evidence.md`。**未宣称** N09 certified；生产 `GraphIndex.load("…")` 字面量清零。生成物适用：已接线（rapid_insight competition） | 本批 |
| **跨租户 GraphIndex ctor domain（v4.3.1 N09 K42）** | `DomainRouter.default_graph_domain` + hallucination/doc_quality/retrieval ctor | ✅ | 证据 `phase2-cross-tenant-graphindex-ctor-domain-evidence.md`。**未宣称** N09 certified；生产 `GraphIndex("…")` 域字面量清零。生成物适用：已接线（ctor domain SSOT） | 本批 |
| **跨租户 KB/tracking domain fallbacks（v4.3.1 N09 K43）** | wiki_ontology_engine `_req_domain_id` + facade/pipeline/agents/action_routes/retrieval → DomainRouter helpers | ✅ | 证据 `phase2-cross-tenant-kb-domain-fallbacks-evidence.md`。**未宣称** N09 certified；签名默认见 K44。生成物适用：已接线（KB/tracking fallbacks） | 本批 |
| **跨租户 KB domain 签名默认（v4.3.1 N09 K44）** | `domain_id: str = DomainRouter.PLATFORM_KB_DOMAIN` + FDE ask/export | ✅ | 证据 `phase2-cross-tenant-kb-domain-defaults-evidence.md`。**未宣称** N09 certified；`default` 签名默认见 K45。生成物适用：已接线（KB signature defaults） | 本批 |
| **跨租户 default graph domain 签名默认（v4.3.1 N09 K45）** | `domain_id: str = DomainRouter.PLATFORM_DEFAULT_GRAPH_DOMAIN` | ✅ | 证据 `phase2-cross-tenant-default-graph-domain-defaults-evidence.md`。**未宣称** N09 certified；`it-ops`/`data-gov` 见 K46。生成物适用：已接线（default-graph signature defaults） | 本批 |
| **跨租户 it-ops/data-gov domain 签名默认（v4.3.1 N09 K46）** | `PLATFORM_IT_OPS_DOMAIN` / `PLATFORM_DATA_GOV_DOMAIN` + helpers | ✅ | 证据 `phase2-cross-tenant-it-ops-domain-defaults-evidence.md`。**未宣称** N09 certified；`aiplat-system` 见 K47。生成物适用：已接线（org/gov signature defaults） | 本批 |
| **跨租户 aiplat-system domain 签名默认（v4.3.1 N09 K47）** | `DomainRouter.PLATFORM_SYSTEM_DOMAIN` + `system_domain()` | ✅ | 证据 `phase2-cross-tenant-system-domain-defaults-evidence.md`。**未宣称** N09 certified；icebreaker 见 K48；tenant_id 仍开放。生成物适用：已接线（system signature defaults） | 本批 |
| **跨租户 icebreaker 业务域键配置外置（v4.3.1 N09 K48）** | `workspace_seeds/fde/icebreaker_questions.yaml` + `_load_icebreaker_map` | ✅ | 证据 `phase2-cross-tenant-icebreaker-config-evidence.md`。**未宣称** N09 certified；tenant SSOT 见 K49。生成物适用：已接线（FDE icebreaker config） | 本批 |
| **跨租户 default tenant SSOT（v4.3.1 N09 K49）** | `DomainRouter.PLATFORM_DEFAULT_TENANT` + `default_tenant()`（knowledge 层） | ✅ | 证据 `phase2-cross-tenant-default-tenant-ssot-evidence.md`。**未宣称** N09 certified；外层签名默认见 K50。生成物适用：已接线（knowledge tenant SSOT） | 本批 |
| **跨租户 default tenant 外层签名默认（v4.3.1 N09 K50）** | facade/syscalls/memory/ontology_engine/platform → `default_tenant()` | ✅ | 证据 `phase2-cross-tenant-default-tenant-outer-evidence.md`。**未宣称** N09 certified；SQL 字面量见 K51。生成物适用：已接线（outer tenant signature defaults） | 本批 |
| **跨租户 default tenant SQL/赋值字面量（v4.3.1 N09 K51）** | wiki/process/state DDL+UPDATE + assignment → `default_tenant()` | ✅ | 证据 `phase2-cross-tenant-default-tenant-sql-literals-evidence.md`。**未宣称** N09 certified；collection/profile 见 K52。生成物适用：已接线（tenant SQL SSOT） | 本批 |
| **跨租户 default collection/profile SSOT（v4.3.1 N09 K52）** | `PLATFORM_DEFAULT_COLLECTION` / `PLATFORM_DEFAULT_PROFILE` + helpers | ✅ | 证据 `phase2-cross-tenant-default-collection-ssot-evidence.md`。**未宣称** N09 certified；session 见 K53。生成物适用：已接线（collection/profile SSOT） | 本批 |
| **跨租户 default session SSOT（v4.3.1 N09 K53）** | `DomainRouter.PLATFORM_DEFAULT_SESSION` + `default_session()` | ✅ | 证据 `phase2-cross-tenant-default-session-ssot-evidence.md`。**未宣称** N09 certified；运行时 tenant 回退见 K54。生成物适用：已接线（session SSOT） | 本批 |
| **跨租户 default tenant 运行时回退（v4.3.1 N09 K54）** | memory/retrieval/pipeline/agents → `default_tenant()` | ✅ | 证据 `phase2-cross-tenant-default-tenant-runtime-fallbacks-evidence.md`。**未宣称** N09 certified；facade/diagnostics 见 K55。生成物适用：已接线（runtime tenant fallback SSOT） | 本批 |
| **跨租户 facade/diagnostics tenant 运行时回退（v4.3.1 N09 K55）** | `core_facade` + `diagnostics` → `default_tenant()` | ✅ | 证据 `phase2-cross-tenant-facade-tenant-runtime-fallbacks-evidence.md`。**未宣称** N09 certified；platform routes 见 K56。生成物适用：已接线（facade tenant fallback SSOT） | 本批 |
| **跨租户 platform tenant 运行时回退（v4.3.1 N09 K56）** | routes/kb/delivery → `default_tenant()` | ✅ | 证据 `phase2-cross-tenant-platform-tenant-runtime-fallbacks-evidence.md`。**未宣称** N09 certified；apps/ontology 见 K57。生成物适用：已接线（platform tenant fallback SSOT） | 本批 |
| **跨租户 apps/ontology tenant 运行时回退（v4.3.1 N09 K57）** | ontology_branch/state_history + org/value/fde/prompt → `default_tenant()` | ✅ | 证据 `phase2-cross-tenant-apps-ontology-tenant-runtime-fallbacks-evidence.md`。**未宣称** N09 certified；loop/agent 见 K58。生成物适用：已接线（apps/ontology tenant fallback SSOT） | 本批 |
| **跨租户 loop/agent tenant+session 运行时回退（v4.3.1 N09 K58）** | `_facade` / operator / integration agent → `default_tenant()`/`default_session()` | ✅ | 证据 `phase2-cross-tenant-loop-agent-tenant-runtime-fallbacks-evidence.md`。**未宣称** N09 certified；session 门禁/checkpoint 见 K59。生成物适用：已接线（loop/agent fallback SSOT） | 本批 |
| **跨租户 session 运行时回退加深（v4.3.1 N09 K59）** | facade/gates/checkpoint/routes → `default_session()` | ✅ | 证据 `phase2-cross-tenant-session-runtime-fallbacks-evidence.md`。**未宣称** N09 certified；agents/jobs/pipeline 见 K60。生成物适用：已接线（session runtime fallback SSOT） | 本批 |
| **跨租户 agents/pipeline session 运行时回退（v4.3.1 N09 K60）** | agents/jobs/plugins/pipeline/tool/skill → `default_session()` | ✅ | 证据 `phase2-cross-tenant-agents-pipeline-session-fallbacks-evidence.md`。**未宣称** N09 certified；integration/server/memory 见 K61。生成物适用：已接线（agents/pipeline session SSOT） | 本批 |
| **跨租户 integration/memory session 运行时回退（v4.3.1 N09 K61）** | integration/server/memory/approvals/gateway → `default_session()` | ✅ | 证据 `phase2-cross-tenant-integration-memory-session-fallbacks-evidence.md`。**未宣称** N09 certified；collection/namespace 见 K62。生成物适用：已接线（integration/memory session SSOT） | 本批 |
| **跨租户 collection/namespace 运行时回退（v4.3.1 N09 K62）** | facade/kb/wiki/routes + MemoryManager → `default_collection()`/`default_session()` | ✅ | 证据 `phase2-cross-tenant-collection-namespace-fallbacks-evidence.md`。**未宣称** N09 certified；domain 见 K63。生成物适用：已接线（collection/namespace SSOT） | 本批 |
| **跨租户 domain_id 运行时回退（v4.3.1 N09 K63）** | FDE/extraction/ontology/agents/diagnostics/wiki/CRAG → `default_graph_domain()`（classmethod） | ✅ | 证据 `phase2-cross-tenant-domain-runtime-fallbacks-evidence.md`。**未宣称** N09 certified；view_name 见 K64。生成物适用：已接线（domain runtime fallback SSOT） | 本批 |
| **跨租户 view_name 运行时回退（v4.3.1 N09 K64）** | CrossDomainResolver + K-wave arbit → `default_view_name()` | ✅ | 证据 `phase2-cross-tenant-view-runtime-fallbacks-evidence.md`。**未宣称** N09 certified；workspace 见 K65。生成物适用：已接线（view_name runtime fallback SSOT） | 本批 |
| **跨租户 workspace_id 运行时回退（v4.3.1 N09 K65）** | named_workspace + eval external targets → `default_workspace_id()` | ✅ | 证据 `phase2-cross-tenant-workspace-runtime-fallbacks-evidence.md`。**未宣称** N09 certified；profile/tenant-env 见 K66。生成物适用：已接线（workspace runtime fallback SSOT） | 本批 |
| **跨租户 profile + AIPLAT_DEFAULT_TENANT 运行时回退（v4.3.1 N09 K66）** | ProfileConfig/kanban/cron/inference/diagnostics/judge + tenants manager → `default_profile()`/`default_tenant()` | ✅ | 证据 `phase2-cross-tenant-profile-tenant-env-fallbacks-evidence.md`。**未宣称** N09 certified；Query/Form 签名见 K67。生成物适用：已接线（profile/tenant-env fallback SSOT） | 本批 |
| **跨租户 Query/Form/签名默认参数（v4.3.1 N09 K67）** | workbench/FDE/wiki/server/org/value + MemoryManager namespace → `default_*()` | ✅ | 证据 `phase2-cross-tenant-query-form-signature-defaults-evidence.md`。**未宣称** N09 certified；builder module_id 见 K68。生成物适用：已接线（HTTP signature default SSOT） | 本批 |
| **跨租户 builder module_id 默认（v4.3.1 N09 K68）** | builder L2–L5 / project_service / schema_migration → `default_module_id()` | ✅ | 证据 `phase2-cross-tenant-builder-module-defaults-evidence.md`。**未宣称** N09 certified；misc label 见 K69。生成物适用：已接线（builder module SSOT） | 本批 |
| **跨租户杂项 label 默认（v4.3.1 N09 K69）** | gateway channel / agent_type / benchmark / output_style → `default_label()` | ✅ | 证据 `phase2-cross-tenant-misc-label-defaults-evidence.md`。**未宣称** N09 certified；漏网清扫见 K70；`purpose="default"`（选模）刻意保留。生成物适用：已接线（misc label SSOT） | 本批 |
| **跨租户运行时 default 漏网清扫（v4.3.1 N09 K70）** | wiki_* collection / builder module_id / gateway channel / tenant·domain 回退 → 既有 `default_*()` | ✅ | 证据 `phase2-cross-tenant-runtime-default-mop-evidence.md`。**未宣称** N09 certified；`purpose="default"` 刻意保留。生成物适用：已接线（runtime default mop SSOT） | 本批 |
| **跨租户 TripleStore 读路径（v4.3.1 N09 SECURITY V2）** | `triple_store.tenant_id` 列 + `get_downstream/upstream/stats(..., tenant_id=)` + URN syscall/HTTP 透传 | ✅ | 显式 tenant 只见本租户+共享 `''`；空 tenant 兼容全量。证据 `phase2-cross-tenant-triplestore-evidence.md`。**未宣称** 空 tenant 强制拒绝 / platform 旁路强制 / N09 certified。生成物适用：已接线（ontology syscall/HTTP） | 本批 |
| **试点认证就绪包（v4.3.1 E4）** | `build_pilot_cert_readiness_pack` / `evaluate_pilot_cert_readiness_gate` + Facade 同名 | ✅ | 汇总 N01/N06/N09 门槛+catalog 证据；`pilot_certified`/`certified` 恒 false。证据 `phase2-pilot-cert-readiness-evidence.md`。**未宣称** 试点/Core 认证。生成物适用：已接线（经 Facade） | 本批 |
| **Core 可认证路径（v4.3.1 Phase S/C/H）** | `evaluate_core_ready_gate` / `evaluate_pilot_core_certification` + Facade + FDE `/conformance-pack/core-ready` `/pilot-core-cert` | ✅ | 附录 N Core 12 项 + `core_ready`；非作者批准（朱鸿林）→ `pilot_certified`；N09 探针冻结。证据 `phase2-core-cert-path-evidence.md` + `pilot-core-approval-record.approved.json`。**未宣称** 24/24。生成物适用：已接线（HTTP） | 本批 |
| **Extended 可认证路径（v4.3.1 Phase E）** | `evaluate_extended_ready_gate` / `evaluate_pilot_extended_certification` + Facade + FDE `/extended-ready` `/pilot-extended-cert` | ✅ | 附录 N.3 六项 + `extended_ready`；非作者批准（朱莹）→ `pilot_extended_certified`。证据 `phase2-extended-cert-path-evidence.md` + `pilot-extended-approval-record.approved.json`。**未宣称** 全量 certified。生成物适用：已接线（HTTP） | 本批 |
| **Operational 可认证路径（v4.3.1 Phase O）** | `evaluate_operational_ready_gate` / `evaluate_pilot_operational_certification` + Facade + FDE `/operational-ready` `/pilot-operational-cert` | ✅ | 附录 N.4 六项 + `operational_ready`；非作者批准（朱莹）→ `pilot_operational_certified`。证据 `phase2-operational-cert-path-evidence.md` + `pilot-operational-approval-record.approved.json`。**未宣称** 全量 certified / 24/24。生成物适用：已接线（HTTP） | 本批 |
| **全量可认证路径（v4.3.1 Phase F）** | `evaluate_full_ready_gate` / `evaluate_full_certification` + Facade + FDE `/full-ready` `/full-cert` | ✅ | 附录 N.6：24 exists + 三级徽章 + 独立全量批准（朱向群，conditional）→ `certified` / `n24_full_conformance`。证据 `phase2-full-cert-path-evidence.md` + `pilot-full-approval-record.approved.json`。**未宣称** 准确率 / 生产 SLO 遥测。生成物适用：已接线（HTTP） | 本批 |
| **认证槽位 SLO/例外 ADR（v4.3.1 F1）** | catalog `certification_slots.slo` / `exception_adr` → `reports/products/knowledge-system/v4.3.1/phase2-slo-target-evidence.md` / `phase2-exception-adr.md` | ✅ | 目标登记+partial 例外集中包；结构门不再发 explicit-missing warning；`certified` 恒 false。**未宣称** 生产遥测达标 / Core 认证。生成物适用：不适用（平台横切证据槽位） | 本批 |
| **统一 Query Gateway（v4.3.1 N06 deepen）** | `unified_query_gateway`（harness fact_ledger）+ F.1 信封/gate（`apps/evaluation/fact_ledger_gateway_gates.py`）+ Facade | ✅ | fact+object_set+wiki+index+materials_chat+graphrag → F.1；Materials/GraphRAG 挂 `gateway_f1`；certified 恒 false。F2-173 信封/契约门已剥。证据 `phase2-unified-query-gateway-evidence.md`。**`n06_query_gateway_freeze` 停止默认 deepen**。**未宣称** 全部其它应用入口 / N06 certified。生成物适用：已接线（经 Facade） | 本批 |
| **Confidence 校准流水线（v4.3.1 N13 deepen）** | `apply_calibration_ceiling` / `run_calibration_pipeline_suite` / `evaluate_calibration_pipeline_gate` + fact gateway 封顶 + Facade | ✅ | 查询路径按校准天花板封顶；未达标/缺失 → ≤medium；suite/gate certified 恒 false。证据 `phase2-calibration-pipeline-evidence.md`。**`n13_calibration_freeze` 停止默认 deepen**；证据 `phase2-remaining-adr-freeze-evidence.md`。**显式 residual**：opt-in `compute_ece_from_samples`（默认/失败 → `ece_training_unavailable`；证据 `phase2-n13-ece-train-residual-evidence.md`）。**产品面第一刀**：`compute_ece_from_samples_product`（默认可用；`ece_train_product_surface=true`；证据 `phase2-n13-ece-train-product-evidence.md`）。**未宣称** 准确率达标 / N13 certified。生成物适用：已接线（经 Facade） | 本批 |
| **样本 ECE 训练 residual（N13）** | `compute_ece_from_samples` + Facade/HTTP `ece-train` | ✅ | 有界 ECE/Brier/high_precision；`AIPLAT_KNOWLEDGE_ECE_TRAIN=1` 实网；suite `ece_train_opt_in`/`ece_train_unavailable`；freeze 仍 true；accuracy/certified 恒 false。生成物适用：已接线（经 Facade） | 本批 |
| **样本 ECE 训练产品面第一刀（N13）** | `compute_ece_from_samples_product` + `/confidence-calibrations/product*` + `EceTrainPanel` | ✅ | 默认可用（无 residual env）；仍仅离线标注样本；`ece_train_product_surface=true`；accuracy_claim/certified 恒 false；freeze 仍 true。证据 `phase2-n13-ece-train-product-evidence.md`。**未宣称** 准确率达标 / N13 certified。生成物适用：已接线（管理端） | 本批 |
| **Claim 证据硬门+冲突+状态写（v4.3.1 N03 F2+write）** | `put_claim` / `record_claim_conflict` / `transition_claim_status`→`put_claim` / suite/gate + Facade 同名 + `POST …/claims/{id}/status-transition` | ✅ | published 无证据拒；同键冲突；状态写路径（合法边+审计+持久化）；certified 恒 false。证据 `phase2-claim-status-write-evidence.md`。**`n03_claim_freeze` 停止默认 deepen**；证据 `phase2-remaining-adr-freeze-evidence.md`。**未宣称** 全量 Claim 生命周期产品 / N03 certified。生成物适用：已接线（经 Facade/HTTP） | 本批 |
| **Fact→Graph 投影 + Action L1（v4.3.1 Phase 2 G2）** | `aiPlat-core/core/apps/evaluation/fact_projector.py` + `action_registry` Step 3.25 + `POST …/extractions/facts/rebuild` | ✅ | `project_facts_to_graph`（`exact_replay_from_facts`）；`required_permissions` 缺省 → `policy_denied`；试点合同 `lock_service_accept_order.yaml`。证据 `phase2-g2-evidence.md`。**未宣称** Wiki 只读/ObjectSet/N24 | 已合入 |
| **重建条件三分类（v4.3.1 N05 partial）** | `classify_rebuild` / `validate_rebuild_receipt` + Facade `validate_fact_rebuild_receipt` | ✅ | `rebuild_mode∈{exact,semantic,non}` + `rebuild_reason`；禁不可重建标 exact；certified 恒 false。证据 `phase2-rebuild-taxonomy-evidence.md`。**未宣称** Wiki 全量/N05 certified。生成物适用：已接线（经 Facade） | 本批 |
| **Wiki 有条件重建（v4.3.1 N05 deepen）** | `aiPlat-core/core/apps/evaluation/wiki_rebuild.py` + Facade `fact_ledger_project_to_wiki` + FDE `/wiki-rebuild*` | ✅ | Fact→Wiki 派生页；复用三分类；non 不写；suite/gate certified 恒 false。证据 `phase2-wiki-rebuild-evidence.md`。**`n05_wiki_rebuild_freeze` 停止默认 deepen**；证据 `phase2-remaining-adr-freeze-evidence.md`。**未宣称** wiki_engine/FTS 全量 / N05 certified。生成物适用：已接线 | 本批 |
| **Wiki 重建产品面（v4.3.1 N05 slice-1）** | `project_facts_to_wiki_product` / `rebuild_wiki_fts_product` + Facade + `/wiki-rebuild/product*` + `WikiRebuildPanel` | ✅ | 默认可用条件重建 + 写页后有界 FTS upsert；`wiki_rebuild_product_surface`/`wiki_fts_product_sync=true`；`wiki_engine_fts_full`/certified 恒 false。证据 `phase2-n05-wiki-rebuild-product-evidence.md`。**未宣称** wiki_engine/FTS 全量 / N05 certified。生成物适用：已接线 | 本批 |
| **知识域 Gold 评测（v4.3.1 N10 deepen）** | `aiPlat-core/core/apps/evaluation/knowledge_gold_eval.py` + Facade + FDE `/knowledge-gold*` | ✅ | 域级 Exact-match gold 登记/评测/跨域扫描；accuracy_claim/certified 恒 false。证据 `phase2-knowledge-gold-eval-evidence.md`。**`n10_gold_eval_freeze` 停止默认 deepen**；证据 `phase2-remaining-adr-freeze-evidence.md`。**显式 residual**：opt-in `judge_mode=llm` + `llm_judge_object_equiv`（默认/失败 → `llm_judge_unavailable`；证据 `phase2-n10-llm-judge-residual-evidence.md`）。**未宣称** 准确率达标 / N10 certified。生成物适用：已接线 | 本批 |
| **知识域 Gold LLM judge residual（N10）** | `llm_judge_object_equiv` + `judge_mode=llm` | ✅ | 有界 object 语义等价；注入 judge_fn 或 `AIPLAT_KNOWLEDGE_GOLD_LLM_JUDGE=1` 实网；suite `llm_judge_opt_in`/`llm_judge_unavailable`；freeze 仍 true；accuracy/certified 恒 false。生成物适用：已接线（经 gold pipeline） | 本批 |
| **知识域 Gold LLM judge 产品面第一刀（N10）** | `llm_judge_object_equiv_product` + `/knowledge-gold/product*` + `LlmJudgePanel` | ✅ | 默认可用（无 residual env）；`llm_judge_product_surface=true`；accuracy/certified 恒 false；freeze 仍 true。证据 `phase2-n10-llm-judge-product-evidence.md`。**未宣称** accuracy / certified。生成物适用：已接线（管理端） | 本批 |
| **记录级语义校验（v4.3.1 N17 deepen）** | `aiPlat-core/core/apps/evaluation/record_semantics.py` + Facade + FDE `/record-semantics*` | ✅ | validate/transition/FactLedger scan；suite/gate certified 恒 false；runtime_authority。证据 `phase2-record-semantics-evidence.md`。**`n17_record_semantics_freeze` 停止默认 deepen**；证据 `phase2-remaining-adr-freeze-evidence.md`。**未宣称** reference_policy 替换 / semantic_cases 全量 / N17 certified。生成物适用：已接线 | 本批 |
| **部署侧 RBAC 真源（v4.3.1 N18 deepen）** | `aiPlat-core/core/apps/evaluation/deployed_rbac_policy.py` + Facade + FDE `/deployed-rbac*` | ✅ | env/AIPLAT_HOME 加载；禁 reference_policy 作权威；permission+suite/gate certified 恒 false。证据 `phase2-deployed-rbac-evidence.md`。**`n18_deployed_rbac_freeze` 停止默认 deepen**；证据 `phase2-remaining-adr-freeze-evidence.md`。**未宣称** 召回/聚合/导出全路径 / N18 certified。生成物适用：已接线 | 本批 |
| **Fact/Query 统一审计快照（v4.3.1 N19 deepen）** | `aiPlat-core/core/apps/evaluation/fact_query_audit.py` + Facade + FDE `/fact-query-audit*` | ✅ | 同表 before/after + runtime_authority；`put_fact`/`unified_query_gateway`/`query_facts_gateway`/`query_facts` list/`MaterialsChat`/GraphRAG/Wiki-KB/裸 list/`sys_crag_retrieve`·`kb_qa_retrieve`/`sys_knowledge_retrieve`/`sys_wiki_context`/`wiki_structured_query_api`/`wiki_search_pages_api`/`sys_ontology_context`（域版+URN syscall）/`ontology_routes`/`sys_graph_neighbors`/`sys_graph_query`/裸 `wiki_search_pages`/FDE clarify tenant/wiki_engine.search_pages(opt-in) 热路径 best-effort（`AIPLAT_FACT_QUERY_AUDIT_HOTPATH`；上层关下层防双写）；suite/gate certified 恒 false。证据 `phase2-fact-query-audit-evidence.md` + `phase2-fact-query-wiki-context-hotpath-evidence.md` + `phase2-fact-query-wiki-structured-hotpath-evidence.md` + `phase2-fact-query-ontology-context-hotpath-evidence.md` + `phase2-fact-query-ontology-urn-hotpath-evidence.md` + `phase2-fact-query-wiki-pages-hotpath-evidence.md` + `phase2-fact-query-graph-neighbors-hotpath-evidence.md` + `phase2-fact-query-graph-query-hotpath-evidence.md` + `phase2-fact-query-wiki-search-pages-bare-hotpath-evidence.md` + `phase2-fact-query-fde-clarify-tenant-hotpath-evidence.md` + `phase2-fact-query-wiki-engine-search-pages-hotpath-evidence.md`。**`n19_fact_query_audit_freeze` 停止默认 deepen**；证据 `phase2-remaining-adr-freeze-evidence.md`。**未宣称** 全部旁路强制落盘 / N24 总线全量 / N19 certified。生成物适用：已接线 | 本批 |
| **知识面约束分层（v4.3.1 N20 deepen）** | `aiPlat-core/core/apps/evaluation/constraint_layers.py` + Facade + FDE `/constraint-layers*` | ✅ | L1>L2>L3 栈；高风险无 L1 拒；L2 非安全边界；`unified_query_gateway`/`put_fact`/`query_facts_gateway`/MaterialsChat/GraphRAG/Wiki-KB/裸 list/`query_facts` list 热路径挂 `n20_constraint`（`AIPLAT_CONSTRAINT_LAYERS_HOTPATH`；list 仍为 list 主返回）；suite/gate certified 恒 false。证据 `phase2-constraint-layers-evidence.md`。**`n20_constraint_layers_freeze` 停止默认 deepen**；证据 `phase2-remaining-adr-freeze-evidence.md`。**未宣称** list→dict 改写 / Lv4 / N20 certified。生成物适用：已接线 | 本批 |
| **查询 abstain+citations（v4.3.1 N21 deepen）** | `aiPlat-core/core/apps/evaluation/query_abstain_citations.py` + Facade + FDE `/query-abstain-citations*` | ✅ | 拒答清引用；Fact/object_set + Wiki/KB + Materials RAG/trivial/cache_hit + GraphRAG + list 挂 `n21_query`；suite/gate certified 恒 false。证据 `phase2-query-abstain-citations-evidence.md`。**`n21_query_abstain_freeze` 停止默认 deepen**；证据 `phase2-remaining-adr-freeze-evidence.md`。**未宣称** 改写 list 主返回类型 / N21 certified。生成物适用：已接线 | 本批 |
| **Raw↔Fact↔Index 对账（v4.3.1 N14 deepen）** | `aiPlat-core/core/apps/evaluation/raw_fact_index_reconcile.py` + Facade + FDE `/raw-fact-index-reconcile*` | ✅ | missing/orphan/stale 报告；cutover/certified 恒 false。证据 `phase2-raw-fact-index-reconcile-evidence.md`。**`n11_n14_migration_freeze` 停止默认 deepen**；证据 `phase2-remaining-adr-freeze-evidence.md`。**未宣称** 生产切写认证 / N14 certified。生成物适用：已接线 | 本批 |
| **抽取 confirm→ActionRegistry（G2 收口）** | `platform_action:knowledge:confirm_extraction` + `CoreFacade.run_confirm_extraction` + `POST …/extractions/{id}/confirm` | ✅ | confirm 经 L1（`kb:write`/`admin`/`*`）；HTTP scopes→permissions；证据 `phase2-g2-evidence.md`。**未宣称** ObjectSet/N24 | 已合入 |
| **Wiki 读模型硬门（v4.3.1 试点）** | `harness/knowledge/wiki_read_model.py` + `POST/DELETE /wiki/pages` | ✅ | `AIPLAT_WIKI_READ_MODEL_COLLECTIONS` 配置名单内人工写 → 403 `wiki_is_read_model`（默认空=不拦）；`AIPLAT_WIKI_ALLOW_MANUAL_WRITE` 破窗记 WARNING；编译器 `write_page` 不经门。证据 `phase2-wiki-readonly-evidence.md`。**未宣称** N5 全量/全局禁写/ObjectSet | 本批 |
| **FunctionContract（v4.3.1 W5 最小切片）** | `harness/infrastructure/function_contract.py` + `function_registry.py` + `builtin_functions.py` + `POST …/fde/functions/{id}/invoke` | ✅ | 附录 C.3 合同；`side_effects=true`→`side_effects_forbidden`；`required_permissions` L1（对齐 Action）；YAML seed `workspace_seeds/functions` + `AIPLAT_HOME/functions`；CoreFacade `invoke_function`。证据 `phase2-function-contract-evidence.md`。**未宣称** ObjectSet/Interface/副作用分级/N24 | 本批 |
| **ObjectSet（v4.3.1 W6 最小切片）** | `apps/evaluation/object_set.py` + `POST …/fde/object-sets/query` | ✅ | 附录 E.1/E.2；`tenant_id` 必填且 SQL 前置；`kb:read` L1；ObjectType 经 `*-object-types.json`；查询不写 Fact。证据 `phase2-objectset-evidence.md`。**未宣称** SDK/Link/Interface/字段 ACL/N24 | 本批 |
| **ObjectSet ABox ACL（v4.3.1 W8 最小切片）** | `object_set._apply_abox_acl` + CoreFacade `query_object_set(role=)` + Tool/HTTP role 透传 | ✅ | 附录 H.1；召回前实例 deny + 字段脱敏；聚合不泄漏；跨租户负向。证据 `phase2-objectset-acl-evidence.md`。**未宣称** Wiki/KB 全入口字段 ACL / Scenario / N24。生成物适用：已接线（经 Facade） | 本批 |
| **Interface（v4.3.1 W5 最小切片）** | `harness/infrastructure/interface_contract.py` + `interface_registry.py` + `POST …/fde/interfaces/{id}/check-compatibility` | ✅ | 附录 C.4；`check_compatibility`：implementers 声明 + properties/links/actions 覆盖；`kb:read` L1；YAML seed `workspace_seeds/interfaces`；CoreFacade `check_interface_compatibility`。证据 `phase2-interface-evidence.md`。**未宣称** ObjectSet/SDK/publish 流水线/N24 | 本批 |
| **Agent Tool（v4.3.1 W6 最小切片）** | `apps/tools/knowledge_agent_tools.py` → `object.query` / `function.call` | ✅ | 附录 F.2；经 CoreFacade ObjectSet/Function；禁 sql/直写 Fact；`tenant_id`+`kb:read` 透传。证据 `phase2-agent-tool-evidence.md`。**未宣称** link.traverse/action.execute/N24（SDK 见 sdk_generator） | 本批 |
| **link.traverse（v4.3.1 W6 最小切片）** | `apps/evaluation/link_traverse.py` + `LinkTraverseTool` + `POST …/fde/links/traverse` | ✅ | 附录 F.2；FactLedger BFS；租户前置 + L1 `kb:read`；禁 sql/直写。证据 `phase2-link-traverse-evidence.md`。**未宣称** action.execute/aggregate/SDK/N24 | 本批 |
| **ACL 召回扩面（v4.3.1 N07/N22 partial）** | `link_traverse.traverse_links(role=)` + Facade/Tool role 透传；复用 `graph_abox_acl` | ✅ | ObjectSet 之外扩 link.traverse 实例拒绝/字段脱敏；跨租户负向。证据 `phase2-acl-recall-evidence.md`。**未宣称** Wiki/KB 全入口 / certified。生成物适用：已接线（经 Facade） | 本批 |
| **object_set.aggregate（v4.3.1 W6 最小切片）** | `apps/tools/knowledge_agent_tools.py` → `ObjectSetAggregateTool` | ✅ | 附录 F.2；经 ObjectSet `query_object_set` 只读 count；禁非 count/sql/直写。证据 `phase2-object-set-aggregate-tool-evidence.md`。**未宣称** sum/avg/action.execute/SDK/N24 | 本批 |
| **action.execute（v4.3.1 W6 最小切片）** | `apps/tools/knowledge_agent_tools.py` → `ActionExecuteTool` + CoreFacade `execute_action` | ✅ | 附录 F.2；经 ActionRegistry L1；禁 sql/直写/`_bypass_approval`。证据 `phase2-action-execute-tool-evidence.md`。**未宣称** SDK/字段 ACL/N24 | 本批 |
| **ActionExecution（v4.3.1 W7 最小切片）** | `harness/infrastructure/action_execution.py` + CoreFacade `execute_action`/`lookup_action_execution` + FDE `POST …/actions/execute` / `GET …/actions/executions/lookup` | ✅ | 附录 C.2；`customer_action` 强制 `tenant_id`+`idempotency_key`；重复键 `idempotent_replay`；before/after 快照落盘；HTTP 经 Facade。证据 `phase2-action-execution-evidence.md`。**未宣称** kill switch/字段 ACL/N24。生成物适用：已接线（经 Facade） | 本批 |
| **Action 审批 bypass 收紧（v4.3.1 N08 partial）** | `AsyncActionRegistry.execute` + `_approval_reentry_lock_id`；HTTP confirm/assert_inferred 去裸 bypass | ✅ | 裸 `_bypass_approval`→`bypass_forbidden`；仅 `approve()` 持 approved lock 可重入。证据 `phase2-action-execution-evidence.md` Batch B。**未宣称** N08 certified / kill switch。生成物适用：已接线（Registry） | 本批 |
| **Knowledge Scenario（v4.3.1 W9 最小切片）** | `apps/evaluation/scenario_branch.py` + CoreFacade create/simulate/merge + FDE `/scenarios/*` | ✅ | 附录 H.2；dry_run 分支；模拟不写主 Fact；合并须人审（pending_review→approver）；跨租户隐藏。证据 `phase2-scenario-evidence.md`。**未宣称** 合并后自动回写主事实 / Package 版本签名 / N24。生成物适用：已接线（经 Facade） | 本批 |
| **Ontology Package（v4.3.1 W9 最小切片）** | `apps/evaluation/ontology_package.py` + CoreFacade publish/validate/compat/deps/rollback + FDE `/ontology-packages/*` | ✅ | 附录 H.3；semver 发布；content_hash 可验证；依赖锁定；兼容矩阵；发布/回滚。证据 `phase2-ontology-package-evidence.md`。**未宣称** PKI 签名密钥管理 / 自动执行 migrations / N24。生成物适用：已接线（经 Facade） | 本批 |
| **Confidence Calibration（v4.3.1 W10 最小切片）** | `apps/evaluation/confidence_calibration.py` + CoreFacade publish/validate/resolve + FDE `/confidence-calibrations*` | ✅ | 附录 O / §9.6.7；dataset/version/门槛；ECE≤0.05、high≥0.90；失败/缺失/过期 → 最高 medium。证据 `phase2-confidence-calibration-evidence.md`。**未宣称** 准确率 / OCS 全量 / 迁移双写 / N24。生成物适用：已接线（经 Facade） | 本批 |
| **OCS Completeness（v4.3.1 W10 最小切片）** | `apps/evaluation/ontology_completeness.py` + `evaluate_ocs_gate` + FDE `/ocs/{domain}` `/gate` | ✅ | §13.4 六维权重；C5=logic 类实例/边覆盖（禁节点数档位）；域 `ocs_threshold`（默认≥80）；诚实锁非准确率/忠实度/审计。证据 `phase2-ocs-evidence.md`。**未宣称** 全域完整 / N24 / 迁移切写。生成物适用：已接线（经 Facade） | 本批 |
| **企业域 OCS 扫描（v4.3.1 N23 deepen）** | `run_ocs_enterprise_scan_suite` / `evaluate_ocs_enterprise_scan_gate` + Facade | ✅ | DomainRouter 扫域 + 词汇预注册 + 门槛地板；certified/enterprise_complete 恒 false。证据 `phase2-ocs-enterprise-scan-evidence.md`。**`n23_ocs_freeze` 停止默认 deepen**；证据 `phase2-remaining-adr-freeze-evidence.md`。**未宣称** 企业全域完整 / N23 certified。生成物适用：已接线（经 Facade） | 本批 |
| **Knowledge Migration（v4.3.1 W10 最小切片）** | `apps/evaluation/knowledge_migration.py` + CoreFacade start/dual-write/reconcile/read-pointer/rollback-drill + FDE `/knowledge-migrations*` | ✅ | §15 / 计划 §8；双写 source 权威；missing/stale/orphan 对账+修复；影子读需对账干净；回滚演练回 source；`process_cutover_authorized=false`。证据 `phase2-knowledge-migration-evidence.md`。**未宣称** 生产回填/切写 / OCS / N24。生成物适用：已接线（经 Facade） | 本批 |
| **Conformance Pack（v4.3.1 W10 最小切片）** | `apps/evaluation/conformance_pack.py` + CoreFacade build/gate + FDE `/conformance-pack*` | ✅ | 附录 N 机读目录 `n24-conformance-catalog.yaml`；§9.4 认证槽位；证据路径校验；结构门槛门；**`phase2_sufficient_freeze_complete` + `SUFFICIENT_FREEZE_FLAGS`（20）程序收口**；`certified`/`n24_full_conformance` 恒 false。证据 `phase2-conformance-pack-evidence.md` + `phase2-sufficient-freeze-closeout-evidence.md`。**未宣称** 24/24 / Core / SLO / Nxx certified。生成物适用：已接线（经 Facade） | 本批 |
| **Implementer Semantics（v4.3.1 W10 / N18 最小切片）** | `apps/evaluation/implementer_semantics.py` + CoreFacade run/gate + FDE `/implementer-semantics*` | ✅ | conformance README 真实实现探针：Raw 不可变 / published 拒空 evidence / citation 解析 / 跨租户隔离 / customer_action 审计+幂等；门槛门；`certified` 恒 false。证据 `phase2-implementer-semantics-evidence.md`。**未宣称** 生产 RBAC 源替换 / N18 全量 / 24/24。生成物适用：已接线（经 Facade） | 本批 |
| **Source Policy / Conflict（v4.3.1 W3 / N04）** | `apps/evaluation/source_policy.py` + CoreFacade register/scan/adjudicate/put_fact_with_source_policy/gate + FDE `/source-policies*` `/conflicts*` | ✅ | 附录 K + 写入硬门：策略登记；冲突不自动选边；人审；published 经 transition（actor/reason）；`certified` 恒 false。证据 `phase2-source-policy-evidence.md`。**未宣称** N04 全量 / N24。生成物适用：已接线（经 Facade） | 本批 |
| **Fact State Machine（v4.3.1 W3 / N12）** | `apps/evaluation/fact_state_machine.py` + FactLedger `put_fact` 硬门/`get_fact` + CoreFacade review/lifecycle/claim/gate + FDE `/fact-state*` | ✅ | §7.5 + 写入硬门：禁直发 published；禁裸改状态；transition 审计；retracted 不删。证据 `phase2-fact-state-evidence.md` / `test_fact_write_gates_phase2.py`。**未宣称** 部署 RBAC 真源 / N12 全量。生成物适用：已接线（经 Facade） | 本批 |
| **Fact publish reviewer 角色门（v4.3.1 N04/N12 deepen）** | `assert_reviewer_role` / `run_reviewer_rbac_suite` / `evaluate_reviewer_rbac_gate` + Facade + HTTP `role` | ✅ | publish transition 须配置角色；env 可 opt-out；certified 恒 false。证据 `phase2-reviewer-rbac-evidence.md`。**`n04_n12_write_rbac_freeze` 停止默认 deepen**；证据 `phase2-remaining-adr-freeze-evidence.md`。**未宣称** 部署 RBAC 真源 / N04/N12 certified。生成物适用：已接线 | 本批 |
| **ObjectType 人审发布（v4.3.1 N02 deepen+薄门户）** | `aiPlat-core/core/apps/evaluation/object_type_publish.py` + CoreFacade + FDE `/object-types*` + `ObjectTypePublishPanel`；Package schema 可选门 | ✅ | draft→in_review→published；publish 角色门；知识工厂薄门户；**`n02_object_type_freeze` 停止默认 N02 deepen**；suite/gate certified 恒 false。证据 `phase2-object-type-publish-evidence.md` + `phase2-n02-object-type-freeze-evidence.md` + `phase2-n02-object-type-publish-portal-evidence.md`。**显式 residual**：opt-in `bulk_transition_object_types`（证据 `phase2-n02-bulk-portal-residual-evidence.md`）。**产品面第一刀**：`bulk_transition_object_types_product`（证据 `phase2-n02-bulk-portal-product-evidence.md`）。**未宣称** 种子替换 / N02 certified。生成物适用：已接线 | 本批 |
| **ObjectType 多租户批量 residual（N02）** | `bulk_transition_object_types` + Facade/HTTP `bulk-transition` + 门户批量区 | ✅ | ≤20 项逐项回执；`AIPLAT_KNOWLEDGE_OBJECT_TYPE_BULK=1`；suite `bulk_opt_in`/`bulk_unavailable`；freeze 仍 true；certified/seed_replacement 恒 false。**显式 residual**：opt-in `apply_published_seed_authority`（证据 `phase2-n02-seed-replace-residual-evidence.md`）。生成物适用：已接线 | 本批 |
| **ObjectType 多租户批量产品面第一刀（N02）** | `bulk_transition_object_types_product` + `/object-types/product/bulk-transition*` + `ObjectTypePublishPanel` | ✅ | 默认可用（无 residual env）；≤20 项逐项回执；`bulk_product_surface=true`；certified/seed_replacement 恒 false；freeze 仍 true；residual opt-in 路径保留。证据 `phase2-n02-bulk-portal-product-evidence.md`。**未宣称** certified / 无限批量编排。生成物适用：已接线（管理端） | 本批 |
| **ObjectType 种子权威覆盖 residual（N02）** | `apply_published_seed_authority` + Facade/HTTP `seed-authority` | ✅ | published 优先于 seed；不改写 `workspace_seeds`；可选写盘仅 allowlist；`AIPLAT_KNOWLEDGE_OBJECT_TYPE_SEED_REPLACE=1`；suite `seed_replacement_opt_in`/`seed_replacement_unavailable`；freeze 仍 true；certified/`seed_replacement_complete` 恒 false。生成物适用：已接线（经 Facade） | 本批 |
| **ObjectType 种子权威产品面第一刀（N02）** | `list_object_type_seed_catalog` + `apply_published_seed_authority_product` + `/object-types/product/seed*` + `ObjectTypePublishPanel` | ✅ | 默认可用（无 residual env）；workspace_seeds 只读目录；published-over-seed 写 allowlist；`seed_product_surface=true`；certified/`seed_replacement_complete`/mutated 恒 false；freeze 仍 true。证据 `phase2-n02-seed-authority-product-evidence.md`。**产品面第二刀**：allowlist migrate/rollback（证据 `phase2-n02-seed-authority-product-slice2-evidence.md`）。**未宣称** complete / certified。生成物适用：已接线（管理端） | 本批 |
| **ObjectType 种子权威产品面第二刀（N02）** | `backup_seed_authority_snapshot` / `list_seed_authority_backups` / `restore_seed_authority_snapshot` + product write auto-backup + `/object-types/product/seed-authority/{backup,backups,restore}` + `ObjectTypePublishPanel` | ✅ | 默认可用；allowlist `current/` + `backups/{id}/`；`seed_migrate_rollback=true`；suite `seed_migrate_*`；certified/`seed_replacement_complete`/`workspace_seeds_mutated` 恒 false；freeze 仍 true。证据 `phase2-n02-seed-authority-product-slice2-evidence.md`。**未宣称** complete / in-tree 替换 / certified。生成物适用：已接线（管理端） | 本批 |
| **Knowledge SDK（v4.3.1 W6 最小切片）** | `apps/evaluation/sdk_generator.py` + CoreFacade + `GET/POST …/fde/sdk/*` | ✅ | 附录 E.3；ObjectType→Client 表面/Python 源码仅经 Facade；`kb:read` L1。证据 `phase2-sdk-evidence.md`。**未宣称** 多语言包发布/字段 ACL/N24 | 本批 |
| **Knowledge SDK 写盘安装（v4.3.1 显式 residual）** | `install_sdk_python` / `resolve_sdk_install_root` + Facade `install_knowledge_sdk` + `POST …/fde/sdk/install/{object_type}` | ✅ | allowlist `aiplat-sdk/aiplat/knowledge/`；path escape / 非 allowlist 拒绝；仍要 `kb:read`。证据 `phase2-sdk-write-install-evidence.md`。**未宣称** 多语言/PyPI/字段 ACL/N24 certified | 本批 |
| **Knowledge SLO 遥测接线（v4.3.1 F1 deepen）** | `apps/evaluation/slo_telemetry.py` + CoreFacade + `GET/POST …/fde/slo/*` | ✅ | 白皮书 §14 三指标采集/快照/接线门；wiring≠attainment；**`slo_telemetry_freeze` 停止默认 SLO wiring deepen**。证据 `phase2-slo-telemetry-wiring-evidence.md` + `phase2-slo-telemetry-freeze-evidence.md`。**未宣称** 生产达标/告警/Full unconditional | 本批 |
| **Knowledge SLO 达标窗口（v4.3.1 显式 residual）** | `evaluate_slo_attainment_window` + Facade + `POST …/fde/slo/evaluate-attainment` | ✅ | 窗口三指标达标 + 非作者 SLO 批准 → `attainment_ok`；拒复用 Full 批准；`certified`/`n24_full_conformance` 恒假。证据 `phase2-slo-attainment-window-evidence.md`。**未宣称** Full unconditional / 告警投递 | 本批 |
| **Knowledge SLO 告警候选 residual** | `evaluate_slo_alert_candidates` + Facade/HTTP `evaluate-alerts` | ✅ | 未达标/无样本 → 结构化候选；`AIPLAT_KNOWLEDGE_SLO_ALERT=1` 实网；suite `slo_alert_opt_in`/`slo_alert_unavailable`；freeze 仍 true；certified/Full/attainment_ok 恒 false。证据 `phase2-slo-alerting-residual-evidence.md`。**产品面第一刀**：`evaluate_slo_alert_candidates_product`（默认可用；`slo_alert_product_surface=true`；证据 `phase2-slo-alert-product-evidence.md`）。**未宣称** pager 投递 / certified。生成物适用：已接线（经 Facade） | 本批 |
| **SLO 告警候选产品面第一刀** | `evaluate_slo_alert_candidates_product` + `/slo/product*` + `SloAlertPanel` | ✅ | 默认可用（无 residual env）；仍仅结构化候选；`slo_alert_product_surface=true`；certified/`attainment_ok` 恒 false；freeze 仍 true。证据 `phase2-slo-alert-product-evidence.md`。**未宣称** pager 投递 / certified。生成物适用：已接线（管理端） | 本批 |
| **Wiki/KB 字段 ACL（v4.3.1 N07/N22 deepen）** | `syscalls/retrieval.py` + `knowledge_pipeline/retriever.py` + `knowledge/okf_exporter.py` + `knowledge/knowledge_ontology.py` + `knowledge/evolution_runner.py` + `policy/field_level_security.py` + `graph_abox_acl.py` + `wiki_field_security.py` + FDE `graph/acl` + `FieldAclPanel.tsx` / `AboxAclPanel.tsx` | ✅ | 统一检索/KB/CRAG + 导出字段脱敏 + EvolutionRunner + platform auto 身份透传 + 字段/ABox ACL 薄 UI + DELETE + preview + H.1 有界条件面（至 expr-lang A+B+C）+ **`n07_n22_h1_condition_freeze` 停止默认 condition-op deepen** + masked_properties + apply/list/get_h1 + 薄表单 + 薄矩阵 + per-role 矩阵（`role_actions`）+ 配置轴（`h1_matrix_axes` / `crud_matrix.h1_matrix_*`）；证据 `phase2-abox-acl-h1-condition-freeze-evidence.md`。**未宣称** certified / `$where`/`$expr` / 任意 RBAC 产品。生成物适用：已接线 | 本批 |
| **Knowledge Pipeline 生成物适用性** | 生成 agent 运行时知识检索接入 | ⚠️ | 生成物不适用（理由：生成 agent 运行时知识检索由 core 全局 syscall `sys_kb_retrieve`（harness/syscalls/retrieval.py，ReActLoop 天然可用）平台横切强制执行，生成物无需自建检索路径；与 platform kb 能力族评估结论一致，2026-08-27 收尾） | 已评估 |
| **CC/Codex hooks 协议桥（G6）** | `harness/infrastructure/hooks/cc_bridge.py` + `cc_bridge_rules.py` | ✅ | 直接消费 Claude Code / Codex `hooks.json`：事件映射表（CC 7/30 + Codex 4/10 → HookPhase 子集）+ command handler 执行（shell=False/超时/fail-open）+ 默认关（`~/.aiplat/hooks.json` 或 `AIPLAT_CC_HOOKS_PATH` 存在时装载）；http/mcp_tool/prompt/agent handler 跳过记 WARNING，unmapped 事件不静默执行（对齐 DSH hooks 桥诚实披露） | 已合入 |
| **service-domain 参考实现** | `~/.aiplat/ontologies/service-domain.yaml` + `~/.aiplat/actions/service-domain_actions.yaml` + `custom_handlers/service_handlers.py` + `~/.aiplat/tests/service-domain_tests.yaml` + `scripts/sop_validate.py` + `docs/manuals/fde/06-sop-domain-delivery.md` | ✅ | 生产级参考实现：6类实体+6种关系+4态状态机+inference_rules + 5个动作（assign/start/submit/complete/reopen）+ 5个async handler + 12条测试用例 + SOP验证脚本6/6 PASS + 5天标准交付流程文档 | 已合入 |
| FDE 动作闭环 | platform/apps/fde/api/fde.py:1688-1807,2198-2300 | ✅ | StateTransition实体化(每次状态变更创建记录)→has_transition关系→GET timeline查看完整生命周期(Palantir L4) | 已合入 |

---

## 二、记忆子系统

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| memoryStickyUrl | `packages/aiplat-pi-runtime/extensions/enterprise_memory.ts` | ✅ | 自动同步 | 已合入 |
| ensureStickyMemory | `packages/aiplat-pi-runtime/extensions/enterprise_memory.ts` | ✅ | 自动同步 | 已合入 |
| upsert_pinned_memory | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| revise_profile_observation | `core/harness/memory/profile_builder.py` | ✅ | 自动同步 | 已合入 |
| extract_and_persist_profile | `core/harness/memory/profile_builder.py` | ✅ | 自动同步 | 已合入 |
| promote_durable_profile_facts | `core/harness/memory/profile_builder.py` | ✅ | 自动同步 | 已合入 |
| sanitize_user_profile | `core/harness/memory/profile_builder.py` | ✅ | 自动同步 | 已合入 |
| compose_sticky_memory | `core/harness/memory/profile_builder.py` | ✅ | 自动同步 | 已合入 |
| user_profile_sticky_text | `core/harness/memory/profile_builder.py` | ✅ | 自动同步 | 已合入 |
| to_durable_message | `core/harness/memory/profile_builder.py` | ✅ | 自动同步 | 已合入 |
| semantic_context_block | `core/harness/memory/profile_builder.py` | ✅ | 自动同步 | 已合入 |
| critical_episodes_block | `core/harness/memory/profile_builder.py` | ✅ | 自动同步 | 已合入 |
| session_summary_block | `core/harness/memory/profile_builder.py` | ✅ | 自动同步 | 已合入 |
| sanitize_episodic_summary_text | `core/harness/memory/profile_builder.py` | ✅ | 自动同步 | 已合入 |
| coding_deliverable_veto | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| check_done_verify | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| seal_answer_with_receipts | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| seal_before_finish | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| sticky_memory_slice | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| searchSessionArchive | `packages/aiplat-pi-runtime/extensions/enterprise_memory.ts` | ✅ | 自动同步 | 已合入 |
| pinStickyFact | `packages/aiplat-pi-runtime/extensions/enterprise_memory.ts` | ✅ | 自动同步 | 已合入 |
| query_session_archive | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| session_archive_query | `core/harness/memory/file_store.py` | ✅ | 自动同步 | 已合入 |
| archive_prompt_snippet | `core/harness/memory/file_store.py` | ✅ | 自动同步 | 已合入 |
| query_asks_about_past | `core/harness/memory/file_store.py` | ✅ | 自动同步 | 已合入 |
| text_overlaps_query | `core/harness/memory/file_store.py` | ✅ | 自动同步 | 已合入 |
| search_session_archive | `core/harness/memory/file_store.py` | ✅ | 自动同步 | 已合入 |
| archive_compacted_turns | `core/harness/memory/file_store.py` | ✅ | 自动同步 | 已合入 |
| replace_memory_entry | `core/harness/memory/file_store.py` | ✅ | 自动同步 | 已合入 |
| pinned_memory_text | `core/harness/memory/file_store.py` | ✅ | 自动同步 | 已合入 |
| memory_char_budget | `core/harness/memory/file_store.py` | ✅ | 自动同步 | 已合入 |
| durable_wiki_insight | `core/harness/memory/file_store.py` | ✅ | 自动同步 | 已合入 |
| durable_semantic_content | `core/harness/memory/file_store.py` | ✅ | 自动同步 | 已合入 |
| memory_content_is_fact | `core/harness/memory/file_store.py` | ✅ | 自动同步 | 已合入 |
| latest_by_tag | `core/harness/memory/semantic.py` | ✅ | 自动同步 | 已合入 |
| ide_coding_handoff_payload | `core/harness/memory/ide_governed_handoff.py` | ✅ | 自动同步 | 已合入 |
| classify_ide_coding_handoff | `core/harness/memory/ide_governed_handoff.py` | ✅ | 自动同步 | 已合入 |
| format_recall_message | `core/harness/memory/team_brain.py` | ✅ | 自动同步 | 已合入 |
| list_team_solutions | `core/harness/memory/team_brain.py` | ✅ | 自动同步 | 已合入 |
| TeamSolution | `core/harness/memory/team_brain.py` | ✅ | 自动同步 | 已合入 |
| session_wiki_enabled | `core/harness/memory/session_wiki.py` | ✅ | 自动同步 | 已合入 |
| session_wiki_worker_hook | `core/harness/memory/session_wiki.py` | ✅ | 自动同步 | 已合入 |
| write_session_wiki_page | `core/harness/memory/session_wiki.py` | ✅ | 自动同步 | 已合入 |
| ingest_ide_capture | `core/harness/memory/ide_capture.py` | ✅ | 自动同步 | 已合入 |
| recall_team_brain | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| team_brain_status | `core/harness/memory/team_brain.py` | ✅ | 自动同步 | 已合入 |
| publish_manual_solution | `core/harness/memory/team_brain.py` | ✅ | 自动同步 | 已合入 |
| recall_team_solutions | `core/harness/memory/team_brain.py` | ✅ | 自动同步 | 已合入 |
| import_claude_memories | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| **Claude 会话导入（P0-b）** | `core/harness/memory/import_claude_sessions.py` + `core/api/core_facade.py` + `aiPlat-platform/api/routers/memory_import.py` | ✅ | Claude Code 会话 JSONL → MemoryManager（parse/find/import；source_tag=claude_import + provenance 防投毒溯源；POST /platform/memory/import） | 已合入 |
| SystemReminders.check_and_inject | `harness/memory/reminders.py` | ✅ | 自动同步 | 已合入 |
| MemoryManager.save_memory_rules | `harness/memory/manager.py` | ✅ | 自动同步 | 已合入 |
| MemoryManager.load_memory_rules | `harness/memory/manager.py` | ✅ | 自动同步 | 已合入 |
| SemanticMemoryModal | `aiPlat-management/frontend/src/components/core/SemanticMemoryModal.tsx` | ✅ | 自动同步 | 已合入 |
| **文件 Checkpoint UI** | `aiPlat-management/frontend/src/pages/Core/Checkpoints/FileCheckpoints.tsx` + `services/coreApi.ts`（checkpointApi） | ✅ | coding 场景前端：checkpoint 列表/查看/恢复（Hermes Layer 1 物理安全网接入，对标报告 §16.3 ⚠️未变项闭环） | 已合入 |
| Memory rules JSON | `harness/memory/manager.py` | ✅ | 自动同步 | 已合入 |
| LongTermMemoryMixin | `services/execution_store/ltm_mixin.py` | ✅ | 自动同步 | 已合入 |
| MemoryEntry | `harness/memory/base.py` | ✅ | 自动同步 | 已合入 |
| migrate_semantic | harness/memory/migrate_semantic.py | ✅ | 自动同步 | 已合入 |
| shared_pool | harness/memory/shared_pool.py | ✅ | 自动同步 | 已合入 |

| gossip_protocol | harness/memory/gossip_protocol.py | ✅ | 自动同步 | 已合入 |
| ------ | ------ | :---: | ------ | ------ |
| 四层记忆架构 | harness/memory/manager.py | ✅ | Working(Hot) → Episodic(Warm) → Semantic(Cold) → TaskSkills(External) | 已合入 |
| WorkingMemory | harness/memory/working.py:22 | ✅ | deque滑动窗口，30K token，20条消息 | 已合入 |
| EpisodicMemory | harness/memory/episodic.py:24 | ✅ | 会话摘要 + LLM预评分 | 已合入 |
| SemanticMemory | harness/memory/semantic.py:28 | ✅ | SQLite + FTS5 + 向量存储 | 已合入 |
| LongTermMemory | harness/memory/long_term.py:137 | ✅ | 关键词索引，TTL 30天 | 已合入 |
| ShortTermMemory | harness/memory/short_term.py | ✅ | deque 会话级，TTL 1h | 已合入 |
| TaskSkills (L4) | harness/memory/manager.py | ✅ | 流水线晶体化，pass_rate≥85% 自动注册 | 已合入 |
| ProfileBuilder | harness/memory/profile_builder.py | ✅ | 用户画像提取，原地更新 | 已合入 |
| SystemReminders | harness/memory/reminders.py:33 | ✅ | 事件驱动提醒，user-role 注入 | 已合入 |
| SharedMemory | harness/memory/shared_memory.py | ✅ | 跨实例共享，置信度去重 | 已合入 |
| Team Brain（共享解法 Auto-Recall） | `harness/memory/team_brain.py` + `GET/POST /memory/team-brain` + `MemoryManager.build_context` 注入 + Memory 页 UI | ✅ | Hivemind 对齐薄聚合（不新建平行库）：hot TaskSkill + shared_memory `team_solution:*` + promoted experience → 关键词召回注入 system 卡；晶体化 `publish_task_skill_solution`；经验升级后 `publish_team_brain_manual`；inspect 暴露 `_last_team_brain_recall`；管理端 Memory→Team Brain；生成物适用：已接线（平台横切记忆） | 已合入 |
| IDE 旁路捕获（Cursor/CC → Team Brain） | `harness/memory/ide_capture.py` + `POST /memory/ide-capture` + `POST /platform/memory/capture` + `scripts/ide_capture.py` + `.cursor/hooks/ide-capture.sh` | ✅ | Hivemind Auto-Capture 对齐：钩子/CLI 只投递，入库仍走 shared_memory / Team Brain；失败记 medium learning；可选 `write_wiki`；种子 `workspace_seeds/hooks/ide_capture_hooks.json.example`；生成物适用：已接线（平台横切记忆入口） | 已合入 |
| IDE 编码意图 → 工厂受治理交接 | `harness/memory/ide_governed_handoff.py` ← `ingest_ide_capture.governed_handoff` + Memory Team Brain UI 卡片 | ✅ | 写代码/修 bug/委托编码等只返回 Factory handoff（沙箱/done_verify/autoreview），**禁止**钩子直启 coding run；管理端可点「去应用工厂确认并构建」；生成物适用：已接线（平台横切） | 已合入 |
| Session→Wiki Worker | `harness/memory/session_wiki.py` + `SESSION_END` hook + `CoreFacade.write_session_wiki` | ✅ | 编码/Agent 会话收尾写短 draft Wiki（`wiki_engine.write_page`，opt-in `AIPLAT_SESSION_WIKI`）；CC `SessionEnd` 已映射 `HookPhase.SESSION_END`；生成物适用：已接线（平台横切知识沉淀） | 已合入 |
| SessionManager | harness/memory/session.py | ✅ | 会话 CRUD，自动清理 | 已合入 |
| 语义记忆动态续期 | harness/memory/semantic.py | ✅ | search() 命中自动续期 expires_at | 已合入 |
| 语义记忆软删除 | harness/memory/semantic.py | ✅ | is_deleted=1 + get_deleted() 可恢复 | 已合入 |
| 语义记忆过期清理 | harness/memory/semantic.py | ✅ | expired AND access_count<3 → 软删除 | 已合入 |
| 投毒防御字段 | harness/memory/base.py:39 | ✅ | source_tag + trust_weight + provenance | 已合入 |
| Episodic 预评分 | harness/memory/episodic.py:55 | ✅ | 写入时后台 LLM 打分，压缩时零延迟 | 已合入 |
| 关键决策永保 | harness/memory/episodic.py:124 | ✅ | critical_episodes >0.8分，永不参与常规压缩 | 已合入 |
| MemoryProvider (可插拔ABC) | harness/memory/providers.py | ✅ | SQLite/Redis/Postgres/Memory 可插拔后端 + 工厂模式 | 已合入 |
| 物理分区存储 | harness/memory/semantic.py` + `harness/memory/migrate_semantic.py | ✅ | per-tenant SQLite文件 (memory_semantic_{tid}.sqlite3) + 存量迁移 | 已合入 |
| 检索预算机制 | harness/memory/manager.py | ✅ | build_context(retrieval_budget=): full→minimal→working_only 3级 | 已合入 |
| 计划性遗忘 | harness/memory/episodic.py | ✅ | 同topic 2x降权→3x归档(status=archived) + 索引比较(非is引用) | 已合入 |
| 结构化压缩 | harness/memory/compression.py | ✅ | LLM工具输出→JSON(completed/pending/preference) + 自由文本回退 | 已合入 |
| 统一知识库健康仪表盘 | api/routers/diagnostics.py | ✅ | 6模块聚合+5维成熟度评分(L0-L5)+Markdown中文报告(四步框架语境) | 已合入 |
| 通用推理链审计框架 | `harness/infrastructure/gates/audit_trail_gate.py` + `apps/evaluation/audit_rules.py` | ✅ | 域无关+6操作符引擎+证据指纹锁存+parent_step_id因果追溯 | 已合入 |
| Prompt迭代优化编排器 | harness/optimization/prompt_optimizer.py | ✅ | Champion-challenger自循环+5零件串联(ReActLoop+DarwinArena+prompt_optimize+PipelineEngine+EvolutionRunner) | 已合入 |
| 关键决策人工确认 | apps/agents/operator_agent.py` + `api/routers/agents.py | ✅ | 3道防线(L1静默/L2确认/L3全量)+审批approve/reject+超时自动拒绝 | 已合入 |
| 数据血缘追溯 | api/routers/diagnostics.py | ✅ | 5模块只读聚合(sources→processing→model→quality),零新表零新模块 | 已合入 |
| Memory OS 记忆治理 | harness/memory/semantic.py` + `harness/memory/episodic.py` + `harness/integration/ | ✅ | 事实矛盾检测+Episodic TTL清理+检索反馈闭环+MemoryOSAgent独立实体 | 已合入 |

---

## 三、知识引擎（本体）

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| parse_decide_response | `core/harness/decision_shadow/client.py` | ✅ | 自动同步 | 已合入 |
| build_decide_request | `core/harness/decision_shadow/client.py` | ✅ | 自动同步 | 已合入 |
| DecisionClient | `core/harness/decision_shadow/client.py` | ✅ | 自动同步 | 已合入 |
| validate_fact_gateway_response | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| build_wiki_graph | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| evaluate_wiki_rebuild_product_gate | `core/apps/evaluation/wiki_rebuild.py` | ✅ | 自动同步 | 已合入 |
| run_wiki_rebuild_product_suite | `core/apps/evaluation/wiki_rebuild.py` | ✅ | 自动同步 | 已合入 |
| list_wiki_rebuild_pages_product | `core/apps/evaluation/wiki_rebuild.py` | ✅ | 自动同步 | 已合入 |
| definition_from_knowledge_ops_console_schema_form | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| normalize_knowledge_ops_console_schema_form | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| evaluate_knowledge_ops_console_product_gate | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| run_knowledge_ops_console_product_suite | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| evaluate_ops_console_product_gate | `core/apps/evaluation/ops_console.py` | ✅ | 自动同步 | 已合入 |
| run_ops_console_product_suite | `core/apps/evaluation/ops_console.py` | ✅ | 自动同步 | 已合入 |
| save_ops_console_schema | `core/apps/evaluation/ops_console.py` | ✅ | 自动同步 | 已合入 |
| get_ops_console_schema | `core/apps/evaluation/ops_console.py` | ✅ | 自动同步 | 已合入 |
| evaluate_knowledge_ops_console_export_gate | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| run_knowledge_ops_console_export_suite | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| resolve_ops_console_export_root | `core/apps/evaluation/ops_console.py` | ✅ | 自动同步 | 已合入 |
| evaluate_ops_console_export_gate | `core/apps/evaluation/ops_console.py` | ✅ | 自动同步 | 已合入 |
| run_ops_console_export_suite | `core/apps/evaluation/ops_console.py` | ✅ | 自动同步 | 已合入 |
| evaluate_seed_replacement_gate | `core/apps/evaluation/object_type_publish.py` | ✅ | 自动同步 | 已合入 |
| run_seed_replacement_suite | `core/apps/evaluation/object_type_publish.py` | ✅ | 自动同步 | 已合入 |
| evaluate_bounded_lv4_auto_close_gate | `core/apps/evaluation/lv4_bounded_auto_close.py` | ✅ | 自动同步 | 已合入 |
| run_bounded_lv4_auto_close_suite | `core/apps/evaluation/lv4_bounded_auto_close.py` | ✅ | 自动同步 | 已合入 |
| evaluate_knowledge_ops_console_gate | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| run_knowledge_ops_console_suite | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| build_knowledge_ops_console_snapshot | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| export_knowledge_ops_console_snapshot | `core/api/core_facade.py` | ✅ | 自动同步 | 本批 |
| build_knowledge_ops_console_product_snapshot | `core/api/core_facade.py` | ✅ | 自动同步 | 本批 |
| get_knowledge_ops_console_schema | `core/api/core_facade.py` | ✅ | 自动同步 | 本批 |
| save_knowledge_ops_console_schema | `core/api/core_facade.py` | ✅ | 自动同步 | 本批 |
| export_knowledge_ops_console_product | `core/api/core_facade.py` | ✅ | 自动同步 | 本批 |
| evaluate_ops_console_gate | `core/apps/evaluation/ops_console.py` | ✅ | 自动同步 | 已合入 |
| run_ops_console_suite | `core/apps/evaluation/ops_console.py` | ✅ | 自动同步 | 已合入 |
| maybe_record_wiki_kb_hotpath | `core/apps/evaluation/fact_query_audit.py` | ✅ | 自动同步 | 已合入 |
| maybe_record_bare_list_hotpath | `core/apps/evaluation/fact_query_audit.py` | ✅ | 自动同步 | 已合入 |
| maybe_record_kb_qa_hotpath | `core/apps/evaluation/fact_query_audit.py` | ✅ | 自动同步 | 已合入 |
| bus_hotpath_enabled | `core/apps/evaluation/fact_query_audit.py` | ✅ | 自动同步 | 已合入 |
| _maybe_append_fact_query_to_bus | `core/apps/evaluation/fact_query_audit.py` | ✅ | 自动同步 | 已合入 |
| maybe_record_knowledge_retrieve_hotpath | `core/apps/evaluation/fact_query_audit.py` | ✅ | 自动同步 | 已合入 |
| maybe_record_graphrag_hotpath | `core/apps/evaluation/fact_query_audit.py` | ✅ | 自动同步 | 已合入 |
| maybe_stamp_bare_list_constraint_hotpath | `core/apps/evaluation/constraint_layers.py` | ✅ | 自动同步 | 已合入 |
| ConstraintAwareHitList | `core/apps/evaluation/constraint_layers.py` | ✅ | 自动同步 | 已合入 |
| maybe_attach_wiki_kb_constraint_hotpath | `core/apps/evaluation/constraint_layers.py` | ✅ | 自动同步 | 已合入 |
| maybe_attach_graphrag_constraint_hotpath | `core/apps/evaluation/constraint_layers.py` | ✅ | 自动同步 | 已合入 |
| maybe_attach_materials_chat_constraint_hotpath | `core/apps/evaluation/constraint_layers.py` | ✅ | 自动同步 | 已合入 |
| maybe_attach_query_facts_gateway_constraint_hotpath | `core/apps/evaluation/constraint_layers.py` | ✅ | 自动同步 | 已合入 |
| maybe_attach_put_fact_constraint_hotpath | `core/apps/evaluation/constraint_layers.py` | ✅ | 自动同步 | 已合入 |
| maybe_record_materials_chat_hotpath | `core/apps/evaluation/fact_query_audit.py` | ✅ | 自动同步 | 已合入 |
| maybe_record_query_facts_list_hotpath | `core/apps/evaluation/fact_query_audit.py` | ✅ | 自动同步 | 已合入 |
| maybe_attach_constraint_stack_hotpath | `core/apps/evaluation/constraint_layers.py` | ✅ | 自动同步 | 已合入 |
| hotpath_constraint_enabled | `core/apps/evaluation/constraint_layers.py` | ✅ | 自动同步 | 已合入 |
| maybe_record_query_facts_gateway_hotpath | `core/apps/evaluation/fact_query_audit.py` | ✅ | 自动同步 | 已合入 |
| maybe_record_query_gateway_hotpath | `core/apps/evaluation/fact_query_audit.py` | ✅ | 自动同步 | 已合入 |
| maybe_record_put_fact_hotpath | `core/apps/evaluation/fact_query_audit.py` | ✅ | 自动同步 | 已合入 |
| maybe_record_hotpath_audit | `core/apps/evaluation/fact_query_audit.py` | ✅ | 自动同步 | 已合入 |
| hotpath_audit_enabled | `core/apps/evaluation/fact_query_audit.py` | ✅ | 自动同步 | 已合入 |
| attach_graphrag_n21_envelope_route | `aiPlat-platform/apps/fde/api/query_abstain_citations_routes.py` | ✅ | 自动同步 | 已合入 |
| attach_list_retrieve_n21_envelope_route | `aiPlat-platform/apps/fde/api/query_abstain_citations_routes.py` | ✅ | N21 list 挂 n21_query HTTP | 本批 |
| attach_list_retrieve_n21_envelope | `core/apps/evaluation/query_abstain_citations.py` | ✅ | N21 list 挂 n21_query（不改主返回） | 本批 |
| enforce_materials_chat_output_route | `aiPlat-platform/apps/fde/api/query_abstain_citations_routes.py` | ✅ | 自动同步 | 已合入 |
| enforce_materials_chat_shortcut_output_route | `aiPlat-platform/apps/fde/api/query_abstain_citations_routes.py` | ✅ | N21 MaterialsChat trivial 捷径 HTTP | 本批 |
| enforce_materials_chat_cache_hit_output_route | `aiPlat-platform/apps/fde/api/query_abstain_citations_routes.py` | ✅ | N21 MaterialsChat cache_hit HTTP | 本批 |
| attach_graphrag_n21_envelope | `core/apps/evaluation/query_abstain_citations.py` | ✅ | 自动同步 | 已合入 |
| pack_graphrag_result_as_query_response | `core/apps/evaluation/query_abstain_citations.py` | ✅ | 自动同步 | 已合入 |
| enforce_materials_chat_output | `core/apps/evaluation/query_abstain_citations.py` | ✅ | 自动同步 | 已合入 |
| enforce_materials_chat_shortcut_output | `core/apps/evaluation/query_abstain_citations.py` | ✅ | N21 MaterialsChat trivial 捷径 enforce | 本批 |
| is_materials_trivial_bypass | `core/apps/evaluation/query_abstain_citations.py` | ✅ | N21 trivial 捷径判定 | 本批 |
| enforce_materials_chat_cache_hit_output | `core/apps/evaluation/query_abstain_citations.py` | ✅ | N21 MaterialsChat cache_hit enforce | 本批 |
| is_materials_cache_hit | `core/apps/evaluation/query_abstain_citations.py` | ✅ | N21 cache_hit 判定 | 本批 |
| normalize_materials_citations | `core/apps/evaluation/query_abstain_citations.py` | ✅ | 自动同步 | 已合入 |
| query_kb_with_abstain_route | `aiPlat-platform/apps/fde/api/query_abstain_citations_routes.py` | ✅ | 自动同步 | 已合入 |
| query_wiki_with_abstain_route | `aiPlat-platform/apps/fde/api/query_abstain_citations_routes.py` | ✅ | 自动同步 | 已合入 |
| query_kb_with_abstain | `core/apps/evaluation/query_abstain_citations.py` | ✅ | 自动同步 | 已合入 |
| query_wiki_with_abstain | `core/apps/evaluation/query_abstain_citations.py` | ✅ | 自动同步 | 已合入 |
| pack_retrieve_hits_as_query_response | `core/apps/evaluation/query_abstain_citations.py` | ✅ | 自动同步 | 已合入 |
| evaluate_lv4_fp_gate_route | `aiPlat-platform/apps/fde/api/lv4_false_positive_routes.py` | ✅ | 自动同步 | 已合入 |
| lv4_min_samples | `core/apps/evaluation/lv4_false_positive_gate.py` | ✅ | 自动同步 | 已合入 |
| evaluate_lv4_false_positive | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| Lv4FalsePositiveGateError | `core/apps/evaluation/lv4_false_positive_gate.py` | ✅ | 自动同步 | 已合入 |
| evaluate_lv4_false_positive_gate | `core/apps/evaluation/lv4_false_positive_gate.py` | ✅ | 自动同步 | 已合入 |
| run_lv4_false_positive_gate_suite | `core/apps/evaluation/lv4_false_positive_gate.py` | ✅ | 自动同步 | 已合入 |
| evaluate_lv4_fp_gate | `core/apps/evaluation/lv4_false_positive_gate.py` | ✅ | 自动同步 | 已合入 |
| evaluate_bounded_lv4_auto_close | `core/apps/evaluation/lv4_bounded_auto_close.py` | ✅ | N08 residual 有界 Lv4 auto-close（非全量/非 certified） | 本批 |
| evaluate_bounded_lv4_auto_close_product | `core/apps/evaluation/lv4_bounded_auto_close.py` | ✅ | N08 产品面有界 Lv4 auto-close（low|medium+审批；非 full_action_lv4） | 本批 |
| run_bounded_lv4_auto_close_product_suite | `core/apps/evaluation/lv4_bounded_auto_close.py` | ✅ | N08 产品面 Lv4 auto-close 套件 | 本批 |
| evaluate_bounded_lv4_auto_close_product_gate | `core/apps/evaluation/lv4_bounded_auto_close.py` | ✅ | N08 产品面 Lv4 auto-close 门槛门 | 本批 |
| evaluate_bounded_lv4_auto_close_product | `core/api/core_facade.py` | ✅ | CoreFacade：N08 产品面有界 Lv4 | 本批 |
| run_bounded_lv4_auto_close_product_suite | `core/api/core_facade.py` | ✅ | CoreFacade：N08 产品面套件 | 本批 |
| evaluate_bounded_lv4_auto_close_product_gate | `core/api/core_facade.py` | ✅ | CoreFacade：N08 产品面门槛门 | 本批 |
| run_raw_fact_index_reconcile_suite_route | `aiPlat-platform/apps/fde/api/raw_fact_index_reconcile_routes.py` | ✅ | 自动同步 | 已合入 |
| reconcile_raw_fact_index_route | `aiPlat-platform/apps/fde/api/raw_fact_index_reconcile_routes.py` | ✅ | 自动同步 | 已合入 |
| reconcile_raw_fact_index_chain | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| RawFactIndexReconcileError | `core/apps/evaluation/raw_fact_index_reconcile.py` | ✅ | 自动同步 | 已合入 |
| evaluate_raw_fact_index_reconcile_gate | `core/apps/evaluation/raw_fact_index_reconcile.py` | ✅ | 自动同步 | 已合入 |
| run_raw_fact_index_reconcile_suite | `core/apps/evaluation/raw_fact_index_reconcile.py` | ✅ | 自动同步 | 已合入 |
| reconcile_raw_fact_index | `core/apps/evaluation/raw_fact_index_reconcile.py` | ✅ | 自动同步 | 已合入 |
| validate_query_abstain_citations_route | `aiPlat-platform/apps/fde/api/query_abstain_citations_routes.py` | ✅ | 自动同步 | 已合入 |
| enforce_query_abstain_citations | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| validate_query_abstain_citations | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| QueryAbstainCitationsError | `core/apps/evaluation/query_abstain_citations.py` | ✅ | 自动同步 | 已合入 |
| evaluate_query_abstain_citations_gate | `core/apps/evaluation/query_abstain_citations.py` | ✅ | 自动同步 | 已合入 |
| run_query_abstain_citations_suite | `core/apps/evaluation/query_abstain_citations.py` | ✅ | 自动同步 | 已合入 |
| enforce_abstain_citations | `core/apps/evaluation/query_abstain_citations.py` | ✅ | 自动同步 | 已合入 |
| validate_abstain_citations | `core/apps/evaluation/query_abstain_citations.py` | ✅ | 自动同步 | 已合入 |
| evaluate_constraint_stack_route | `aiPlat-platform/apps/fde/api/constraint_layers_routes.py` | ✅ | 自动同步 | 已合入 |
| evaluate_knowledge_constraint_stack | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| ConstraintLayersError | `core/apps/evaluation/constraint_layers.py` | ✅ | 自动同步 | 已合入 |
| evaluate_constraint_layers_gate | `core/apps/evaluation/constraint_layers.py` | ✅ | 自动同步 | 已合入 |
| run_constraint_layers_suite | `core/apps/evaluation/constraint_layers.py` | ✅ | 自动同步 | 已合入 |
| evaluate_constraint_stack | `core/apps/evaluation/constraint_layers.py` | ✅ | 自动同步 | 已合入 |
| classify_layer | `core/apps/evaluation/constraint_layers.py` | ✅ | 自动同步 | 已合入 |
| record_fact_query_audit_route | `aiPlat-platform/apps/fde/api/fact_query_audit_routes.py` | ✅ | 自动同步 | 已合入 |
| list_fact_query_audit_snapshots | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| record_fact_query_audit_snapshot | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| FactQueryAuditError | `core/apps/evaluation/fact_query_audit.py` | ✅ | 自动同步 | 已合入 |
| evaluate_fact_query_audit_gate | `core/apps/evaluation/fact_query_audit.py` | ✅ | 自动同步 | 已合入 |
| run_fact_query_audit_suite | `core/apps/evaluation/fact_query_audit.py` | ✅ | 自动同步 | 已合入 |
| list_audit_snapshots | `core/apps/evaluation/fact_query_audit.py` | ✅ | 自动同步 | 已合入 |
| record_audit_snapshot | `core/apps/evaluation/fact_query_audit.py` | ✅ | 自动同步 | 已合入 |
| run_deployed_rbac_suite_route | `aiPlat-platform/apps/fde/api/deployed_rbac_routes.py` | ✅ | 自动同步 | 已合入 |
| evaluate_deployed_rbac_permission_route | `aiPlat-platform/apps/fde/api/deployed_rbac_routes.py` | ✅ | 自动同步 | 已合入 |
| evaluate_deployed_rbac_permission | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| load_deployed_rbac_policy | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| DeployedRbacError | `core/apps/evaluation/deployed_rbac_policy.py` | ✅ | 自动同步 | 已合入 |
| evaluate_deployed_rbac_gate | `core/apps/evaluation/deployed_rbac_policy.py` | ✅ | 自动同步 | 已合入 |
| run_deployed_rbac_suite | `core/apps/evaluation/deployed_rbac_policy.py` | ✅ | 自动同步 | 已合入 |
| evaluate_permission | `core/apps/evaluation/deployed_rbac_policy.py` | ✅ | 自动同步 | 已合入 |
| load_deployed_policy | `core/apps/evaluation/deployed_rbac_policy.py` | ✅ | 自动同步 | 已合入 |
| run_record_semantics_suite_route | `aiPlat-platform/apps/fde/api/record_semantics_routes.py` | ✅ | 自动同步 | 已合入 |
| validate_record_semantics_route | `aiPlat-platform/apps/fde/api/record_semantics_routes.py` | ✅ | 自动同步 | 已合入 |
| scan_record_semantics_facts | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| validate_record_transition | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| validate_record_semantics | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| RecordSemanticsError | `core/apps/evaluation/record_semantics.py` | ✅ | 自动同步 | 已合入 |
| evaluate_record_semantics_gate | `core/apps/evaluation/record_semantics.py` | ✅ | 自动同步 | 已合入 |
| run_record_semantics_suite | `core/apps/evaluation/record_semantics.py` | ✅ | 自动同步 | 已合入 |
| scan_ledger_facts | `core/apps/evaluation/record_semantics.py` | ✅ | 自动同步 | 已合入 |
| validate_transition | `core/apps/evaluation/record_semantics.py` | ✅ | 自动同步 | 已合入 |
| validate_record | `core/apps/evaluation/record_semantics.py` | ✅ | 自动同步 | 已合入 |
| evaluate_domain_gold | `core/apps/evaluation/knowledge_gold_eval.py` | ✅ | 自动同步 | 已合入 |
| get_gold_dataset | `core/apps/evaluation/knowledge_gold_eval.py` | ✅ | 自动同步 | 已合入 |
| KnowledgeGoldEvalError | `core/apps/evaluation/knowledge_gold_eval.py` | ✅ | 自动同步 | 已合入 |
| evaluate_knowledge_gold_eval_gate | `core/apps/evaluation/knowledge_gold_eval.py` | ✅ | 自动同步 | 已合入 |
| run_knowledge_gold_eval_suite | `core/apps/evaluation/knowledge_gold_eval.py` | ✅ | 自动同步 | 已合入 |
| run_knowledge_gold_eval_pipeline | `core/apps/evaluation/knowledge_gold_eval.py` | ✅ | 自动同步 | 已合入 |
| register_gold_dataset | `core/apps/evaluation/knowledge_gold_eval.py` | ✅ | 自动同步 | 已合入 |
| WikiRebuildError | `core/apps/evaluation/wiki_rebuild.py` | ✅ | 自动同步 | 已合入 |
| assert_schema_object_types_published | `core/apps/evaluation/object_type_publish.py` | ✅ | 自动同步 | 已合入 |
| list_object_type_versions | `core/apps/evaluation/object_type_publish.py` | ✅ | 自动同步 | 已合入 |
| assert_object_type_publish_role | `core/apps/evaluation/object_type_publish.py` | ✅ | 自动同步 | 已合入 |
| evaluate_wiki_rebuild_gate | `core/apps/evaluation/wiki_rebuild.py` | ✅ | 自动同步 | 已合入 |
| run_wiki_rebuild_suite | `core/apps/evaluation/wiki_rebuild.py` | ✅ | 自动同步 | 已合入 |
| list_wiki_rebuild_pages | `core/apps/evaluation/wiki_rebuild.py` | ✅ | 自动同步 | 已合入 |
| project_facts_to_wiki | `core/apps/evaluation/wiki_rebuild.py` | ✅ | 自动同步 | 已合入 |
| evaluate_object_type_publish_gate | `core/apps/evaluation/object_type_publish.py` | ✅ | 自动同步 | 已合入 |
| run_object_type_publish_suite | `core/apps/evaluation/object_type_publish.py` | ✅ | 自动同步 | 已合入 |
| get_published_object_type | `core/apps/evaluation/object_type_publish.py` | ✅ | 自动同步 | 已合入 |
| transition_object_type | `core/apps/evaluation/object_type_publish.py` | ✅ | 自动同步 | 已合入 |
| submit_object_type_draft | `core/apps/evaluation/object_type_publish.py` | ✅ | 自动同步 | 已合入 |
| bulk_transition_object_types | `core/apps/evaluation/object_type_publish.py` | ✅ | N02 residual 多租户批量转换（非 certified） | 本批 |
| bulk_transition_object_types_product | `core/apps/evaluation/object_type_publish.py` | ✅ | N02 产品面多租户批量转换（无 env；非 certified） | 本批 |
| run_bulk_portal_product_suite | `core/apps/evaluation/object_type_publish.py` | ✅ | N02 产品面 bulk 套件 | 本批 |
| evaluate_bulk_portal_product_gate | `core/apps/evaluation/object_type_publish.py` | ✅ | N02 产品面 bulk 门槛门 | 本批 |
| bulk_transition_object_types_product | `core/api/core_facade.py` | ✅ | CoreFacade：N02 产品面 bulk | 本批 |
| run_bulk_portal_product_suite | `core/api/core_facade.py` | ✅ | CoreFacade：N02 产品面 bulk 套件 | 本批 |
| evaluate_bulk_portal_product_gate | `core/api/core_facade.py` | ✅ | CoreFacade：N02 产品面 bulk 门槛门 | 本批 |
| apply_published_seed_authority | `core/apps/evaluation/object_type_publish.py` | ✅ | N02 residual published-over-seed 权威覆盖（非全量替换/非 certified） | 本批 |
| list_object_type_seed_catalog | `core/apps/evaluation/object_type_publish.py` | ✅ | N02 产品面 workspace_seeds ObjectType 种子目录（只读） | 本批 |
| apply_published_seed_authority_product | `core/apps/evaluation/object_type_publish.py` | ✅ | N02 产品面 published-over-seed（无 env；写前 auto-backup；非 complete/非 certified） | 本批 |
| backup_seed_authority_snapshot | `core/apps/evaluation/object_type_publish.py` | ✅ | N02 产品面 allowlist 权威镜像 backup | 本批 |
| list_seed_authority_backups | `core/apps/evaluation/object_type_publish.py` | ✅ | N02 产品面 allowlist 权威备份列表（有界） | 本批 |
| restore_seed_authority_snapshot | `core/apps/evaluation/object_type_publish.py` | ✅ | N02 产品面 allowlist 权威镜像 restore | 本批 |
| backup_knowledge_seed_authority_snapshot | `core/api/core_facade.py` | ✅ | CoreFacade：N02 产品面 seed authority backup | 本批 |
| list_knowledge_seed_authority_backups | `core/api/core_facade.py` | ✅ | CoreFacade：N02 产品面 seed authority backups | 本批 |
| restore_knowledge_seed_authority_snapshot | `core/api/core_facade.py` | ✅ | CoreFacade：N02 产品面 seed authority restore | 本批 |
| run_seed_authority_product_suite | `core/apps/evaluation/object_type_publish.py` | ✅ | N02 产品面种子权威套件 | 本批 |
| evaluate_seed_authority_product_gate | `core/apps/evaluation/object_type_publish.py` | ✅ | N02 产品面种子权威门槛门 | 本批 |
| list_knowledge_object_type_seed_catalog | `core/api/core_facade.py` | ✅ | CoreFacade：N02 产品面种子目录 | 本批 |
| apply_published_seed_authority_product | `core/api/core_facade.py` | ✅ | CoreFacade：N02 产品面种子权威 | 本批 |
| run_seed_authority_product_suite | `core/api/core_facade.py` | ✅ | CoreFacade：N02 产品面种子套件 | 本批 |
| evaluate_seed_authority_product_gate | `core/api/core_facade.py` | ✅ | CoreFacade：N02 产品面种子门槛门 | 本批 |
| ObjectSetFilterError | `core/apps/evaluation/object_set.py` | ✅ | 自动同步 | 已合入 |
| allowed_reviewer_roles | `core/apps/evaluation/fact_state_machine.py` | ✅ | 自动同步 | 已合入 |
| require_unified_query_route | `core/harness/knowledge_pipeline/fact_ledger.py` | ✅ | 自动同步 | 已合入 |
| unified_query_gateway_routes | `core/harness/knowledge_pipeline/fact_ledger.py` | ✅ | 自动同步 | 已合入 |
| evaluate_fact_unified_query_gateway_gate | `core/api/core_facade.py` | ✅ | N06 统一 Gateway 门槛门 Facade | 本批 |
| materials_chat_to_f1_envelope | `core/harness/knowledge_pipeline/fact_ledger.py` | ✅ | N06 MaterialsChat→F.1 映射 | 本批 |
| graphrag_to_f1_envelope | `core/harness/knowledge_pipeline/fact_ledger.py` | ✅ | N06 GraphRAG→F.1 映射 | 本批 |
| fact_ledger_run_unified_query_gateway_suite | `core/api/core_facade.py` | ✅ | N06 统一 Gateway 套件 Facade | 本批 |
| fact_ledger_unified_query_gateway | `core/api/core_facade.py` | ✅ | N06 统一 Gateway Facade | 本批 |
| evaluate_unified_query_gateway_gate | `core/apps/evaluation/fact_ledger_gateway_gates.py` | ✅ | N06 统一 Gateway 门槛门（F2-173） | 本批 |
| run_unified_query_gateway_suite | `core/harness/knowledge_pipeline/fact_ledger.py` | ✅ | N06 统一 Gateway 套件 | 本批 |
| unified_query_gateway | `core/harness/knowledge_pipeline/fact_ledger.py` | ✅ | N06 fact/object_set→F.1 | 本批 |
| evaluate_claim_status_write_gate | `core/apps/evaluation/fact_state_machine.py` | ✅ | N03 Claim 状态写门槛门；certified 恒 false | 本批 |
| run_claim_status_write_suite | `core/apps/evaluation/fact_state_machine.py` | ✅ | N03 Claim 状态写套件；certified 恒 false | 本批 |
| evaluate_action_policy_audit_gate | `core/harness/ontology_engine/action_registry.py` | ✅ | N08 Policy/Audit 门槛门；certified 恒 false | 本批 |
| run_action_policy_audit_suite | `core/harness/ontology_engine/action_registry.py` | ✅ | N08 Policy/Approval/Audit 套件；certified 恒 false | 本批 |
| action_kill_switch_active | `core/harness/ontology_engine/action_registry.py` | ✅ | N08 全局动作急停 | 本批 |
| evaluate_migration_cutover_auth_gate | `core/apps/evaluation/knowledge_migration.py` | ✅ | N11/N14 切写授权门槛门；certified 恒 false | 本批 |
| run_migration_cutover_auth_suite | `core/apps/evaluation/knowledge_migration.py` | ✅ | N11/N14 切写授权套件；certified 恒 false | 本批 |
| authorize_migration_cutover | `core/apps/evaluation/knowledge_migration.py` | ✅ | N11/N14 作业级切写授权 | 本批 |
| request_write_cutover | `core/apps/evaluation/knowledge_migration.py` | ✅ | N11/N14 请求切写阶段（须已授权） | 本批 |
| revoke_migration_cutover | `core/apps/evaluation/knowledge_migration.py` | ✅ | N11/N14 撤销切写授权 | 本批 |
| attest_production_cutover_readiness | `core/apps/evaluation/knowledge_migration.py` | ✅ | N11/N14 residual 生产就绪回执（非 certified） | 本批 |
| llm_judge_object_equiv_product | `core/apps/evaluation/knowledge_gold_eval.py` | ✅ | N10 产品面 LLM object 等价（默认可用；非准确率） | 本批 |
| run_llm_judge_product_suite | `core/apps/evaluation/knowledge_gold_eval.py` | ✅ | N10 产品面 LLM judge 套件 | 本批 |
| evaluate_llm_judge_product_gate | `core/apps/evaluation/knowledge_gold_eval.py` | ✅ | N10 产品面 LLM judge 门槛门 | 本批 |
| llm_judge_object_equiv_product | `core/api/core_facade.py` | ✅ | CoreFacade：N10 产品面 LLM judge | 本批 |
| run_llm_judge_product_suite | `core/api/core_facade.py` | ✅ | CoreFacade：N10 产品面套件 | 本批 |
| evaluate_llm_judge_product_gate | `core/api/core_facade.py` | ✅ | CoreFacade：N10 产品面门槛门 | 本批 |
| attest_production_cutover_readiness_product | `core/apps/evaluation/knowledge_migration.py` | ✅ | N11/N14 产品面生产就绪回执（默认可用；非 certified） | 本批 |
| run_production_attest_product_suite | `core/apps/evaluation/knowledge_migration.py` | ✅ | N11/N14 产品面生产就绪套件 | 本批 |
| evaluate_production_attest_product_gate | `core/apps/evaluation/knowledge_migration.py` | ✅ | N11/N14 产品面生产就绪门槛门 | 本批 |
| attest_knowledge_production_cutover_readiness_product | `core/api/core_facade.py` | ✅ | CoreFacade：N11/N14 产品面生产就绪 | 本批 |
| run_knowledge_production_attest_product_suite | `core/api/core_facade.py` | ✅ | CoreFacade：N11/N14 产品面套件 | 本批 |
| evaluate_knowledge_production_attest_product_gate | `core/api/core_facade.py` | ✅ | CoreFacade：N11/N14 产品面门槛门 | 本批 |
| evaluate_role_action_matrix_gate | `core/policy/graph_abox_acl.py` | ✅ | N07/N22 角色×动作轴门槛门；certified 恒 false | 本批 |
| run_role_action_matrix_suite | `core/policy/graph_abox_acl.py` | ✅ | N07/N22 角色×动作轴套件；certified 恒 false | 本批 |
| role_action_allowed | `core/policy/graph_abox_acl.py` | ✅ | N07/N22 角色×动作允许检查 | 本批 |
| load_role_action_matrix | `core/policy/graph_abox_acl.py` | ✅ | N07/N22 角色×动作矩阵加载 | 本批 |
| evaluate_object_set_filter_gate | `core/apps/evaluation/object_set.py` | ✅ | N07/N22 嵌套 filter 门槛门；certified 恒 false | 本批 |
| run_object_set_filter_suite | `core/apps/evaluation/object_set.py` | ✅ | N07/N22 嵌套 filter 套件；certified 恒 false | 本批 |
| match_filter_expr | `core/apps/evaluation/object_set.py` | ✅ | N07/N22 ObjectSet 嵌套 filter 匹配 | 本批 |
| evaluate_object_set_where_expr_product | `core/apps/evaluation/object_set.py` | ✅ | N07/N22 产品面有界 $expr/$where 回执（默认可用；非 certified） | 本批 |
| run_object_set_where_expr_product_suite | `core/apps/evaluation/object_set.py` | ✅ | N07/N22 产品面 where/expr 套件 | 本批 |
| evaluate_object_set_where_expr_product_gate | `core/apps/evaluation/object_set.py` | ✅ | N07/N22 产品面 where/expr 门槛门 | 本批 |
| evaluate_reviewer_rbac_gate | `core/apps/evaluation/fact_state_machine.py` | ✅ | N04/N12 reviewer 角色门槛门；certified 恒 false | 本批 |
| run_reviewer_rbac_suite | `core/apps/evaluation/fact_state_machine.py` | ✅ | N04/N12 reviewer 角色门套件；certified 恒 false | 本批 |
| assert_reviewer_role | `core/apps/evaluation/fact_state_machine.py` | ✅ | N04/N12 publish 角色校验 | 本批 |
| transition_claim_status | `core/apps/evaluation/fact_state_machine.py` | ✅ | N03 Claim 状态写路径；certified 恒 false | 本批 |
| evaluate_fact_datasource_connector_matrix_gate | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_run_datasource_connector_matrix_suite | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| ensure_datasource_raw_connector | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| get_datasource_raw_connector_matrix | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| evaluate_datasource_connector_matrix_gate | `core/harness/knowledge_pipeline/fact_ledger.py` | ✅ | 自动同步 | 已合入 |
| run_datasource_connector_matrix_suite | `core/harness/knowledge_pipeline/fact_ledger.py` | ✅ | 自动同步 | 已合入 |
| require_datasource_raw_connector | `core/harness/ontology_engine/data_source.py` | ✅ | 自动同步 | 已合入 |
| probe_vendor_driver | `core/harness/ontology_engine/data_source.py` | ✅ | 本批 | N01 vendor 软探测 |
| datasource_vendor_driver_matrix | `core/harness/ontology_engine/data_source.py` | ✅ | 本批 | N01 vendor 矩阵 |
| run_datasource_vendor_matrix_suite | `core/harness/knowledge_pipeline/fact_ledger.py` | ✅ | 本批 | N01 vendor 套件 |
| evaluate_datasource_vendor_matrix_gate | `core/harness/knowledge_pipeline/fact_ledger.py` | ✅ | 本批 | N01 vendor 门槛门 |
| get_datasource_vendor_driver_matrix | `core/api/core_facade.py` | ✅ | 本批 | Facade vendor 矩阵 |
| probe_datasource_vendor_driver | `core/api/core_facade.py` | ✅ | 本批 | Facade vendor 探测 |
| fact_ledger_run_datasource_vendor_matrix_suite | `core/api/core_facade.py` | ✅ | 本批 | Facade vendor 套件 |
| evaluate_fact_datasource_vendor_matrix_gate | `core/api/core_facade.py` | ✅ | 本批 | Facade vendor 门槛门 |
| evaluate_datasource_raw_gate | `core/harness/knowledge_pipeline/fact_ledger.py` | ✅ | 自动同步 | 已合入 |
| datasource_require_raw_ingest_enabled | `core/harness/ontology_engine/data_source.py` | ✅ | 自动同步 | 已合入 |
| get_graph_h1_policy | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| list_graph_h1_policies | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| list_h1_policies | `core/policy/graph_abox_acl.py` | ✅ | 自动同步 | 已合入 |
| apply_h1_policy | `core/policy/graph_abox_acl.py` | ✅ | 自动同步 | 已合入 |
| apply_graph_h1_policy | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| entity_acl_to_h1 | `core/policy/graph_abox_acl.py` | ✅ | 自动同步 | 已合入 |
| list_masked_properties | `core/policy/graph_abox_acl.py` | ✅ | 自动同步 | 已合入 |
| match_abox_condition | `core/policy/graph_abox_acl.py` | ✅ | 自动同步 | 已合入 |
| preview_graph_abox_acl | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| preview_abox_acl | `core/policy/graph_abox_acl.py` | ✅ | 自动同步 | 已合入 |
| remove_graph_field_acl | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| remove_graph_entity_acl | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| remove_field_acl | `core/policy/graph_abox_acl.py` | ✅ | 自动同步 | 已合入 |
| remove_entity_acl | `core/policy/graph_abox_acl.py` | ✅ | 自动同步 | 已合入 |
| _redact_suggestion_fields | `core/harness/knowledge/knowledge_ontology.py` | ✅ | 自动同步 | 已合入 |
|_redact_owl_abox_triples | `core/harness/knowledge/knowledge_ontology.py` | ✅ | 自动同步 | 已合入 |
|_apply_field_acl_to_results | `core/harness/syscalls/retrieval.py` | ✅ | 自动同步 | 已合入 |
| slo_snapshot_route | `aiPlat-platform/apps/fde/api/slo_routes.py` | ✅ | 自动同步 | 已合入 |
| evaluate_full_certification_route | `aiPlat-platform/apps/fde/api/conformance_pack_routes.py` | ✅ | 自动同步 | 已合入 |
| evaluate_full_ready_gate_route | `aiPlat-platform/apps/fde/api/conformance_pack_routes.py` | ✅ | 自动同步 | 已合入 |
| evaluate_pilot_operational_certification_route | `aiPlat-platform/apps/fde/api/conformance_pack_routes.py` | ✅ | 自动同步 | 已合入 |
| evaluate_operational_ready_gate_route | `aiPlat-platform/apps/fde/api/conformance_pack_routes.py` | ✅ | 自动同步 | 已合入 |
| evaluate_pilot_extended_certification_route | `aiPlat-platform/apps/fde/api/conformance_pack_routes.py` | ✅ | 自动同步 | 已合入 |
| evaluate_extended_ready_gate_route | `aiPlat-platform/apps/fde/api/conformance_pack_routes.py` | ✅ | 自动同步 | 已合入 |
| evaluate_pilot_core_certification_route | `aiPlat-platform/apps/fde/api/conformance_pack_routes.py` | ✅ | 自动同步 | 已合入 |
| evaluate_core_ready_gate_route | `aiPlat-platform/apps/fde/api/conformance_pack_routes.py` | ✅ | 自动同步 | 已合入 |
| DomainRouter.default_label | `core/harness/knowledge/domain_router.py` | ✅ | 自动同步 | 已合入 |
| DomainRouter.default_module_id | `core/harness/knowledge/domain_router.py` | ✅ | 自动同步 | 已合入 |
| DomainRouter.default_workspace_id | `core/harness/knowledge/domain_router.py` | ✅ | 自动同步 | 已合入 |
| DomainRouter.default_view_name | `core/harness/knowledge/domain_router.py` | ✅ | 自动同步 | 已合入 |
| DomainRouter.default_session | `core/harness/knowledge/domain_router.py` | ✅ | 自动同步 | 已合入 |
| DomainRouter.default_profile | `core/harness/knowledge/domain_router.py` | ✅ | 自动同步 | 已合入 |
| DomainRouter.default_collection | `core/harness/knowledge/domain_router.py` | ✅ | 自动同步 | 已合入 |
| DomainRouter.default_tenant | `core/harness/knowledge/domain_router.py` | ✅ | 自动同步 | 已合入 |
| DomainRouter.system_domain | `core/harness/knowledge/domain_router.py` | ✅ | 自动同步 | 已合入 |
| DomainRouter.data_gov_domain | `core/harness/knowledge/domain_router.py` | ✅ | 自动同步 | 已合入 |
| DomainRouter.it_ops_domain | `core/harness/knowledge/domain_router.py` | ✅ | 自动同步 | 已合入 |
| DomainRouter.default_kb_domain | `core/harness/knowledge/domain_router.py` | ✅ | 自动同步 | 已合入 |
| DomainRouter.knowledge_atom_domain | `core/harness/knowledge/domain_router.py` | ✅ | 自动同步 | 已合入 |
| evaluate_unified_audit_bus_gate_route | `aiPlat-platform/apps/fde/api/unified_audit_routes.py` | ✅ | 自动同步 | 已合入 |
| run_unified_audit_bus_suite_route | `aiPlat-platform/apps/fde/api/unified_audit_routes.py` | ✅ | 自动同步 | 已合入 |
| materialize_unified_audit_route | `aiPlat-platform/apps/fde/api/unified_audit_routes.py` | ✅ | 自动同步 | 已合入 |
| append_unified_audit_route | `aiPlat-platform/apps/fde/api/unified_audit_routes.py` | ✅ | 自动同步 | 已合入 |
| list_unified_audit_bus_route | `aiPlat-platform/apps/fde/api/unified_audit_routes.py` | ✅ | 自动同步 | 已合入 |
| evaluate_fact_unified_audit_bus_gate | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| run_fact_unified_audit_bus_suite | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| materialize_fact_unified_audit_bus | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| list_fact_unified_audit_bus_events | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| append_fact_unified_audit_event | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| evaluate_unified_audit_bus_gate | `core/apps/evaluation/unified_audit_bus.py` | ✅ | 自动同步 | 已合入 |
| run_unified_audit_bus_suite | `core/apps/evaluation/unified_audit_bus.py` | ✅ | 自动同步 | 已合入 |
| materialize_unified_audit_from_view | `core/apps/evaluation/unified_audit_bus.py` | ✅ | 自动同步 | 已合入 |
| list_unified_audit_bus_events | `core/apps/evaluation/unified_audit_bus.py` | ✅ | 自动同步 | 已合入 |
| evaluate_unified_audit_gate_route | `aiPlat-platform/apps/fde/api/unified_audit_routes.py` | ✅ | 自动同步 | 已合入 |
| run_unified_audit_suite_route | `aiPlat-platform/apps/fde/api/unified_audit_routes.py` | ✅ | 自动同步 | 已合入 |
| list_unified_audit_route | `aiPlat-platform/apps/fde/api/unified_audit_routes.py` | ✅ | 自动同步 | 已合入 |
| evaluate_fact_unified_audit_view_gate | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| run_fact_unified_audit_view_suite | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| list_fact_unified_audit_events | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| evaluate_unified_audit_view_gate | `core/apps/evaluation/unified_audit_view.py` | ✅ | 自动同步 | 已合入 |
| run_unified_audit_view_suite | `core/apps/evaluation/unified_audit_view.py` | ✅ | 自动同步 | 已合入 |
| list_action_executions | `core/harness/infrastructure/action_execution.py` | ✅ | 自动同步 | 已合入 |
| list_package_versions | `core/apps/evaluation/ontology_package.py` | ✅ | 自动同步 | 已合入 |
| evaluate_restore_approval_gate_route | `aiPlat-platform/apps/fde/api/revision_restore_routes.py` | ✅ | 自动同步 | 已合入 |
| run_restore_approval_suite_route | `aiPlat-platform/apps/fde/api/revision_restore_routes.py` | ✅ | 自动同步 | 已合入 |
| list_revision_action_bridges_route | `aiPlat-platform/apps/fde/api/revision_restore_routes.py` | ✅ | 自动同步 | 已合入 |
| list_revision_audit_route | `aiPlat-platform/apps/fde/api/revision_restore_routes.py` | ✅ | 自动同步 | 已合入 |
| reject_revision_restore_route | `aiPlat-platform/apps/fde/api/revision_restore_routes.py` | ✅ | 自动同步 | 已合入 |
| approve_revision_restore_route | `aiPlat-platform/apps/fde/api/revision_restore_routes.py` | ✅ | 自动同步 | 已合入 |
| request_revision_restore_route | `aiPlat-platform/apps/fde/api/revision_restore_routes.py` | ✅ | 自动同步 | 已合入 |
| list_revision_restore_requests_route | `aiPlat-platform/apps/fde/api/revision_restore_routes.py` | ✅ | 自动同步 | 已合入 |
| evaluate_fact_revision_action_bridge_gate | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_run_revision_action_bridge_suite | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_list_revision_action_bridges | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| evaluate_fact_restore_approval_gate | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_run_restore_approval_suite | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_reject_revision_restore | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_approve_revision_restore | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_list_revision_restore_requests | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_request_revision_restore | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| evaluate_fact_revision_audit_gate | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_run_revision_audit_suite | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_list_revision_audit | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| evaluate_fact_revision_restore_gate | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_run_revision_restore_suite | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_restore_source_at_revision | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_restore_claim_at_revision | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_restore_fact_at_revision | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| evaluate_fact_source_revision_gate | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_run_source_revision_suite | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_diff_source_revisions | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_get_source_at_revision | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_list_source_revisions | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| evaluate_fact_claim_revision_gate | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_run_claim_revision_suite | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_diff_claim_revisions | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_get_claim_at_revision | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_list_claim_revisions | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| evaluate_fact_revision_ledger_gate | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_run_fact_revision_suite | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_diff_revisions | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_get_at_revision | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_list_revisions | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| evaluate_fact_datasource_raw_gate | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_run_datasource_raw_suite | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_ingest_datasource_raw | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| evaluate_fact_cross_tenant_gate | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| evaluate_fact_gateway_contract_gate | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_read_raw_bytes | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| run_claim_evidence_suite | `core/harness/knowledge_pipeline/fact_ledger.py` | ✅ | N03 Claim 证据套件；certified 恒 false | 本批 |
| evaluate_claim_evidence_gate | `core/harness/knowledge_pipeline/fact_ledger.py` | ✅ | N03 Claim 证据门槛门；certified 恒 false | 本批 |
| fact_ledger_run_claim_evidence_suite | `core/api/core_facade.py` | ✅ | Facade 包装 N03 套件 | 本批 |
| evaluate_fact_claim_evidence_gate | `core/api/core_facade.py` | ✅ | Facade 包装 N03 门槛门 | 本批 |
| validate_fact_state_sequence_route | `aiPlat-platform/apps/fde/api/fact_state_routes.py` | ✅ | 自动同步 | 已合入 |
| validate_sequence | `core/apps/evaluation/fact_state_machine.py` | ✅ | 自动同步 | 已合入 |
| evaluate_fact_state_gate_route | `aiPlat-platform/apps/fde/api/fact_state_routes.py` | ✅ | 自动同步 | 已合入 |
| transition_claim_status_route | `aiPlat-platform/apps/fde/api/fact_state_routes.py` | ✅ | 自动同步 | 已合入 |
| transition_fact_lifecycle_route | `aiPlat-platform/apps/fde/api/fact_state_routes.py` | ✅ | 自动同步 | 已合入 |
| transition_fact_review_route | `aiPlat-platform/apps/fde/api/fact_state_routes.py` | ✅ | 自动同步 | 已合入 |
| FactLedger.get_fact | `core/harness/knowledge_pipeline/fact_ledger.py` | ✅ | 自动同步 | 已合入 |
| list_fact_transitions | `core/apps/evaluation/fact_state_machine.py` | ✅ | 自动同步 | 已合入 |
| dump_machines | `core/apps/evaluation/fact_state_machine.py` | ✅ | 自动同步 | 已合入 |
| evaluate_fact_state_gate | `core/apps/evaluation/fact_state_machine.py` | ✅ | 自动同步 | 已合入 |
| transition_claim_status_pure | `core/apps/evaluation/fact_state_machine.py` | ✅ | 自动同步 | 已合入 |
| transition_fact_lifecycle | `core/apps/evaluation/fact_state_machine.py` | ✅ | 自动同步 | 已合入 |
| transition_fact_review | `core/apps/evaluation/fact_state_machine.py` | ✅ | 自动同步 | 已合入 |
| evaluate_source_policy_gate_route | `aiPlat-platform/apps/fde/api/source_policy_routes.py` | ✅ | 自动同步 | 已合入 |
| adjudicate_conflict_route | `aiPlat-platform/apps/fde/api/source_policy_routes.py` | ✅ | 自动同步 | 已合入 |
| scan_conflicts_route | `aiPlat-platform/apps/fde/api/source_policy_routes.py` | ✅ | 自动同步 | 已合入 |
| list_open_conflicts_route | `aiPlat-platform/apps/fde/api/source_policy_routes.py` | ✅ | 自动同步 | 已合入 |
| get_source_policy_route | `aiPlat-platform/apps/fde/api/source_policy_routes.py` | ✅ | 自动同步 | 已合入 |
| register_source_policy_route | `aiPlat-platform/apps/fde/api/source_policy_routes.py` | ✅ | 自动同步 | 已合入 |
| evaluate_source_policy_gate | `core/apps/evaluation/source_policy.py` | ✅ | 自动同步 | 已合入 |
| assert_publish_allowed | `core/apps/evaluation/source_policy.py` | ✅ | 自动同步 | 已合入 |
| adjudicate_conflict | `core/apps/evaluation/source_policy.py` | ✅ | 自动同步 | 已合入 |
| scan_and_record_conflicts | `core/apps/evaluation/source_policy.py` | ✅ | 自动同步 | 已合入 |
| record_conflict | `core/apps/evaluation/source_policy.py` | ✅ | 自动同步 | 已合入 |
| detect_object_conflicts | `core/apps/evaluation/source_policy.py` | ✅ | 自动同步 | 已合入 |
| get_source_policy | `core/apps/evaluation/source_policy.py` | ✅ | 自动同步 | 已合入 |
| register_source_policy | `core/apps/evaluation/source_policy.py` | ✅ | 自动同步 | 已合入 |
| evaluate_implementer_semantics_gate_route | `aiPlat-platform/apps/fde/api/implementer_semantics_routes.py` | ✅ | 自动同步 | 已合入 |
| run_implementer_semantics_route | `aiPlat-platform/apps/fde/api/implementer_semantics_routes.py` | ✅ | 自动同步 | 已合入 |
| evaluate_implementer_semantics_gate | `core/apps/evaluation/implementer_semantics.py` | ✅ | 自动同步 | 已合入 |
| run_implementer_semantics_suite | `core/apps/evaluation/implementer_semantics.py` | ✅ | 自动同步 | 已合入 |
| default_catalog_path | `core/apps/evaluation/conformance_pack.py` | ✅ | 自动同步 | 已合入 |
| evaluate_conformance_gate_route | `aiPlat-platform/apps/fde/api/conformance_pack_routes.py` | ✅ | 自动同步 | 已合入 |
| get_conformance_pack_route | `aiPlat-platform/apps/fde/api/conformance_pack_routes.py` | ✅ | 自动同步 | 已合入 |
| load_conformance_catalog | `core/apps/evaluation/conformance_pack.py` | ✅ | 自动同步 | 已合入 |
| sufficient_freeze_missing | `core/apps/evaluation/conformance_pack.py` | ✅ | Phase2 sufficient freeze 缺失旗列举（≠certified） | 本批 |
| evaluate_conformance_gate | `core/apps/evaluation/conformance_pack.py` | ✅ | 自动同步 | 已合入 |
| build_conformance_pack | `core/apps/evaluation/conformance_pack.py` | ✅ | 自动同步 | 已合入 |
| write_knowledge_migration_store | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| write_store_record | `core/apps/evaluation/knowledge_migration.py` | ✅ | 自动同步 | 已合入 |
| start_knowledge_migration_route | `aiPlat-platform/apps/fde/api/knowledge_migration_routes.py` | ✅ | 自动同步 | 已合入 |
| list_knowledge_migration_events | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| rollback_drill_knowledge_migration | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| set_knowledge_migration_read_pointer | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| reconcile_knowledge_migration | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| dual_write_knowledge_migration | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| get_knowledge_migration | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| start_knowledge_migration | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| list_migration_events | `core/apps/evaluation/knowledge_migration.py` | ✅ | 自动同步 | 已合入 |
| record_rollback_drill | `core/apps/evaluation/knowledge_migration.py` | ✅ | 自动同步 | 已合入 |
| set_read_pointer | `core/apps/evaluation/knowledge_migration.py` | ✅ | 自动同步 | 已合入 |
| reconcile_migration | `core/apps/evaluation/knowledge_migration.py` | ✅ | 自动同步 | 已合入 |
| dual_write_record | `core/apps/evaluation/knowledge_migration.py` | ✅ | 自动同步 | 已合入 |
| get_migration_job | `core/apps/evaluation/knowledge_migration.py` | ✅ | 自动同步 | 已合入 |
| start_migration_job | `core/apps/evaluation/knowledge_migration.py` | ✅ | 自动同步 | 已合入 |
| publish_confidence_calibration_route | `aiPlat-platform/apps/fde/api/confidence_calibration_routes.py` | ✅ | 自动同步 | 已合入 |
| resolve_max_confidence | `core/apps/evaluation/confidence_calibration.py` | ✅ | 自动同步 | 已合入 |
| evaluate_calibration_gate | `core/apps/evaluation/confidence_calibration.py` | ✅ | 自动同步 | 已合入 |
| validate_calibration_report | `core/apps/evaluation/confidence_calibration.py` | ✅ | 自动同步 | 已合入 |
| get_calibration_report | `core/apps/evaluation/confidence_calibration.py` | ✅ | 自动同步 | 已合入 |
| publish_calibration_report | `core/apps/evaluation/confidence_calibration.py` | ✅ | 自动同步 | 已合入 |
| compute_ece_from_samples | `core/apps/evaluation/confidence_calibration.py` | ✅ | N13 residual 样本 ECE/Brier（非 certified） | 本批 |
| compute_ece_from_samples_product | `core/apps/evaluation/confidence_calibration.py` | ✅ | N13 产品面样本 ECE/Brier（默认可用；非 certified） | 本批 |
| run_ece_train_product_suite | `core/apps/evaluation/confidence_calibration.py` | ✅ | N13 产品面 ECE 训练套件 | 本批 |
| evaluate_ece_train_product_gate | `core/apps/evaluation/confidence_calibration.py` | ✅ | N13 产品面 ECE 训练门槛门 | 本批 |
| compute_content_hash | `core/apps/evaluation/ontology_package.py` | ✅ | 自动同步 | 已合入 |
| satisfies_version_constraint | `core/apps/evaluation/ontology_package.py` | ✅ | 自动同步 | 已合入 |
| publish_ontology_package_route | `aiPlat-platform/apps/fde/api/ontology_package_routes.py` | ✅ | 自动同步 | 已合入 |
| rollback_package | `core/apps/evaluation/ontology_package.py` | ✅ | 自动同步 | 已合入 |
| check_dependency_lock | `core/apps/evaluation/ontology_package.py` | ✅ | 自动同步 | 已合入 |
| validate_package | `core/apps/evaluation/ontology_package.py` | ✅ | 自动同步 | 已合入 |
| get_package | `core/apps/evaluation/ontology_package.py` | ✅ | 自动同步 | 已合入 |
| publish_package | `core/apps/evaluation/ontology_package.py` | ✅ | 自动同步 | 已合入 |
| LinkTraverseRequest | `core/apps/evaluation/link_traverse.py` | ✅ | 自动同步 | 已合入 |
| traverse_links_route | `aiPlat-platform/apps/fde/api/link_traverse_routes.py` | ✅ | 自动同步 | 已合入 |
| query_object_set_route | `aiPlat-platform/apps/fde/api/object_set_routes.py` | ✅ | 自动同步 | 已合入 |
| query_object_set | `core/apps/evaluation/object_set.py` | ✅ | 自动同步 | 已合入 |
| ObjectSetRequest | `core/apps/evaluation/object_set.py` | ✅ | 自动同步 | 已合入 |
| read_model_collections | `core/harness/knowledge/wiki_read_model.py` | ✅ | 自动同步 | 已合入 |
| wiki_manual_write_break_glass | `core/harness/knowledge/wiki_read_model.py` | ✅ | 自动同步 | 已合入 |
| WikiManualWriteDenied | `core/harness/knowledge/wiki_read_model.py` | ✅ | 自动同步 | 已合入 |
| invoke_function_route | `aiPlat-platform/apps/fde/api/function_routes.py` | ✅ | 自动同步 | 已合入 |
| priority_hint | `core/harness/infrastructure/builtin_functions.py` | ✅ | 自动同步 | 已合入 |
| register_builtin_functions | `core/harness/infrastructure/function_registry.py` | ✅ | 自动同步 | 已合入 |
| get_function_registry | `core/harness/infrastructure/function_registry.py` | ✅ | 自动同步 | 已合入 |
| FunctionRegistry | `core/harness/infrastructure/function_registry.py` | ✅ | 自动同步 | 已合入 |
| FunctionContractModel | `core/harness/infrastructure/function_contract.py` | ✅ | 自动同步 | 已合入 |
| check_interface_compatibility_route | `aiPlat-platform/apps/fde/api/interface_routes.py` | ✅ | 自动同步 | 已合入 |
| check_interface_compatibility | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| register_builtin_interfaces | `core/harness/infrastructure/interface_registry.py` | ✅ | 自动同步 | 已合入 |
| get_interface_registry | `core/harness/infrastructure/interface_registry.py` | ✅ | 自动同步 | 已合入 |
| InterfaceRegistry | `core/harness/infrastructure/interface_registry.py` | ✅ | 自动同步 | 已合入 |
| InterfaceContractModel | `core/harness/infrastructure/interface_contract.py` | ✅ | 自动同步 | 已合入 |
| ObjectQueryTool | `core/apps/tools/knowledge_agent_tools.py` | ✅ | 自动同步 | 已合入 |
| FunctionCallTool | `core/apps/tools/knowledge_agent_tools.py` | ✅ | 自动同步 | 已合入 |
| LinkTraverseTool | `core/apps/tools/knowledge_agent_tools.py` | ✅ | 自动同步 | 本批 |
| ObjectSetAggregateTool | `core/apps/tools/knowledge_agent_tools.py` | ✅ | 自动同步 | 本批 |
| ActionExecuteTool | `core/apps/tools/knowledge_agent_tools.py` | ✅ | 自动同步 | 本批 |
| execute_action | `core/api/core_facade.py` | ✅ | 自动同步 | 本批 |
| record_slo_sample | `core/apps/evaluation/slo_telemetry.py` | ✅ | 自动同步 | 本批 |
| get_slo_snapshot | `core/apps/evaluation/slo_telemetry.py` | ✅ | 自动同步 | 本批 |
| evaluate_slo_wiring_gate | `core/apps/evaluation/slo_telemetry.py` | ✅ | 自动同步 | 本批 |
| evaluate_slo_attainment_window | `core/apps/evaluation/slo_telemetry.py` | ✅ | SLO 达标窗口（≠certified） | 本批 |
| evaluate_knowledge_slo_attainment_window | `core/api/core_facade.py` | ✅ | Facade 达标窗口入口 | 本批 |
| evaluate_slo_alert_candidates | `core/apps/evaluation/slo_telemetry.py` | ✅ | SLO residual 告警候选（非投递/非 certified） | 本批 |
| evaluate_slo_alert_candidates_product | `core/apps/evaluation/slo_telemetry.py` | ✅ | SLO 产品面告警候选（默认可用；非投递/非 certified） | 本批 |
| run_slo_alert_product_suite | `core/apps/evaluation/slo_telemetry.py` | ✅ | SLO 产品面告警套件 | 本批 |
| evaluate_slo_alert_product_gate | `core/apps/evaluation/slo_telemetry.py` | ✅ | SLO 产品面告警门槛门 | 本批 |
| build_ops_console_snapshot | `core/apps/evaluation/ops_console.py` | ✅ | N24 residual 运维台薄壳（非全量/非 certified） | 本批 |
| record_knowledge_slo_sample | `core/api/core_facade.py` | ✅ | 自动同步 | 本批 |
| get_knowledge_slo_snapshot | `core/api/core_facade.py` | ✅ | 自动同步 | 本批 |
| evaluate_knowledge_slo_wiring_gate | `core/api/core_facade.py` | ✅ | 自动同步 | 本批 |
| build_sdk_surface | `core/apps/evaluation/sdk_generator.py` | ✅ | 自动同步 | 本批 |
| render_sdk_python | `core/apps/evaluation/sdk_generator.py` | ✅ | 自动同步 | 本批 |
| ObjectClient | `core/apps/evaluation/sdk_generator.py` | ✅ | 自动同步 | 本批 |
| create_object_client | `core/apps/evaluation/sdk_generator.py` | ✅ | 自动同步 | 本批 |
| list_sdk_object_types | `core/apps/evaluation/sdk_generator.py` | ✅ | 自动同步 | 本批 |
| resolve_sdk_install_root | `core/apps/evaluation/sdk_generator.py` | ✅ | SDK 写盘 allowlist 根解析 | 本批 |
| install_sdk_python | `core/apps/evaluation/sdk_generator.py` | ✅ | Python SDK 写盘安装（≠多语言发布） | 本批 |
| install_knowledge_sdk | `core/api/core_facade.py` | ✅ | Facade SDK 写盘安装入口 | 本批 |
| generate_knowledge_sdk | `core/api/core_facade.py` | ✅ | 自动同步 | 本批 |
| build_knowledge_sdk_surface | `core/api/core_facade.py` | ✅ | 自动同步 | 本批 |
| lookup_action_execution | `core/api/core_facade.py` | ✅ | 自动同步 | 本批 |
| create_knowledge_scenario | `core/api/core_facade.py` | ✅ | 自动同步 | 本批 |
| get_knowledge_scenario | `core/api/core_facade.py` | ✅ | 自动同步 | 本批 |
| simulate_knowledge_scenario_change | `core/api/core_facade.py` | ✅ | 自动同步 | 本批 |
| approve_knowledge_scenario_merge | `core/api/core_facade.py` | ✅ | 自动同步 | 本批 |
| reject_knowledge_scenario_merge | `core/api/core_facade.py` | ✅ | 自动同步 | 本批 |
| publish_ontology_package | `core/api/core_facade.py` | ✅ | 自动同步 | 本批 |
| get_ontology_package | `core/api/core_facade.py` | ✅ | 自动同步 | 本批 |
| validate_ontology_package | `core/api/core_facade.py` | ✅ | 自动同步 | 本批 |
| check_ontology_package_compatibility | `core/api/core_facade.py` | ✅ | 自动同步 | 本批 |
| check_ontology_package_dependencies | `core/api/core_facade.py` | ✅ | 自动同步 | 本批 |
| rollback_ontology_package | `core/api/core_facade.py` | ✅ | 自动同步 | 本批 |
| publish_confidence_calibration | `core/api/core_facade.py` | ✅ | 自动同步 | 本批 |
| get_confidence_calibration | `core/api/core_facade.py` | ✅ | 自动同步 | 本批 |
| validate_confidence_calibration | `core/api/core_facade.py` | ✅ | 自动同步 | 本批 |
| resolve_confidence_ceiling | `core/api/core_facade.py` | ✅ | 自动同步 | 本批 |
| create_scenario | `core/apps/evaluation/scenario_branch.py` | ✅ | 自动同步 | 本批 |
| get_scenario | `core/apps/evaluation/scenario_branch.py` | ✅ | 自动同步 | 本批 |
| simulate_change | `core/apps/evaluation/scenario_branch.py` | ✅ | 自动同步 | 本批 |
| request_merge | `core/apps/evaluation/scenario_branch.py` | ✅ | 自动同步 | 本批 |
| approve_merge | `core/apps/evaluation/scenario_branch.py` | ✅ | 自动同步 | 本批 |
| reject_merge | `core/apps/evaluation/scenario_branch.py` | ✅ | 自动同步 | 本批 |
| create_scenario_route | `aiPlat-platform/apps/fde/api/scenario_routes.py` | ✅ | 自动同步 | 本批 |
| lookup_action_execution_route | `aiPlat-platform/apps/fde/api/action_routes.py` | ✅ | 自动同步 | 本批 |
| run_customer_action_with_execution | `core/harness/infrastructure/action_execution.py` | ✅ | 自动同步 | 本批 |
| require_customer_execution_keys | `core/harness/infrastructure/action_execution.py` | ✅ | 自动同步 | 本批 |
| persist_execution | `core/harness/infrastructure/action_execution.py` | ✅ | 自动同步 | 本批 |
| lookup_execution | `core/harness/infrastructure/action_execution.py` | ✅ | 自动同步 | 本批 |
| traverse_links | `core/apps/evaluation/link_traverse.py` | ✅ | 自动同步 | 本批 |
| traverse_object_links | `core/api/core_facade.py` | ✅ | 自动同步 | 本批 |
| is_wiki_read_model_collection | `core/harness/knowledge/wiki_read_model.py` | ✅ | 自动同步 | 已合入 |
| assert_manual_wiki_write_allowed | `core/harness/knowledge/wiki_read_model.py` | ✅ | 自动同步 | 已合入 |
| fact_ledger_project_to_graph | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| default_raw_snapshot_dir | `core/harness/knowledge_pipeline/fact_ledger.py` | ✅ | 自动同步 | 已合入 |
| default_fact_ledger_db_path | `core/harness/knowledge_pipeline/fact_ledger.py` | ✅ | 自动同步 | 已合入 |
| FactLedgerError | `core/harness/knowledge_pipeline/fact_ledger.py` | ✅ | 自动同步 | 已合入 |
| load_object_type_bindings | `core/harness/knowledge_pipeline/fact_ledger.py` | ✅ | 自动同步 | 已合入 |
| record_extraction_as_claim | `core/harness/knowledge_pipeline/fact_ledger.py` | ✅ | 自动同步 | 已合入 |
| get_fact_ledger | `core/harness/knowledge_pipeline/fact_ledger.py` | ✅ | 自动同步 | 已合入 |
| FactLedger | `core/harness/knowledge_pipeline/fact_ledger.py` | ✅ | 自动同步 | 已合入 |
| post_decision_shadow_try_enqueue | `core/api/routers/diagnostics.py` | ✅ | 自动同步 | 已合入 |
| decision_shadow_try_enqueue | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| get_decision_shadow_status | `core/api/routers/diagnostics.py` | ✅ | 自动同步 | 已合入 |
| load_decision_shadow_config | `core/harness/decision_shadow/config.py` | ✅ | 自动同步 | 已合入 |
| ShadowDispatcher | `core/harness/decision_shadow/dispatcher.py` | ✅ | 自动同步 | 已合入 |
| get_domain_router_route_stats | `core/api/routers/diagnostics.py` | ✅ | 自动同步 | 已合入 |
| from_graph_health | `core/apps/evaluation/ontology_api.py` | ✅ | 自动同步 | 已合入 |
| from_wiki_pages | `core/apps/evaluation/ontology_api.py` | ✅ | 自动同步 | 已合入 |
| attach_ontology_api | `core/apps/evaluation/ontology_api.py` | ✅ | 自动同步 | 已合入 |
| from_structured_query | `core/apps/evaluation/ontology_api.py` | ✅ | 自动同步 | 已合入 |
| aiplat_ontology_d1_install | `packages/aiplat-ontology/scripts/d1_install.sh` | ✅ | 自动同步 | 已合入 |
| to_ontology_healthz | `core/apps/evaluation/ontology_api.py` | ✅ | 自动同步 | 已合入 |
| to_ontology_api_v0 | `core/apps/evaluation/ontology_api.py` | ✅ | 自动同步 | 已合入 |
| live_yaml_write_allowed | `core/harness/knowledge/ontology_yaml_gate.py` | ✅ | 自动同步 | 已合入 |
| LiveYamlDirectWriteDenied | `core/harness/knowledge/ontology_yaml_gate.py` | ✅ | 自动同步 | 已合入 |
| find_case | `core/apps/evaluation/ontology_case_learning.py` | ✅ | 自动同步 | 已合入 |
| is_cold_archive_candidate | `core/apps/evaluation/ontology_case_learning.py` | ✅ | 自动同步 | 已合入 |
| OntologyCase | `core/apps/evaluation/ontology_case_learning.py` | ✅ | 自动同步 | 已合入 |
| compute_all_ocs | `core/apps/evaluation/ontology_completeness.py` | ✅ | 自动同步 | 已合入 |
| load_rules | `core/apps/evaluation/security_view.py` | ✅ | 自动同步 | 已合入 |
| SecurityView | `core/apps/evaluation/security_view.py` | ✅ | 自动同步 | 已合入 |
| RepoSummary | `core/apps/evaluation/security_view.py` | ✅ | 自动同步 | 已合入 |
| LayerStats | `core/apps/evaluation/security_view.py` | ✅ | 自动同步 | 已合入 |
| HotPath | `core/apps/evaluation/security_view.py` | ✅ | 自动同步 | 已合入 |
| Sink | `core/apps/evaluation/security_view.py` | ✅ | 自动同步 | 已合入 |
| merge_evidence_into_report | `core/engine/skills/security_evidence/handler.py` | ✅ | 自动同步 | 已合入 |
| security_evidence.execute | `core/engine/skills/security_evidence/handler.py` | ✅ | 自动同步 | 已合入 |
| run_security_plan | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| security_plan.execute | `core/engine/skills/security_plan/handler.py` | ✅ | 自动同步 | 已合入 |
| code_intel_hot_paths | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| sys_code_intel_security_view | `core/harness/syscalls/code_intel_syscall.py` | ✅ | 自动同步 | 已合入 |
| compact_security_digest | `core/apps/evaluation/security_view.py` | ✅ | 自动同步 | 已合入 |
| get_security_view | `core/apps/evaluation/security_view.py` | ✅ | 自动同步 | 已合入 |
| build_security_view | `core/apps/evaluation/security_view.py` | ✅ | 自动同步 | 已合入 |
| seed_data_gov_demo_graph | `core/apps/fde/service/data_gov_demo_seed.py` | ✅ | 自动同步 | 已合入 |
| redact_entity_fields | `core/policy/graph_abox_acl.py` | ✅ | 自动同步 | 已合入 |
| VersionedOntologyStore.try_auto_apply_edge_proposal | `core/harness/knowledge/versioned_ontology_store.py` | ✅ | 自动同步 | 已合入 |
| VersionedOntologyStore.rollback_proposal | `core/harness/knowledge/versioned_ontology_store.py` | ✅ | 自动同步 | 已合入 |
| org_list_cold_cases | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| org_archive_cold_cases | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| list_cold_cases | `core/apps/evaluation/ontology_case_learning.py` | ✅ | 自动同步 | 已合入 |
| archive_cold_cases | `core/apps/evaluation/ontology_case_learning.py` | ✅ | 自动同步 | 已合入 |
| context_hit_rate | `core/apps/evaluation/ontology_case_learning.py` | ✅ | 自动同步 | 已合入 |
| select_cases_for_context | `core/apps/evaluation/ontology_case_learning.py` | ✅ | 自动同步 | 已合入 |
| format_cases_for_context | `core/apps/evaluation/ontology_case_learning.py` | ✅ | 自动同步 | 已合入 |
| rollback_case_evolution | `core/apps/evaluation/ontology_case_learning.py` | ✅ | 自动同步 | 已合入 |
| rollback_ontology_proposal | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| rollback_ontology_case_evolution | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| evolve_ontology_from_case | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| feedback_ontology_case | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| ontology_case_learning_meta | `core/apps/evaluation/ontology_case_learning.py` | ✅ | 自动同步 | 已合入 |
| ontology_case_learning_status | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| search_ontology_cases | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| record_ontology_case | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| maybe_enqueue_evolution_proposal | `core/apps/evaluation/ontology_case_learning.py` | ✅ | 自动同步 | 已合入 |
| record_feedback_and_maybe_evolve | `core/apps/evaluation/ontology_case_learning.py` | ✅ | 自动同步 | 已合入 |
| record_case_from_action | `core/apps/evaluation/ontology_case_learning.py` | ✅ | 自动同步 | 已合入 |
| OntologyCaseStore | `core/apps/evaluation/ontology_case_learning.py` | ✅ | 自动同步 | 已合入 |
| review_ontology_owl_offline | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| get_ontology_pillars_view | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| import_abox_table_map | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| ingest_abox_webhook | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| redact_graph_entity_fields | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| check_graph_entity_acl | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| seed_retail_ops_demo_graph | `core/apps/fde/service/retail_ops_demo_seed.py` | ✅ | 自动同步 | 已合入 |
| review_domain_owl_offline | `core/apps/fde/service/offline_owl_review.py` | ✅ | 自动同步 | 已合入 |
| suggest_classes_from_snippets_async | `core/apps/fde/service/ontology_code_suggestions.py` | ✅ | 自动同步 | 已合入 |
| get_ontology_pillars | `core/apps/fde/service/ontology_pillars.py` | ✅ | 自动同步 | 已合入 |
| enrich_column_meanings | `core/apps/fde/service/ontology_code_suggestions.py` | ✅ | 自动同步 | 已合入 |
| org_event_previews | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| org_event_preview_start | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| list_event_previews | `core/apps/org/service/org_ingress.py` | ✅ | 自动同步 | 已合入 |
| start_event_preview | `core/apps/org/service/org_ingress.py` | ✅ | 自动同步 | 已合入 |
| org_ingest_feishu | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| org_usage_weekly | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| weekly_usage | `core/apps/org/service/org_usage.py` | ✅ | 自动同步 | 已合入 |
| schedule_run_usage | `core/apps/org/service/org_usage.py` | ✅ | 自动同步 | 已合入 |
| org_list_posts | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| evaluate_post_gate | `core/apps/org/service/org_post.py` | ✅ | 自动同步 | 已合入 |
| get_post | `core/apps/org/service/org_post.py` | ✅ | 自动同步 | 已合入 |
| post_channel_allowed | `core/apps/org/service/org_ingress.py` | ✅ | 自动同步 | 已合入 |
| verify_lark_signature | `core/apps/org/service/org_ingress.py` | ✅ | 自动同步 | 已合入 |
| ingest_feishu_event | `core/apps/org/service/org_ingress.py` | ✅ | 自动同步 | 已合入 |
| process_channel_message | `core/apps/org/service/org_ingress.py` | ✅ | 自动同步 | 已合入 |
| org_get_interface | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| org_list_interfaces | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| live_io_gates | `core/apps/org/service/org_live_adapter.py` | ✅ | 自动同步 | 已合入 |
| fetch_live_http | `core/apps/org/service/org_live_adapter.py` | ✅ | 自动同步 | 已合入 |
| validate_interface_spec | `core/apps/org/service/org_interface.py` | ✅ | 自动同步 | 已合入 |
| normalize_interface_spec | `core/apps/org/service/org_interface.py` | ✅ | 自动同步 | 已合入 |
| assert_action_bound | `core/apps/org/service/org_interface.py` | ✅ | 自动同步 | 已合入 |
| list_interface_specs | `core/apps/org/service/org_interface.py` | ✅ | 自动同步 | 已合入 |
| org_materialize_interface | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| materialize_interface_yaml | `core/apps/org/service/org_interface.py` | ✅ | 自动同步 | 已合入 |
| get_interface_spec | `core/apps/org/service/org_interface.py` | ✅ | 自动同步 | 已合入 |
| evaluate_live_unlock | `core/apps/org/service/org_field_ops.py` | ✅ | 自动同步 | 已合入 |
| org_signoff_prep | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| org_customer_signoff | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| render_signoff_prep_markdown | `core/apps/org/service/org_field_ops.py` | ✅ | 自动同步 | 已合入 |
| signoff_playbook_steps | `core/apps/org/service/org_field_ops.py` | ✅ | 自动同步 | 已合入 |
| signoff_prep_view | `core/apps/org/service/org_field_ops.py` | ✅ | 自动同步 | 已合入 |
| customer_signoff_view | `core/apps/org/service/org_field_ops.py` | ✅ | 自动同步 | 已合入 |
| field_ops_checklist | `core/apps/org/service/org_field_ops.py` | ✅ | 自动同步 | 已合入 |
| org_sandbox_rehearsals | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| org_sandbox_rehearsal_start | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| list_sandbox_rehearsals | `core/apps/org/service/org_fleet.py` | ✅ | 自动同步 | 已合入 |
| start_sandbox_rehearsal | `core/apps/org/service/org_fleet.py` | ✅ | 自动同步 | 已合入 |
| org_fleet_gate | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| evaluate_fleet_gate | `core/apps/org/service/org_fleet.py` | ✅ | 自动同步 | 已合入 |
| set_hop_aggregate_fn | `core/apps/org/service/org_fleet.py` + platform `routes.py` 注入 | ✅ | fleet 门禁 hop 指标由平台注入，避免 core→platform 反向依赖；生成物不适用（平台组织横切） | 已合入 |
| org_search_memory | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| search_exceptions | `core/apps/org/service/org_memory.py` | ✅ | 自动同步 | 已合入 |
| record_run_memory | `core/apps/org/service/org_memory.py` | ✅ | 自动同步 | 已合入 |
| org_joint_health | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| joint_health_view | `core/apps/org/service/org_kpi.py` | ✅ | 自动同步 | 已合入 |
| weekly_kpi_report | `core/apps/org/service/org_kpi.py` | ✅ | 自动同步 | 已合入 |
| resume_run | `core/apps/org/service/org_runtime.py` | ✅ | 自动同步 | 已合入 |
| run_org_goal | `core/apps/org/service/org_runtime.py` | ✅ | 自动同步 | 已合入 |
| org_resume_run | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| org_authorize_console_run | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| authorize_console_run | `core/apps/org/service/org_post.py` | ✅ | 自动同步 | 已合入 |
| org_replay_trace | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| org_run_goal | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| org_list_goals | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fetch_entity_snapshot | `core/apps/fde/service/abox_connector.py` | ✅ | 自动同步 | 已合入 |
| fetch_by_entity | `core/apps/org/service/org_io.py` | ✅ | 自动同步 | 已合入 |
| governance_fetch_view | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| locate_via_ontology | `core/apps/fde/service/governance_deepen.py` | ✅ | 自动同步 | 已合入 |
| governance_locate_view | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| governance_quality_snapshot | `core/apps/fde/service/governance_deepen.py` | ✅ | 自动同步 | 已合入 |
| governance_quality_view | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| get_governance_loop_map | `core/apps/fde/service/governance_loop.py` | ✅ | 自动同步 | 已合入 |
| get_governance_scenario_loop | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| suggest_ontology_from_table_schema | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| suggest_classes_from_table_schema_async | `core/apps/fde/service/ontology_code_suggestions.py` | ✅ | 自动同步 | 已合入 |
| suggest_classes_from_table_schema | `core/apps/fde/service/ontology_code_suggestions.py` | ✅ | 自动同步 | 已合入 |
| suggest_classes_from_snippets | `core/apps/fde/service/ontology_code_suggestions.py` | ✅ | 自动同步 | 已合入 |
| ensure_retail_ops_ontology | `core/apps/fde/service/retail_ops_demo_seed.py` | ✅ | 自动同步 | 已合入 |
| ensure_data_gov_ontology | `core/apps/fde/service/data_gov_demo_seed.py` | ✅ | 自动同步 | 已合入 |
| load_table_map_sample | `core/apps/fde/service/abox_connector.py` | ✅ | 自动同步 | 已合入 |
| parse_csv_text | `core/apps/fde/service/abox_connector.py` | ✅ | 自动同步 | 已合入 |
| verify_webhook_secret | `core/apps/fde/service/abox_connector.py` | ✅ | 自动同步 | 已合入 |
| find_domain_for_source | `core/apps/fde/service/abox_connector.py` | ✅ | 自动同步 | 已合入 |
| load_connector_config | `core/apps/fde/service/abox_connector.py` | ✅ | 自动同步 | 已合入 |
| ensure_connector_config | `core/apps/fde/service/abox_connector.py` | ✅ | 自动同步 | 已合入 |
| connector_path | `core/apps/fde/service/abox_connector.py` | ✅ | 自动同步 | 已合入 |
| map_table_rows_to_payload | `core/apps/fde/service/abox_connector.py` | ✅ | 自动同步 | 已合入 |
| import_table_map_payload | `core/apps/fde/service/abox_connector.py` | ✅ | 自动同步 | 已合入 |
| import_abox_payload | `core/apps/fde/service/abox_connector.py` | ✅ | 自动同步 | 已合入 |
| ingest_webhook_payload | `core/apps/fde/service/abox_connector.py` | ✅ | 自动同步 | 已合入 |
| resolve_abox_actor_role | `core/policy/graph_abox_acl.py` | ✅ | 自动同步 | 已合入 |
| check_entity_acl | `core/policy/graph_abox_acl.py` | ✅ | 自动同步 | 已合入 |
| apply_ontology_proposal | `aiPlat-platform/apps/fde/api/extraction_routes.py` | ✅ | 自动同步 | 已合入 |
| approve_ontology_proposal | `aiPlat-platform/apps/fde/api/extraction_routes.py` | ✅ | 自动同步 | 已合入 |
| json_change_diff | `core/harness/knowledge/versioned_ontology_store.py` | ✅ | 自动同步 | 已合入 |
| delete_ontology_class_async | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| VersionedOntologyStore.apply_proposal | `core/harness/knowledge/versioned_ontology_store.py` | ✅ | 自动同步 | 已合入 |
| confirm_extraction | `aiPlat-platform/apps/fde/api/extraction_routes.py` | ✅ | 自动同步 | 已合入 |
| replay_org_trace | `core/apps/org/service/v_wave_replay.py` | ✅ | 自动同步 | 已合入 |
| edge_auto_apply_block | `core/apps/fde/service/v_wave_guard.py` | ✅ | 自动同步 | 已合入 |
| org_h5_approve_draft | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| org_h5_drafts | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| assemble_skill_bundle | `core/apps/org/service/org_skill_draft.py` | ✅ | 自动同步 | 已合入 |
| list_action_gap_hints | `core/apps/org/service/org_skill_draft.py` | ✅ | 自动同步 | 已合入 |
| create_skill_draft | `core/apps/org/service/org_skill_draft.py` | ✅ | 自动同步 | 已合入 |
| list_skill_drafts | `core/apps/org/service/org_skill_draft.py` | ✅ | 自动同步 | 已合入 |
| org_value_baseline_put | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| save_signoff_progress | `core/apps/org/service/org_signoff_progress.py` | ✅ | 自动同步 | 已合入 |
| install_domain_pack | `core/apps/org/service/domain_pack_install.py` | ✅ | 自动同步 | 已合入 |
| org_value_roi_preview | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| preview_value_roi | `core/apps/org/service/org_value_translation.py` | ✅ | 自动同步 | 已合入 |
| save_value_baseline | `core/apps/org/service/org_value_translation.py` | ✅ | 自动同步 | 已合入 |
| org_h4_rules | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| org_h4_auto_audit | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| org_h4_auto_pass | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| sandbox_live_delta | `core/apps/org/service/org_auto_pass.py` | ✅ | 自动同步 | 已合入 |
| h4_rules_view | `core/apps/org/service/org_auto_pass.py` | ✅ | 自动同步 | 已合入 |
| h4_auto_audit | `core/apps/org/service/org_auto_pass.py` | ✅ | 自动同步 | 已合入 |
| run_h4_auto_pass | `core/apps/org/service/org_auto_pass.py` | ✅ | 自动同步 | 已合入 |
| org_value_translation | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| translate_org_value | `core/apps/org/service/org_value_translation.py` | ✅ | 自动同步 | 已合入 |
| org_evidence_pack | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| build_evidence_pack | `core/apps/org/service/org_evidence_pack.py` | ✅ | 自动同步 | 已合入 |
| org_approval_snapshot | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| org_approval_inbox | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| get_approval_snapshot | `core/apps/org/service/org_approvals.py` | ✅ | 自动同步 | 已合入 |
| list_approval_inbox | `core/apps/org/service/org_approvals.py` | ✅ | 自动同步 | 已合入 |
| org_rollback_scope | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| rollback_scope | `core/apps/fde/service/k_wave_rollback.py` | ✅ | 自动同步 | 已合入 |
| decide_ontology_approval | `core/harness/infrastructure/gates/policy_gate.py` | ✅ | 自动同步 | 已合入 |
| approve_proposal_once | `core/apps/fde/service/k_wave_approve.py` | ✅ | 自动同步 | 已合入 |
| k5_scan_repeat_failures | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| org_draft_schema_gaps | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| org_preview_schema_gaps | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| project_ontology_changes | `core/harness/knowledge/versioned_ontology_store.py` | ✅ | 自动同步 | 已合入 |
| preview_schema_gaps | `core/apps/fde/service/k_wave_propose.py` | ✅ | 自动同步 | 已合入 |
| draft_schema_gaps | `core/apps/fde/service/k_wave_propose.py` | ✅ | 自动同步 | 已合入 |
| enqueue_repeat_failure_proposals | `core/apps/fde/service/k_wave_propose.py` | ✅ | 自动同步 | 已合入 |
| record_case_from_tool_streak | `core/apps/fde/service/k_wave_case.py` | ✅ | 自动同步 | 已合入 |
| record_case_from_org_run | `core/apps/fde/service/k_wave_case.py` | ✅ | 自动同步 | 已合入 |
| allow_live_yaml_write | `core/harness/knowledge/ontology_yaml_gate.py` | ✅ | 自动同步 | 已合入 |
| assert_live_yaml_write | `core/harness/knowledge/ontology_yaml_gate.py` | ✅ | 自动同步 | 已合入 |
| build_org_run_reasoning | `core/apps/fde/service/k_wave_reason.py` | ✅ | 自动同步 | 已合入 |
| k2_rollback_arbitration_edge | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| k2_apply_arbitration | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| k2_propose_arbitration | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| rollback_ticket_edge | `core/apps/fde/service/k_wave_arbit.py` | ✅ | 自动同步 | 已合入 |
| apply_ticket | `core/apps/fde/service/k_wave_arbit.py` | ✅ | 自动同步 | 已合入 |
| decide_ticket | `core/apps/fde/service/k_wave_arbit.py` | ✅ | 自动同步 | 已合入 |
| propose_ticket | `core/apps/fde/service/k_wave_arbit.py` | ✅ | 自动同步 | 已合入 |
| k1_confirm_extraction | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| confirm_extraction_k1 | `core/apps/fde/service/k_wave_signal.py` | ✅ | 自动同步 | 已合入 |
| PendingExtractionStore.confirm | `core/apps/evaluation/extractor.py` | ✅ | 自动同步 | 已合入 |
| write_extraction_to_graph_index | `core/apps/evaluation/extractor.py` | ✅ | 自动同步 | 已合入 |
| KnowledgeRetriever | `core/harness/knowledge/retriever.py` | ✅ | 自动同步 | 已合入 |
| audit_trace_rules | `core/apps/evaluation/sirg_auditor.py` | ✅ | 自动同步 | 已合入 |
| SirgAuditor | `core/apps/evaluation/sirg_auditor.py` | ✅ | 自动同步 | 已合入 |
| normalize_tier | `core/harness/knowledge/knowledge_ontology.py` | ✅ | 自动同步 | 已合入 |
| compile_axiom_rules | `core/harness/ontology_engine/graph_index.py` | ✅ | 自动同步 | 已合入 |
| compile_ontology_constraints | `` | ✅ | 自动同步 | 已合入 |
| publish_business_action | `core/harness/ontology_engine/graph_index.py` | ✅ | 自动同步 | 已合入 |
| WikiEngine | `harness/knowledge/wiki_engine.py` | ✅ | 自动同步 | 已合入 |
| Ontology API v0 | `apps/evaluation/ontology_api.py` + `CoreFacade.wiki_structured_query_api` / `wiki_search_pages_api` / `get_graph_health_api`；契约 `docs/products/five-products/modules/ontology/contracts/` | ✅ | 统一 `ontology.api.v0` 交换形；`/wiki/query-structured`、`/wiki/pages`、`/wiki/engine/graph-stats/{id}` 附加 `ontology_api`；生成物适用：已接线（知识检索横切） | 已合入 |
| Ontology D1 Thin | `packages/aiplat-ontology` + `GET /api/core/ontology/healthz`（`ontology_healthz_payload`） | ✅ | 共宿 Central；`product_id=ontology`；无 A3 拆分；生成物适用：不适用（平台共宿打包） | 已合入 |
| build_prompt_to_agent_bridge | `` | ✅ | 自动同步 | 已合入 |
| build_model_usage_bridge | `` | ✅ | 自动同步 | 已合入 |
| build_wiki_to_agent_bridge | `` | ✅ | 自动同步 | 已合入 |
| knowledge_gap_detector | apps/evaluation/knowledge_gap_detector.py | ✅ | F2-92 自 ontology_engine；harness shim | 已合入 |
| graph_importer | apps/evaluation/graph_importer.py | ✅ | 自动同步 | 已合入 |

| audit_rules | apps/evaluation/audit_rules.py | ✅ | 自动同步 | 已合入 |
| ------ | ------ | :---: | ------ | ------ |
| 13步本体管线 | harness/ontology_engine/engine.py:94 | ✅ | 3Phase: Classify→Extract并行→Validate串行 | 已合入 |
| ClassMapper（零LLM） | apps/evaluation/class_mapper.py:18 | ✅ | 关键词倒排索引 → T-Box 类映射 | 已合入 |
| PropertyExtractor | apps/evaluation/property_extractor.py:19 | ✅ | LLM属性提取 + table_context注入（并行） | 已合入 |
| StateMachine | harness/ontology_engine/state_machine.py:113 | ✅ | YAML驱动，3触发器×7联动 | 已合入 |
| StateHistory | harness/ontology_engine/state_history.py | ✅ | SQLite 状态变更审计表 | 已合入 |
| GraphIndex | harness/ontology_engine/graph_index.py:68 | ✅ | 有向图 + HyperEdge (SAG风格) | 已合入 |
| business_event_bridge | `core/harness/ontology_engine/business_event_bridge.py` | ✅ | 业务动作 → GraphIndex 增量更新（EventBus 审计） | 已合入 |
| run_context_builder | `core/harness/ontology_engine/run_context_builder.py` | ✅ | 问题实体扫描 → GraphIndex 邻居 → RunContext | 已合入 |
| GraphTraversal | harness/ontology_engine/graph_traversal.py:88 | ✅ | BFS遍历 + traverse_multi + ranked_terminals | 已合入 |
| GraphInference | harness/ontology_engine/graph_inference.py:47 | ✅ | YAML推理规则 → 传递闭包推断边 | 已合入 |
| KnowledgeSynthesizer | apps/evaluation/knowledge_synthesis.py:37 | ✅ | 推理链/事实卡/综合结论 → Wiki页面 | 已合入 |
| EntityResolver | harness/ontology_engine/entity_resolver.py | ✅ | strict(3层) / lazy(仅同源) 双模式 | 已合入 |
| DocumentParser | apps/evaluation/document_parser.py | ✅ | MD/HTML/TXT/PDF/DOCX 5格式 + 视频/音频 | 已合入 |
| Graph Snapshot | harness/ontology_engine/graph_index.py:631 | ✅ | 版本化图快照 + restore + compare | 已合入 |
| 域本体 YAML | ~/.aiplat/ontologies/ | ✅ | 20+类，34+关系，K1-K4 知识治理 | 已合入 |
| 数据源连接器 | harness/ontology_engine/data_source.py | ✅ | SQL/API/File → 本体实例映射 | 已合入 |
| Webhook 写回 | harness/ontology_engine/engine.py:294 | ✅ | state transition → call_webhook | 已合入 |
| 场景推演沙箱 | API: simulate-scenarios | ✅ | 多方案对比推演 | 已合入 |
| 本体分层治变 (tier) | `aiPlat-core/core/harness/knowledge/knowledge_ontology.py` + `knowledge/ontology_loader.py` | ✅ | P2-L1: OntologyClass.tier (core/logic/edge, 默认logic) + YAML 解析/校验 | 已合入 |
| tier 分级审批 | `aiPlat-core/core/harness/knowledge/versioned_ontology_store.py` | ✅ | P2-L1: approve_proposal 按 tier 分级（core 架构评审/logic 产品侧/edge 自服务）+ apply tier gate（edge→logic 需复用证明≥3） | 已合入 |
| 立项四问评估 | `core/apps/fde/service/four_questions.py` + `fde_diagnostics_v2.py` | ✅ | P2-L0: 反复/跨系统/Owner+指标/Action 四问 → 总分+结论+MVP tier 建议（GET/POST /fde/diagnostics/four-questions） | 已合入 |
| Action 阶梯 Lv | `harness/infrastructure/action_contract.py` | ✅ | P2-L5: ActionLevel lv1_readonly→lv4_auto_close，默认 Lv2 保守 | 已合入 |
| 自动闭环误报率门 | `harness/ontology_engine/action_registry.py` | ✅ | P2-L5: compute_closure_gate — Lv4 历史误报 <0.5% 才自动闭环，超标降级人工确认 | 已合入 |
| ShardedGraphIndex | harness/ontology_engine/sharded_graph.py | ✅ | 跨域分片图索引 | 已合入 |
| 跨域本体桥接 | `harness/ontology_engine/triple_store.py` + `apps/evaluation/triple_scanner.py` | ✅ | 统一三元组存储 + BFS多跳遍历 + 5数据源自动扫描 + 3 API端点；DB 路径经 core.utils.paths.get_aiplat_home() 解析（AIPLAT_HOME 优先，2026-08-28 修复硬编码 ~/.aiplat——受限环境启动 readonly 僵死） | 已合入 |
| 审批工作流引擎 | harness/ontology_engine/approval.py | ✅ | submit/approve/reject/changes + 超时升级 + 告警通道 | 已合入 |
| Interface 原语 (多态抽象) | harness/knowledge/ontology_loader.py | ✅ | 本体Interface定义 + implements声明 + get_entities_by_interface()查询 | 已合入 |
| SQL Ontology Bridge | harness/knowledge/sql_ontology.py | ✅ | 三层架构(物理→语义→应用) + concept→SQL自动翻译 + virtual-first零摄取 | 已合入 |
| RunContext 运行时上下文 | harness/kernel/types.py | ✅ | entity/type/situation/priority/constraints + to_compact()序列化 | 已合入 |
| GraphIndex → RunContext 自动填充 | apps/agents/materials_chat.py | ✅ | 实体名提取→GraphIndex遍历→RunContext自动构建 | 已合入 |
| DataSource → RunContext 实时桥接 | apps/agents/materials_chat.py` + `YAML | ✅ | DataSourceRegistry查询→API响应→RunContext字段映射+优雅降级 | 已合入 |
| RunContext 三层合并 | apps/agents/materials_chat.py | ✅ | caller>realtime>graph优先级规则 + constraints合并去重 | 已合入 |
| 主动综合 (Active Synthesis) | apps/evaluation/active_synthesis.py | ✅ | STORM式5步管道: detect_gaps→research_questions→retrieve→synthesize→proposal | 已合入 |
| Wiki 内容质量监控 | apps/evaluation/wiki_quality_monitor.py | ✅ | LLM评估Wiki页面vs原始文档保真度(completeness/accuracy/overall) | 已合入 |
| 文档新鲜度警告 | harness/knowledge/wiki_engine.py | ✅ | 过期文档(>30天)在检索返回时自动追加交互式警告前缀(所有Agent受益) | 已合入 |
| 跨域语义类比发现 | harness/knowledge/ontology_query_mapper.py:392 | ✅ | 输入概念名→遍历所有域本体→嵌入相似度匹配→返回跨域类比类名+关键属性(HMESI Step 1) | 已合入 |
| 跨阶段一致性门控 | apps/evaluation/consistency_gate.py | ✅ | FDE报告后处理：5条规则扫描§1-§7矛盾(数据低推大模型/私有推SaaS/信创推非国产/POC过大等) | 已合入 |
| AI方案原型库 | ~/.aiplat/ontologies/ai-solution.yaml` + `apps/skills/registry.py:1712-1750 | ✅ | 12类标准化AI方案原型(含数据成熟度/成本/周期/部署/信创约束)→§6推荐时自动注入约束规则 | 已合入 |
| FDE图查询接线 | apps/skills/registry.py | ✅ | 诊断前查询域GraphIndex→traverse痛点头实体→注入图谱遍历路径→§1来源列引用图谱关系 | 已合入 |
| FDE推理验证接线 | apps/skills/registry.py | ✅ | 诊断后运行GraphInference.infer()→检查推理规则与AI机会匹配度→不匹配降置信度标注 | 已合入 |
| **yaml_serializer** | apps/evaluation/yaml_serializer.py | ✅ | OntologyDomain↔YAML↔JSON 双向序列化，本体编辑器后端核心 | 已合入 |
| **term_resolver** | apps/evaluation/term_resolver.py | ✅ | 跨域术语消歧：同名异义检测 + 同义异名 embedding 匹配 + persist | 已合入 |
| **role_view** | apps/evaluation/role_view.py | ✅ | 职责维度：角色视图继承+覆盖、术语定义、类/字段可见性过滤 | 已合入 |
| **sla_monitor** | apps/evaluation/sla_monitor.py | ✅ | 时序触发器后台监控：定时扫描 state_history，time_elapsed 超时自动升级 | 已合入 |
| **process_orchestrator** | apps/evaluation/process_orchestrator.py | ✅ | 跨实体流程编排：YAML processes + auto_create + on_failure + step 追踪 | 已合入 |
| **process_monitor** | apps/evaluation/process_monitor.py | ✅ | 流程监控：复用 state_history 做 state_distribution + bottleneck + SLA violations + trends | 已合入 |
| **ontology_importer** | apps/evaluation/ontology_importer.py | ✅ | 外部本体联邦导入：OWL/SKOS/JSON-LD → aiPlat YAML，readonly 标记 | 已合入 |
| **semantic_gateway** | harness/infrastructure/semantic_gateway.py | ✅ | Agent数据网关：DomainRouter→PolicyGate→TermResolver→Strategy 统一路由 | 已合入 |
| **usage_tracker** | harness/observability/usage_tracker.py | ✅ | 计量引擎：SQLite 事件记录 + 日聚合 + syscall wrapper 拦截 4 类调用 | 已合入 |
| **scoring_engine** | apps/evaluation/scoring_engine.py | ✅ | 累加加权评分: via_path多跳+公式+阈值分级 | 已合入 |
| **path_planner** | apps/evaluation/path_planner.py | ✅ | 目标导向路径规划: 预定义模板+自动发现fallback+缓存 | 已合入 |
| **sys_ontology_reason** | harness/syscalls/ontology_reason.py | ✅ | 5步推理编排: 理解→规划→查询→评分→输出 | 已合入 |
| **domain_maturity** | apps/evaluation/domain_maturity.py | ✅ | 域成熟度6维聚合+跨域对比+缺口成本估算 | 已合入 |
| **scenario_selector** | apps/evaluation/scenario_selector.py | ✅ | 场景选择器: 5条件+4象限+价值机会点公式 | 已合入 |
| **scenario_crud** | platform/apps/ontology_editor/api/scenario_crud.py | ✅ | 场景选择 API: compare/recommend/report/refresh | 已合入 |
| **governance_pipeline** | apps/evaluation/governance_pipeline.py | ✅ | 6步治理编排: 场景→建模→映射→质量→发布→反馈 | 已合入 |
| **ontology_approval** | harness/infrastructure/gates/ontology_approval.py | ✅ | 本体变更审批: submit/approve/reject + SQLite 表 | 已合入 |
| **mapping_validator** | apps/evaluation/mapping_validator.py | ✅ | 数据→语义映射验证: 类型/枚举/覆盖率检测 | 已合入 |
| **governance_dashboard** | apps/evaluation/governance_dashboard.py | ✅ | 治理仪表盘聚合: 健康+机制状态+审计摘要 | 已合入 |
| **governance_crud** | platform/apps/ontology_editor/api/governance_crud.py | ✅ | 治理 API: dashboard/run-cycle/approve/mapping-report | 已合入 |
| **ontology_editor (API)** | platform/apps/ontology_editor/api/ | ✅ | 21 REST 端点：domain CRUD + class CRUD + views CRUD + monitor | 已合入 |
| **ontology_editor (UI)** | frontend/src/pages/OntologyEditor/ | ✅ | 本体编辑器前端：域列表 + 类详情 + 编辑表单 + NL→YAML + 监控面板 | 已合入 |
| FDE图谱回写接线 | apps/skills/registry.py | ✅ | 诊断完成后自动注册DiagnosisSubject实体+has_opportunity关系→下一次诊断可遍历跨报告关联 | 已合入 |
| FDE交付跟踪本体 | ~/.aiplat/ontologies/fde-delivery.yaml` + `apps/skills/registry.py:1789-1825,1979-2025 | ✅ | DiagnosisSession+DeliveryAction类定义→诊断后自动创建跟踪实例→下次诊断注入交付率统计(§4.6ROI数据驱动) | 已合入 |
| FDE追问端点 | platform/apps/fde/api/fde.py` + `apps/skills/registry.py:1896-1914 | ✅ | POST /fde/ask — 基于诊断上下文回答后续问题，复用域图谱+历史+方案原型全链路(HMESI B0) | 已合入 |
| FDE证据等级映射 | apps/skills/registry.py:1817 | ✅ | 诊断报告返回时附加evidence_map数组(每条§1结论的证据等级+来源)→前端可直接渲染颜色标签(HMESI C0) | 已合入 |
| 证据树（Evidence Tree） | scripts/verify_claude_md_evidence.py --tree（build_evidence_tree） | ✅ | CLAUDE.md 证据声明的层级化证据树（HarnessEval 借鉴）：branches→sub_branches→evidence（tool/input/expect/actual/status）+ route_reason（路由决策可审计）+ known_gaps（✅ 声明无验证命令的已知盲区）+ cross_checks（外部事实交叉：grep 检索路径存在性验证，防"自洽的谎言"——A2 假阳性即由此捕获）；`--out` 落盘；architecture_guard 经 AIPLAT_EVIDENCE_TREE_OUT 接线 | 已合入 |
| 经验回写 L2 链路（experience_feedback） | governance/experience_feedback/experience_feedback.py（ExperienceStore/register_failure/record_verification/confirm_promotion）+ builder/generated_conformance.py（record_rejection 生成物侧接线） | ✅ | gotchas 登记→两次独立验证→升级状态机（HarnessEval × SBA §5.5）：confidence<0.7 拒收、同 case 重复不计数、连续 2 次失败判 rejected、低风险自动 promoted/高风险 require_review 人工确认、升级只生成规则草案不改写 SKILL.md；**register 强制 Evidence Envelope**（CoreFacade demote；speculative 空证据拒收）；architecture_guard 失败自动登记接线；生成物侧接线：conformance 拒绝自动登记（generated-conformance-reject-*，confidence=1.0 机器判定）+ 注册成功预置 runtime_governance.md 治理入口 sidecar；AIPLAT_EXPERIENCE_FILE 配置存储；生成物适用：**已接线**（生成 agent 失败经验回写） | 已合入 |
| 评测观测聚合（eval-observability） | governance/eval_observability.py（aggregate）+ api/rest/routes.py 端点 GET /governance/eval-observability（governance_eval_observability）+ Governance 面板"评测观测"区块 | ✅ | 聚合证据树/守卫路由 trace/经验状态三产物 + 可选 org_harness 切片为统一视图（HarnessEval 诊断面板数据源）：sources 存在性、evidence_tree verdict+known_gaps+cross_check_issues、guard_trace verdict+skipped_checks+failed_guards、experiences by_status、org_harness serial_ratio；前端 Governance/index.tsx 消费展示；生成物不适用（理由：平台评测产物只读聚合视图，供 Governance 面板消费） | 已合入 |
| 生成物适用性守卫 | scripts/check_generated_artifact_wiring.py（discover_families/check）+ architecture_guard.sh §97 | ✅ | 每个平台能力族（governance 模块 + apps/* + builder + kb，17 个）必须：① CAPABILITIES 有条目（含能力族路径）② 条目含"生成物"适用性评估声明（适用+接线状态 / 不适用+理由）——CLAUDE.md §23 强制规则；防平台-产物脱节 | 已合入 |
| pipeline LLM 旁路台账守卫 | scripts/check_pipeline_llm_bypass.py + baselines/pipeline_llm_bypass_allowlist.yaml + architecture_guard.sh §91 | ✅ | pipeline_engine 内每处 sys_llm_generate 须 `# bypass-ok:<id>` 且登记 allowlist；workflow_kb_rerank 已迁 InfraReranker；新增未登记即阻断；生成物不适用（引擎横切） | 已合入 |
| DynamicRouter 显式 opt-in | pipeline_engine._should_use_dynamic_routing + scripts/check_team_routing_mode.py + §91b | ✅ | LLM supervisor 须 ENABLED+PERCENTAGE+MIN_STAGES；种子默认 static；非 static 需 `# routing-ok`；生成物不适用（引擎横切） | 已合入 |
| kb_qa_retrieve（CRAG 问答入口） | kb_facade.kb_qa_retrieve + core_facade + scripts/check_retrieval_entrypoints.py §91c | ✅ | 用户侧问答统一走 sys_crag_retrieve（GraphRAG=L0）；platform slack/intelligence + kb_planner 已收敛；裸 kb_retrieve 仅作 CRAG L2；生成物不适用（平台横切检索） | 已合入 |
| 架构健康看板（W6） | aiPlat-core/core/harness/observability/architecture_health.py + production_depth 分区 + CoreFacade.get_architecture_health_report + 生产深度页 | ✅ | Policy fail_mode / security_degraded / LLM 旁路 / plan_execute 试点 / DynamicRouter / CRAG 入口 / Autonomous 默认关 / Multi-Agent 默认 single；诊断页分区展示；生成物不适用（平台横切治理） | 已合入 |
| 后台任务托管（daemon jobs） | governance/daemon_jobs.py（DaemonJobStore/start/list/status/attach/kill）+ api/rest/routes.py 端点 /governance/jobs*（governance_jobs_list/governance_jobs_start/governance_job_status/governance_job_output/governance_job_kill）+ builder/builder_project_service.py（runtime_governance.md sidecar 预置 CLI 入口）+ builder/app_runtime.py（launch/stop 生成 app 托管启动） | ✅ | prime-agent 断线续跑借鉴：长任务以新会话组后台运行（终端关闭不终止）、输出重定向文件、JSON 注册表（AIPLAT_DAEMON_JOBS_FILE）、状态含退出码（ps stat 僵尸判定 + 输出尾部 [daemon] exit= 标记）、kill 连同会话组；CLI --start/--status/--attach/--kill；生成物适用：**已接线**（生成 app 运行时经 daemon_jobs 托管启动——builder/app_runtime.py detect→launch→health，生成 app 长任务托管 + 自动测试前置闭环） | 已合入 |

| apps/fde 生成物适用性 | apps/fde | ⚠️ | 生成物不适用（理由：企业业务诊断→交付闭环，非生成应用运行时能力） | 已评估 |
| apps/learning 生成物适用性 | apps/learning | ⚠️ | 生成物不适用（理由：平台内部自学习机制） | 已评估 |
| apps/misc 生成物适用性 | apps/misc | ⚠️ | 生成物不适用（理由：平台杂项管理工具） | 已评估 |
| apps/ontology_editor 生成物适用性 | apps/ontology_editor | ⚠️ | 生成物不适用（理由：平台本体编辑/知识治理） | 已评估 |
| apps/prompt 生成物适用性 | apps/prompt | ⚠️ | 生成物不适用（理由：平台提示词管理；生成 agent 技能由 SKILL.md 承载，不走平台 prompt 注册） | 已评估 |
| apps/value 生成物适用性 | apps/value | ⚠️ | 生成物不适用（理由：平台价值/ROI 分析） | 已评估 |
| apps/workbench 生成物适用性 | apps/workbench | ⚠️ | 生成物不适用（理由：平台工作台聚合界面） | 已评估 |
| apps/org 生成物适用性 | apps/org | ⚠️ | 生成物不适用（理由：企业组织/飞书通道运营与现场签收，属平台内部组织运行时，非应用工厂生成应用能力） | 已评估 |
| kb 生成物适用性 | kb | ⚠️ | 生成物不适用（理由：生成 agent 运行时知识检索由 core 全局 syscall `sys_kb_retrieve`（harness/syscalls/retrieval.py，ReActLoop 天然可用）平台横切强制执行，生成物无需自建检索路径；kb 为租户隔离知识服务，生成应用由平台侧注入检索上下文） | 已评估 |
| agent 消息总线（agent_messages） | governance/agent_messages.py（AgentMessageStore/register/unregister/send/inbox/list_agents）+ api/rest/routes.py 端点 /governance/agents* + builder/_register_generated_agent_to_bus | ✅ | 运行中 agent 注册（身份/通知层）→ 点对点邮箱（非用户中转）；**不是**工厂运行时契约协同主路径。协同主路径：Pipeline + stage_handoff / skill_routing + schema 门 + HITL。纪律：不做无门控互调。生成物适用：**已接线（身份注册）**；契约协同走 handoff/hop gate | 已合入 |
| Pi 薄 Runtime 导出（Agent 用户侧） | `packages/aiplat-pi-runtime/` + `scripts/export_pi_bundle.py` + `builder/pi_bundle_export.py` + `POST …/export-pi-bundle` + `GET …/export-pi-bundle.zip` + deploy `pi_bundle` + 管理端导出/下载 ZIP + `docs/architecture/plans/pi-thin-runtime.md` | ✅ | **产品锁定**：默认 **Pi-only**；企业混合阶梯 1–5：KB + 工具 + 原生门禁 + Memory + 审批等待。SOP+skills+handler；**不**搬 PolicyGate/MemoryManager/ApprovalGate。厂内方式四已 ⓪ 合并关闭（Execute 旁路拆除；离线探针归档）。生成物适用：**已接线**（Pi-only + 混合） | 已合入 |
| Pi 企业混合 KB 回连 | `packages/aiplat-pi-runtime/extensions/enterprise_kb.ts` + `enterprise_http.ts` + `aiplat-app.ts` + `scripts/enterprise_kb_smoke.mjs` + `enterprise_platform_url_smoke.mjs` | ✅ | 厂外 opt-in：`aiplat_kb_retrieve` / `/aiplat-enterprise`；经 `platformFetch`；软失败；门禁留在平台。生成物适用：**已接线**（导出包同扩展） | 已合入 |
| Pi 企业 HTTP 公共层 | `packages/aiplat-pi-runtime/extensions/enterprise_http.ts` + `scripts/enterprise_http_smoke.mjs` | ✅ | `normalizePlatformBaseUrl`（可选 `AIPLAT_PLATFORM_BASE_PATH`）+ 按 origin 断路器（`AIPLAT_PLATFORM_CIRCUIT*`）；KB/工具/Memory/审批/健康分共用。生成物适用：**已接线**（导出必含） | 已合入 |
| Pi 企业 KB citation 契约 | `packages/aiplat-pi-runtime/extensions/enterprise_kb_citation.ts` + `enterprise_kb.ts` + `scripts/enterprise_kb_citation_smoke.mjs` + `HYBRID_ENTERPRISE_DELIVERY.md` §3 | ✅ | V2/V3a/V3b/V6 + P1 V1/V5；`AIPLAT_ENTERPRISE_KB_CITATION` 可关；`AIPLAT_ENTERPRISE_KB_CITATION_EXPAND=1` → `<details>`；零新 RAG。生成物适用：**已接线**（导出包须含 citation 模块） | 已合入 |
| Pi 出厂交付扫描（A+B） | `scripts/scan_pi_bundle_delivery.py` + `export_pi_bundle.py` 接线 + `DELIVERY_CHECKLIST.md` / `USAGE_BOUNDARY.md` + `BUNDLE_VERSION` + FDE 手册 §8 | ✅ | 导出时自动扫描密钥/debug/假绿痕迹并生成签收清单；包内 `BUNDLE_VERSION` + `aiplat-export.json.build`（git_sha/build_time）便于客诉定位；FDE 人工勾选。生成物适用：**已接线**（Pi 包出厂） | 已合入 |
| Pi 交付成本页（§4） | `aiPlat-platform/delivery/cost_report.py` + `GET /platform/delivery/cost-report` + `scripts/render_delivery_cost_report.py` + `scripts/smoke_delivery_purpose_share.py` + 导出 `COST_REPORT.md` | ✅ | 聚合 semantic_cache / KB metrics（含 `empty_retrieve_count`）/ billing；模型分流=配置快照 + purpose 占比（优先 LLM syscall `args.purpose`；回退 `model_selection_log`；无数据不编造 %）；离线冒烟 seed→`llm_syscall`。生成物适用：**已接线**（Pi 包出厂成本页） | 已合入 |
| Pi 交付库健康分（§④） | `aiPlat-platform/delivery/kb_health.py` + `kb_health_archive.py` + `kb/metrics.py` + `kb/query_telemetry.py` + `GET /platform/delivery/kb-health` + `miss-top` / `low-confidence-top` / `cache-stats` + 周报归档 API + 导出 `KB_HEALTH.md` + `/aiplat-kb-health` | ✅ | 健康分 + TOP + cache-stats；周报写入 `governance/reports/kb-health-YYYY-WW.md`（`AIPLAT_KB_HEALTH_ARCHIVE_HOURS`）；零流量→数据不足。生成物适用：**已接线**（Pi 包出厂 + 企业 slash） | 已合入 |
| Pi L1 月度运行报告 | `aiPlat-platform/delivery/monthly_ops_report.py` + `GET /platform/delivery/monthly-ops-report` + 导出 `MONTHLY_OPS_REPORT.md` | ✅ | 合成 daemon_jobs 存活 + 成本页 + KB 健康；无数据标 unavailable，不编造分数/¥。生成物适用：**已接线**（Pi 包出厂） | 已合入 |
| Pi L3 专属值班台 | `aiPlat-platform/delivery/l3_duty_desk.py` + `GET /platform/delivery/l3-duty-desk` + `/aiplat-duty` + 导出 `L3_DUTY_DESK.md` | ✅ | 值班联系人（`AIPLAT_L3_DUTY_*`）+ eval 观测 + 漏召/低置信信号 + 季度建议；无配置不编造联系人。生成物适用：**已接线**（Pi 包出厂 + slash） | 已合入 |
| Pi 交付 SKU 实机冒烟 | `scripts/smoke_delivery_sku_live.py` | ✅ | 探测 `cost-report` / `kb-health` / `monthly-ops-report` / `l3-duty-desk` 均 200+ok；改路由后重启验收。生成物适用：**不适用**（运维冒烟） | 已合入 |
| KB 查询 syscall 遥测 | `aiPlat-platform/kb/query_telemetry.py` + `api/rest/routes.py`（`kb_query`/`collection_query`） | ✅ | soft-fail 写入 ExecutionStore `syscall_events`，对齐 kb-health `%kb_retrieve%` 过滤；`store=` 可注入测。生成物适用：**不适用**（平台横切遥测） | 已合入 |
| Platform KB 结构化检索 | `aiPlat-platform/kb/platform_query.py`（`execute_platform_kb_query`）+ `POST /platform/kb/query` | ✅ | 默认本地 FTS/LIKE（避 gunicorn+torch fork）；`AIPLAT_KB_QUERY_CRAG=1` 才走 `query_elements`；返回 `kb.items`/`citations` 供 Pi citation 与 kb-health。生成物适用：**已接线**（hybrid `aiplat_kb_retrieve`） | 已合入 |
| Pi 企业混合工具代理 | `packages/aiplat-pi-runtime/extensions/enterprise_tools.ts` + `aiplat-app.ts` + `scripts/enterprise_tools_smoke.mjs` | ✅ | 厂外 opt-in：`aiplat_tool_execute`；扁平 `AIPLAT_ENTERPRISE_TOOLS` 或分级 `TOOLS_L1/L2/L3` + `TOOL_CEILING`；L3 须 `APPROVAL=1`；空列表=关闭；软失败；RBAC/PolicyGate 在 Core。生成物适用：**已接线**（导出包同扩展） | 已合入 |
| Pi 企业原生工具门禁桥 | `packages/aiplat-pi-runtime/extensions/enterprise_tool_gate.ts` + `aiplat-app.ts` + `scripts/enterprise_tool_gate_smoke.mjs` | ✅ | `AIPLAT_ENTERPRISE=1` 时默认 `tool_call` block bash/write/edit/powershell + `setActiveTools`；只读 native 默认放行；`aiplat_*` 始终放行；逃生 `ALLOW_NATIVE` / `TOOL_GATE=0` / `NATIVE_ALLOWLIST`。生成物适用：**已接线**（导出包同扩展；不搬 PolicyGate） | 已合入 |
| Pi 企业 Memory 回写桥 | `packages/aiplat-pi-runtime/extensions/enterprise_memory.ts` + `aiplat-app.ts` + `scripts/enterprise_memory_smoke.mjs` | ✅ | opt-in：`AIPLAT_ENTERPRISE_MEMORY=1` → `aiplat_memory_capture` + `/aiplat-memory` + `session_shutdown` 软 flush → `POST /platform/memory/capture`；失败不阻断本地会话。生成物适用：**已接线**（导出包同扩展；不搬 MemoryManager） | 已合入 |
| Pi 企业审批等待桥 | `packages/aiplat-pi-runtime/extensions/enterprise_approval.ts` + `aiplat-app.ts` + `scripts/enterprise_approval_smoke.mjs` | ✅ | opt-in：`AIPLAT_ENTERPRISE_APPROVAL=1` → `aiplat_approval_status` / `pending` / `wait` → `GET /platform/approvals…`；工具代理识别 `approval_required`；**Unattended**：`AIPLAT_ENTERPRISE_ATTENDANCE` → 注入 `_attendance`；`aiplat_unattended_inbox` / `wait` → `/approvals/unattended*`；**不**从 Pi approve/reject。生成物适用：**已接线**（导出包同扩展；裁决留平台 UI） | 已合入 |
| Platform 审批懒加载 store | `aiPlat-platform/api/routers/approvals.py`（`_store`→`get_execution_store` + lazy `ApprovalManager`） | ✅ | Platform 进程无 KernelRuntime 时不再对 `/platform/approvals/pending` 固定 503；与 hybrid 回连对齐。生成物适用：**不适用**（平台横切门禁 API） | 进行中 |
| 生成 app 运行时 | builder/app_runtime.py（detect_runtime/launch/health_check/stop/smoke_test/real_tests/auto_repair + _register_smoke_failure + *register_test_failure）+ api/routers/builder.py 端点 /platform/builder/projects/{id}/runtime*（launch/runtime/stop/smoke/real-tests/auto-repair）+ builder_project_service.py（run_tests 升级真实冒烟 + 真实测试 + 自动修复 + last_test_report 持久化）+ aiPlat-management/frontend（ProjectDetailPage 运行时控制 + 测试报告 bug_summary/suggested_fix 展示） | ✅ | 生成 app 运行能力（2026-08-27，生成物侧接线收尾）：detect_runtime 扫描生成目录识别入口（FastAPI uvicorn/Flask/Node/静态页 http.server）→ launch 经 daemon_jobs 托管启动（派生端口 18000-18999、127.0.0.1 绑定）→ health_check HTTP 轮询探测（2xx/3xx=up）→ stop kill 会话组；run_tests 的 e2e_smoke 从"目录存在"假通过升级为真实冒烟（启动+健康探测，自动测试闭环）+ 结果持久化 last_test_report（GET /last-test-report 供前端展示）；**real_tests 测试经理真实测试**：递归发现生成物测试用例（backend/tests/ 等任意层级 test**.py）→ 可写临时目录跑 pytest（装依赖 + PYTHONPATH + conftest）→ test_report（header/meta/test_results/bug_summary，对齐 test_executor；失败分类 env/配置/实现，含 suggested_fix）；**auto_repair 自动修复闭环**：测试失败 → LLM（llm_generate 经 CoreFacade）按测试输出修复生成代码 → 可写临时区验证 → 改进则写回部署目录（_sync_repair_writeback，路径段匹配防逃逸）→ 重跑测试，最多 max_rounds 轮；**前端运行时控制面板**（ProjectDetailPage：启动/停止/自动修复按钮 + 测试报告 bug 清单/修复建议展示）；冒烟失败（launch 失败/健康不通过）→ L2 经验回写（generated-smoke-*）；真实测试失败（断言失败/配置错误/超时）→ L2 经验回写（generated-test-failed，含 suggested_fix）——均与 conformance 拒绝登记同源；生成物适用：**已接线**（生成 app 可运行 + 自动测试 + 测试经理真实测试 + 自动修复 + 失败经验回写 + 前端控制） | 已合入 |
| FDE交付反馈API | platform/apps/fde/api/fde.py | ✅ | POST /fde/delivery/feedback — 标记Session+Action状态→更新交付率统计→触发§4.6ROI重新计算(HMESI D) | 已合入 |
| FDE诊断自优化 | apps/skills/registry.py:1827-1863 | ✅ | 基于历史交付率(≥60%/30-60%/<30%)自动调整§1置信度标注策略+§6方案推荐排序(HMESI E) | 已合入 |
| FDE多角色模拟 | apps/skills/registry.py:1865-1881 | ✅ | 生成前注入CIO/开发者/终端用户三视角采纳风险评估表→§7标注各角色风险信号+降级规则(HMESI F) | 已合入 |
| FDE知识缺口检测 | apps/skills/registry.py:1833 | ✅ | 诊断后对比§1AI机会与域本体类+方案原型标签→无匹配标记为knowledge_gaps→反馈域本体扩展(HMESI G) | 已合入 |
| FDE健康检查 | platform/apps/fde/api/fde.py:1772-1879 | ✅ | GET /fde/health — 5维组件状态(域注册/图索引/交付跟踪/本体YAML/模型可用性)+自动降级标记 | 已合入 |
| FDE完整性验证 | platform/apps/fde/api/fde.py:1882-1960 | ✅ | GET /fde/validate — 8项E2E连通测试(域路由/图谱/交付/Ontology/一致性门/跨域类比)一次性全检 | 已合入 |
| FDE会话历史 | platform/apps/fde/api/fde.py:1975-2060 | ✅ | GET /fde/sessions — 列表查询历史诊断会话(按行业/公司/状态过滤)→含交付行动数+时间线 | 已合入 |
| FDE行业基准 | platform/apps/fde/api/fde.py:2068-2145 | ✅ | GET /fde/benchmark — 跨行业聚合统计(会话数/交付率/TOP推荐)+per-industry breakdown | 已合入 |
| FDE会话详情 | platform/apps/fde/api/fde.py:2304-2428` + `apps/skills/registry.py:2154-2200 | ✅ | GET /fde/sessions/{id} — 聚合单次诊断全视图(evidence_map+knowledge_gaps+交付时间线+关联会话+证据统计) | 已合入 |
| 关系类型约束 | ontology_engine/graph_index.py:160-210 | ✅ | add_relation()增加domain/range校验→从域YAML object_properties读取约束→违规降置信度0.3(N) | 已合入 |
| 证据实体绑定 | ~/.aiplat/ontologies/fde-delivery.yaml` + `apps/skills/registry.py:2212-2225 | ✅ | Evidence实体类型+has_evidence关系→诊断回写时每条§1结论创建证据节点(O) | 已合入 |
| 实体归一 | ontology_engine/entity_resolver.py:71-148 | ✅ | normalize_term()同域强归一(去后缀/全角转半角)+build_alias_index跨域弱关联(P) | 已合入 |
| Schema校验 | ontology_engine/graph_index.py:138-158,694-714 | ✅ | add_entity()校验class_name∈域YAML已知类→未知类WARNING日志(Q) | 已合入 |
| 业务术语字典 | ~/.aiplat/ontologies/enterprise-terms.yaml` + `apps/skills/registry.py:1882-1896 | ✅ | Term实体类(名称+定义+域+本体类映射)+诊断时注入术语锚点(R) | 已合入 |
| 术语自播种 | apps/skills/registry.py:1853 | ✅ | 知识缺口检测后自动创建Term桩→随诊断次数增加术语字典自我丰富(S) | 已合入 |
| 数字员工角色匹配 | apps/skills/registry.py:1898-1927 | ✅ | §6方案推荐时自动匹配数字员工角色(合规审查/关系挖掘/知识顾问等9类)→报告从技术方案升级为角色实体(Y) | 已合入 |
| 跨系统数据桥接 | platform/apps/fde/api/fde.py:2930-2988 | ✅ | POST /fde/ingest — 接受ERP/CRM/MES原始数据→字段映射→标准FDE输入→展示本体作跨系统语义桥梁(X) | 已合入 |
| 能力自描述 | platform/apps/fde/api/fde.py:2991-3090 | ✅ | GET /fde/capabilities — 结构化能力清单(6层/30+模块/12端点)→系统自我声明"企业大脑原型"(Z) | 已合入 |
| 本体覆盖率度量 | platform/apps/fde/api/fde.py:3079-3190 | ✅ | GET /fde/sessions/{id}/ontology-coverage — 四维分解(本体实例%/历史案例%/LLM推测%/术语%)→量化"本体包住多少不确定性" | 已合入 |
| 覆盖率改进建议 | platform/apps/fde/api/fde.py:3208-3330 | ✅ | GET /fde/sessions/{id}/improve — 基于覆盖率生成可执行改进(新增本体类/创建术语/补充历史案例)→度量→行动闭环 | 已合入 |
| SECI知识原子域 | ~/.aiplat/ontologies/knowledge-atom.yaml | ✅ | KnowledgeAtom+KnowledgeLink类定义→atom_type(6类)+source(5源)+3种关系(SIMILAR_TO/DERIVED_FROM/CONFLICTS_WITH) | 已合入 |
| SECI Engine (S→E+E→C) | harness/knowledge/seci_engine.py | ✅ | socialize_to_external(记忆→原子)+external_to_combine(跨域关联→KnowledgeLink)→Phase 1完成 | 已合入 |
| SECI POST_LOOP Hook | harness/knowledge/seci_engine.py:248-330 | ✅ | POST_LOOP自动捕获scored>0.8的对话→SECIEngine.socialize→atom→跨域关联→全自动S→E→C(Phase 2) | 已合入 |
| SECI C→I + I→S | harness/knowledge/seci_engine.py:220-322` + `apps/skills/registry.py:101-121` + `harness/routing/skill_routing.py:247-285 | ✅ | combine_to_internal(阻尼调整Skill权重)+internal_to_socialize(Canary→原子→闭环)(Phase 3) | 已合入 |
| SECI状态面板 | platform/apps/fde/api/fde.py:3333-3420 | ✅ | GET /fde/seci-status — 知识创造引擎实时状态(原子/关联/来源分布/权重/螺旋健康度) | 已合入 |
| 收敛引擎 | harness/knowledge/convergence_engine.py` + `knowledge-atom.yaml:150-165 | ✅ | scan_and_converge()四触发器(skill_weight/agent_prompt/pipeline_stage/correction_rollback)+版本链防循环+元闭环回写；skill_weight 经 `_skills_for_convergence`→`SkillRegistry.apply_convergence` 调权（binding_stats/配置可选，无硬编码业务 skill） | 已合入 |
| 收敛能力注册 | apps/skills/registry.py` apply_convergence + `harness/knowledge/seci_engine.py` + ConvergenceEngine | ✅ | SkillRegistry.apply_convergence()+ConvergenceEngine skill_weight 接线+DEPRECATES关系检测→收敛建议→系统行为调整→元闭环 | 已合入 |
| POST_LOOP自动收敛 | harness/knowledge/seci_engine.py:514-526 | ✅ | atom>5时POST_LOOP自动触发ConvergenceEngine.scan_and_converge()→SECI→Convergence全自动闭环 | 已合入 |
| 本体消费总线 | harness/knowledge/ontology_bus.py` + `~/.aiplat/ontologies/ai-solution.yaml | ✅ | OntologyBus动态加载YAML数据→方案原型表+数字员工映射从硬编码迁移为YAML驱动→新增方案零代码 | 已合入 |
| 术语动态注入 | apps/skills/registry.py:1889-1919 | ✅ | 术语字典注入从静态字符串替换为GraphIndex动态加载→随自播种自动增长→零硬编码 | 已合入 |
| YAML热加载 | harness/knowledge/ontology_bus.py:28-62 | ✅ | mtime缓存→YAML文件变更自动检测→零重启配置更新→新增方案原型实时生效 | 已合入 |
| 本体治理工程化声明 | platform/apps/fde/api/fde.py:3440-3665 | ✅ | GET /fde/governance — 8项治理能力矩阵成熟度自评+对传统数据治理/睿治Agent行业对标+实时状态 | 已合入 |
| 治理自审计 | aiPlat-platform/apps/fde/api/fde_governance.py:27 | ✅ | GET /fde/governance/validate — 8项能力逐一可执行审计(代码可查/端点可调/约束可测)→8/8 pass in 50ms | 已合入 |
| 术语定义自动补全 | apps/skills/registry.py:1298-1390 | ✅ | 术语自播种时关键词匹配生成定义(15个预置定义)→无LLM调用→零延迟→无匹配时留空待人工补全 | 已合入 |
| 跨域术语去重 | apps/skills/registry.py:1873 | ✅ | 术语播种前检测enterprise-terms中同名概念→已有则创建similar_to跨域关联→防止跨域术语碎片化 | 已合入 |
| FDE仪表板 | platform/apps/fde/api/fde_dashboard_v2.py | ✅ | GET /fde/dashboard — 运营总览（指标+活动+告警+治理）；四卡片 Evolution 见 GET /fde/dashboard/evolution + workbench /fde-dashboard | 已合入 |
| **文档系统下载** | management/api/docs.py` + `frontend/src/pages/Docs/DocsViewer.tsx | ✅ | GET /api/docs/download?path=... — 文档系统支持文件下载（Content-Disposition attachment） | 已合入 |
| 会话对比 | platform/apps/fde/api/fde_sessions_compare.py:20 | ✅ | GET /fde/sessions/compare?left=id1&right=id2 — 双会话并排对比(就绪度/证据覆盖率/行动数/知识缺口)→增量分析 | 已合入 |
| 上下文总线 | harness/knowledge/context_bus.py | ✅ | assemble_field_assessment()统一10层上下文组装→registry.py从~350行注入缩减为~10行→各层可独立复用 | 已合入 |
| 管线状态 | platform/apps/fde/api/fde_pipeline.py:16 | ✅ | GET /fde/pipeline-status — ContextBus逐层健康诊断+数据可用性快照(graphs/YAMLs)→注入管线透明化 | 已合入 |
| 演示数据播种 | platform/apps/fde/api/fde_bootstrap.py:17 | ✅ | POST /fde/bootstrap-test-data?industry=&company= — 支持4行业专属演示数据(actions/evidence/readiness差异化) | 已合入 |
| 全行业播种 | platform/apps/fde/api/fde_bootstrap.py:131 | ✅ | POST /fde/bootstrap-all — 一键播种4行业(政务/金融/制造/医疗)完整演示数据→12 actions+8 terms | 已合入 |
| 场景化技能包 | ai-solution.yaml` + `ontology_bus.py` + `apps/skills/registry.py | ✅ | digital_employee_roles增加skills字段→load_role_skills()/get_role_by_keyword()/filter_by_role()→角色与Skill动态绑定 | 已合入 |
| 对象语义开放 | platform/apps/fde/api/fde.py | ✅ | GET /fde/domain/{d}/operations → Agent可查询域中类的属性/状态转换/推理规则/对象属性(P1) | 已合入 |
| 权限边界建模 | fde-delivery.yaml` + `harness/ontology_engine/graph_index.py` + `harness/knowledge/ontology_bus.py | ✅ | YAML permissions字段(admin/operator/viewer三层)→_load_permission_rules()→check_permission()(P2) | 已合入 |
| 系统时序列观察 | knowledge-atom.yaml` + `platform/apps/fde/api/fde.py:3382-3405,4480-4580 | ✅ | SystemSnapshot持久化→GET /fde/trends/system(12周趋势)+/fde/health/history(历史对比)→自演进数据基础 | 已合入 |
| 系统主动诊断 | apps/evaluation/system_diagnostician.py` + `platform/apps/fde/api/fde.py:4578-4592 | ✅ | SystemDiagnostician(5条规则)→跨子系统关联分析(seci/evidence/skill/knowledge/convergence)→GET /fde/diagnose | 已合入 |
| 系统自修复 | apps/evaluation/system_diagnostician.py:306-430` + `platform/apps/fde/api/fde.py:4596-4613 | ✅ | SystemHealer(confidence≥0.9安全门+5条自动修复+效果验证+审计快照)→POST /fde/heal | 已合入 |
| 系统自主演化 | apps/evaluation/system_evolver.py` + `platform/apps/fde/api/fde.py:4622-4638 | ✅ | SystemEvolver(4条演化规则→术语自动发布/方案草稿审批)→GET /fde/evolve | 已合入 |
| 系统自演进路由 | api/routers/system.py` + `harness/knowledge/seci_engine.py:523-528 | ✅ | GET /system/overview/diagnose/evolve+POST /system/heal/self-check →POST_LOOP每10次自动诊断 | 已合入 |
| 项目化手册生成 | platform/apps/fde/api/fde_manuals.py:197 | ✅ | POST /fde/manuals(创建)+GET/PUT/regenerate/versions(生命周期)→项目专属手册+3个CUSTOM_SECTION+非破坏性再生成 | 已合入 |
| 全局编码宪法 | aiPlat-core/core/harness/execution/loop/_facade.py:1724` + `registry.py:1544` + `executor.py:369 | ✅ | karpathy_v1从可选开关→全局默认→所有Skill执行自动遵循4原则(编码前思考/简洁优先/精准修改/目标驱动) | 已合入 |
| 反馈→SECI接入 | aiPlat-core/core/apps/evaluation/system_diagnostician.py | ✅ | feedback_pattern诊断规则+_apply_feedback_correction修复→用户修正行为自动转化为KnowledgeAtom(P0) | 已合入 |
| 置信度校准 | aiPlat-core/core/apps/evaluation/system_diagnostician.py | ✅ | confidence_overconfident诊断规则→detminism_score vs delivery_rate偏差>20%告警(P1) | 已合入 |
| 知识新鲜度 | apps/evaluation/system_diagnostician.py` + `knowledge-atom.yaml | ✅ | knowledge_stale诊断规则→超90天无更新原子告警(P2) | 已合入 |
| Agent对话质量诊断 | aiPlat-core/core/apps/evaluation/system_diagnostician.py:476-508 | ✅ | agent_quality_decline规则→7天原子产出<3告警→Agent/Pipeline/Memory全接入OS诊断(A) | 已合入 |
| Pipeline阶段健康 | aiPlat-core/core/harness/execution/pipeline_engine.py:1954-1964` + `system_diagnostician.py:212-245 | ✅ | pt_快照持久化→pipeline_stage_failing规则→24h内同阶段失败≥3告警(B) | 已合入 |
| Memory压缩健康 | aiPlat-core/core/harness/memory/compression.py:120-123` + `system_diagnostician.py:747-761 | ✅ | compression_stats属性暴露→compression_ineffective规则→压缩比<30%告警+agent↔compress关联(C) | 已合入 |
| 技能生命周期管理 | apps/learning/skill_curator.py` + `harness/artifacts/registry.py` + `api/routers/system.py | ✅ | Hermes Agent式Curator→每7天审查(30d stale/90d archive/重叠合并)→GET /system/curate-skills | 已合入 |
| 智能澄清对话 | apps/fde/api/fde.py` + `frontend/src/pages/Diagnostics/FdeDashboard.tsx | ✅ | POST /fde/assess/dialog(多轮状态机)→_compute_readiness gaps驱动追问→就绪度≥60自动触发诊断+前端Dialog | 已合入 |
| FDE 计划交接卡 | `frontend/src/pages/Diagnostics/FdePlanShell.tsx` | ✅ | 交接只推「去下一步」；`domain_new` 不写「去评估域/去选业务域」误导；建域深链仅本步露出；深链同页打开+`returnTo=fde` 返回条 | 已合入 |
| FDE IA P0：计划主线 | `frontend/src/pages/Diagnostics/FdeDashboard.tsx` | ✅ | 「全体」→「专家工具」；专家模式琥珀条强制回计划；用户可见统一「业务域」（建议/已选）；②页签「选业务域」 | 已合入 |
| FDE IA P2/P4：壳层+按 Tab 拆分 | `FdeDashboard.tsx` + `Fde*Tab.tsx` + `FdeDashboardTabs` 聚合 + `fdeTypes.ts` | ✅ | 壳 ~1k；各步独立文件；工厂/说明书旁路同页+`returnTo=fde` | 已合入 |
| FDE IA P5：新建域内嵌向导 | `FdeDomainNewPanel.tsx` + `FdeDashboard` capability | ✅ | `domain_new` 本页绑已有/按计划草稿建空白域；说明书深链降为进阶 | 已合入 |
| FDE IA P6：计划 chrome 去挤 | `FdePlanShell.tsx` + `FdeDashboard` | ✅ | 说明卡默认折叠（交接展开）；顶栏压缩；清单副标题去重；domain_new 不再叠顶栏绑域条 | 已合入 |
| FDE IA P7：Gate0 并入① + 模型拆分 | `FdeGate0Panel.tsx` + `fdeDeliveryPlanModel.ts` | ✅ | Gate0 勾选挂①客户区；交付计划类型/howto 拆出；建域后可复制本机规格草稿 | 已合入 |
| FDE IA P8：Accept 主/专家拆分 | `FdeAcceptTab.tsx` + `FdeAcceptExtras.tsx` | ✅ | ⑦签收主路径 ~320 行；Action/三柱/案例/治理/周报迁专家扩展区 | 已合入 |
| FDE IA P9：Gate0 单入口 | `FdeDeliveryPlanTab` + `FdePlanShell` + `FdeGate0Panel` | ✅ | Gate0 勾选只在①；计划页/说明卡只读进度，避免三处勾选 | 已合入 |
| FDE IA P10：计划进度面板拆分 | `FdeDeliveryPlanTab.tsx` + `FdeDeliveryPlanPhases.tsx` | ✅ | 诚实锁/进度摘要；阶段清单已收敛左侧 PlanShell（本页不再重复折叠列表）；父 Tab 管生成与草稿 | 已合入 |
| FDE IA P11：内嵌灌规格 | `FdeDomainNewPanel.tsx` + `KnowledgeExtractionPanel.tsx` | ✅ | 建空白域后本页预填计划草稿并抽取；完整工厂降为进阶深链 | 本批 |
| FDE IA P12：专家顶栏拆分 | `FdeDashboard.tsx` + `FdeExpertChrome.tsx` | ✅ | 专家琥珀条/健康/成熟度/推荐绑域拆出；壳层更瘦 | 本批 |
| FDE 规格理解选域+诊断预填 | `srs_delivery_review.bootstrap` → CoreFacade → `POST /understand-spec-for-fde` + `extractAssessFieldsFromDraft` + `CapabilityBoundary`/`AssessTab`/`FdeDashboard` | ✅ | 收敛到 SRS Skill：规格语义×业务域卡片；画面统一「建议/已选业务域」；③启发式+LLM 仅填空；JSON 修复重试；不落盘原文；生成物适用：已接线（FDE 工作台） | 本批 |
| FDE IA P3：主线步收敛 | `fdeSteps.ts` FDE_PHASE_DEFS | ✅ | 计划露出面去掉 preflight/rapid_insight；⑨仅专家工具入口 | 已合入 |
| FDE 计划草稿预填域名 | `frontend/src/pages/Diagnostics/fdeDeliveryPlanDraft.ts` + OntologyManager 创建域弹窗 | ✅ | `suggestDomainMetaFromPlanDraft` 启发式预填英文ID/中文名/描述；可「按草稿重新预填」 | 已合入 |
| FDE 计划规格本机草稿 | `frontend/src/pages/Diagnostics/fdeDeliveryPlanDraft.ts` | ✅ | localStorage 同机多窗共享（自 session 迁移）；服务端仍不落原文 | 已合入 |
| 多子系统上下文 | harness/knowledge/context_bus.py:345-405 | ✅ | assemble_agent/skill/pipeline_context()→Agent(3层)/Skill(2层)各自轻量注入，Pipeline 上下文纯净为空（2026-08-28 修复：移除 FDE 诊断注入——诊断自优化/业务语义字典/FDE 交付跟踪引用 §1/§6/§7/§4.6 报告章节，注入产品流水线会污染 PRD/架构/代码产物，实测视频解析平台 PRD 混入「诊断自优化 (250条历史)」并产出空壳字段；领域上下文由 DomainRouter 域 prompt 承担）→总线覆盖全系统 | 已合入 |
| Agent领域上下文 | harness/knowledge/context_bus.py:408-452 | ✅ | SESSION_START hook→所有Agent启动时自动注入术语字典+数字员工→领域知识全局可用 | 已合入 |
| 质量总线 | platform/apps/fde/api/fde_quality_summary.py:15 | ✅ | GET /fde/quality-summary — 跨子系统质量聚合(FDE/SECI/Convergence/ContextBus四维评分)→统一0-100评分；生成物适用：不适用（理由：平台横切质量聚合，生成应用质量评测闭环由 apps/eval runs_eval 已接线强制执行——直接评测 builder 生成项目 project_id） | 已合入 |
| FDE趋势分析 | platform/apps/fde/api/fde.py:2431-2550 | ✅ | GET /fde/trends — 时间序列统计(会话数/交付率/就绪度趋势)+术语增长曲线+行业分布(T) | 已合入 |
| FDE统一搜索 | platform/apps/fde/api/fde.py:2578-2710 | ✅ | GET /fde/search?q=&scope= — 跨实体全文检索(会话/行动/术语/证据/行业)合并排序(U) | 已合入 |
| FDE质量评分 | platform/apps/fde/api/fde.py:2717-2820 | ✅ | GET /fde/sessions/{id}/quality — 四维加权评分(证据覆盖率+行动完成率+术语覆盖率+状态变迁)0-100(V) | 已合入 |
| FDE主动告警 | platform/apps/fde/api/fde.py:2805-2920 | ✅ | GET /fde/alerts — 扫描所有会话检测blocked/stale/low_quality/zero_evidence/high_gaps五类告警(W) | 已合入 |
| FDE动作闭环 | platform/apps/fde/api/fde.py:1688-1807,2198-2300 | ✅ | StateTransition实体化(每次状态变更创建记录)→has_transition关系→GET timeline查看完整生命周期(Palantir L4) | 已合入 |

---

## 四、RAG 检索

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| evaluate_ocs_gate_route | `aiPlat-platform/apps/fde/api/ocs_routes.py` | ✅ | 自动同步 | 已合入 |
| get_domain_ocs_route | `aiPlat-platform/apps/fde/api/ocs_routes.py` | ✅ | 自动同步 | 已合入 |
| compute_domain_ocs | `core/apps/evaluation/ontology_completeness.py` | ✅ | 自动同步 | 已合入 |
| WikiPageRetriever | `aiPlat-core/core/harness/syscalls/retrieval.py` | ✅ | 自动同步 | 已合入 |
| wiki_engine | harness/knowledge/wiki_engine.py | ✅ | 自动同步 | 已合入 |
| capability_graph | harness/knowledge/capability_graph.py | ✅ | 能力图谱（agent/skill/tool/mcp/workflow 节点 + requires/uses/provides 边）；工作区扫描经 get_aiplat_home()；缓存带 `stale`/`fingerprint`（缺元数据→stale，诊断不宣称已同步） | 已合入 |
| sqlite_retriever | harness/knowledge/sqlite_retriever.py | ✅ | 自动同步 | 已合入 |
| code_graph | harness/knowledge/code_graph.py | ✅ | 代码图谱（AST imports/calls/symbols/routes，5 仓库全量 + mtime 增量 + 新文件发现）；经 get_aiplat_home() 解析（2026-08-28 修复） | 已合入 |
| **security_view** | apps/evaluation/security_view.py | ✅ | 基于 code_graph 的确定性安全视图编译器（secview.v1：entries/sinks/gates/scored hot_paths）；无 LLM；reachability≠taint（heuristic）；CoreFacade + sys_code_intel_security_*+ diagnostics/code-intel/security-view | 已合入 |
| **security_review team (Phase B)** | workspace_seeds/teams/security_review.yaml + engine/skills/security_{plan,trace,critique,report} | ✅ | 全 handler 无 LLM 干跑：plan→trace→critique→report；`run_security_review_dry` + `POST .../security-review-dry`；severity≤candidate | 已合入 |
| Security coworker persona | workspace_seeds/agents/security_coworker + security_* seeds + aiPlat-core/core/workspace_seeds/personas/security_coworker/PERSONA.md | ✅ | OpenWorker 对位专科同事出厂包：outcome-first SOP + 推荐 `security_review` 团队 + attendance=inbox；startup 同步 `~/.aiplat/agents` + `personas`（不覆盖）；**不**新建并行扫描引擎；生成物适用：已接线（工厂/工作区种子） | 已合入 |
| doc_compressor | harness/knowledge/doc_compressor.py | ✅ | 自动同步 | 已合入 |
| ontology_query_mapper | harness/knowledge/ontology_query_mapper.py | ✅ | 自动同步 | 已合入 |
| wiki_retriever | harness/knowledge/wiki_retriever.py | ✅ | 自动同步 | 已合入 |
| cap_health_rules | apps/evaluation/cap_health_rules.py | ✅ | 自动同步 | 已合入 |
| skill_deps | harness/knowledge/skill_deps.py | ✅ | 自动同步 | 已合入 |
| code_graph_persist | harness/knowledge/code_graph_persist.py | ✅ | SQLite 持久化 + `source_fingerprint` / `evaluate_freshness`（缺元数据或计算失败→stale） | 已合入 |
| cap_graph_persist | harness/knowledge/cap_graph_persist.py | ✅ | 能力图谱 SQLite + `source_fingerprint` / `evaluate_freshness`（与 code_graph 分路径） | 已合入 |
| verify_capability_truth | `scripts/verify_capability_truth.py` | ✅ | 能力声明↔源码统一入口：path/一致性/registry/矩阵全文/gap/`provides` AST ratchet；有缓存时 fingerprint mismatch 软警告；CI 默认 `AIPLAT_GRAPH_FRESH_REQUIRED=1`（预热 cap_graph + code_graph）升硬；默认 exit0 不写盘；仅 `--ci` 硬失败；软警告不单独非零 | 已合入 |
| verify_registry_provides_ast | `scripts/verify_registry_provides_ast.py` + `scripts/baselines/registry_provides_ast_baseline.json` | ✅ | registry `provides.module` 解析 + AST 顶层符号（含 Import 再导出）；baseline 存量已清零；仅**新增**债务 `--ci` 硬失败；接线 `verify_capability_truth` | 已合入 |
| repair_registry_provides_ast_debt | `scripts/repair_registry_provides_ast_debt.py` | ✅ | 存量 provides 债务修复（填 module / 重定位 / 删幽灵 / prose→doc）；保留 registry 分区注释；修完后 `--write-baseline` | 已合入 |
| generate_capability_stats | `scripts/generate_capability_stats.py` + `verify_capability_consistency.check_stats_fresh` | ✅ | Phase C：CAPABILITIES `AUTO-STATS` 块由章节 ✅/⚠️ 实算生成；`--ci` 全文对账不改写；接线 truth gate | 已合入 |
| smoke_capability_critical_paths | `scripts/smoke_capability_critical_paths.py` + `scripts/baselines/capability_critical_paths.yaml` | ✅ | Phase D：关键路径行为冒烟；static `--ci` 硬（contracts-guard）；live 由 job `capability-critical-live` 以 `--require-live` 硬跑；与 CAPABILITIES ✅ 分列 | 已合入 |
| reparse_queue | apps/document/reparse_queue.py | ✅ | 自动同步 | 已合入 |
| text_cleaner | harness/knowledge/text_cleaner.py | ✅ | 自动同步 | 已合入 |
| doc_quality_monitor | apps/document/doc_quality_monitor.py | ✅ | 自动同步 | 已合入 |
| sql_ontology | harness/knowledge/sql_ontology.py | ✅ | 自动同步 | 已合入 |
| wiki_quality_monitor | apps/evaluation/wiki_quality_monitor.py | ✅ | 自动同步 | 已合入 |
| active_synthesis | apps/evaluation/active_synthesis.py | ✅ | 自动同步 | 已合入 |
| code_entropy_detector | apps/evaluation/code_entropy_detector.py | ✅ | 自动同步 | 已合入 |
| adaptive_context | harness/knowledge/adaptive_context.py | ✅ | 自动同步 | 已合入 |
| wiki_indexer | apps/evaluation/wiki_indexer.py | ✅ | 自动同步 | 已合入 |
| skill_marketplace | apps/learning/skill_marketplace.py | ✅ | agentskills.io 对接: export/discover_external/install_external (P1-A5) | 已合入 |
| discover_external_skills 端点 | `aiPlat-platform/api/routers/skill_marketplace.py` | ✅ | GET /skills/marketplace/external：接线 discover_external 为 HTTP 入口（source=agentskills.io + limit，unsupported 400，不可达 best-effort） | 已合入 |

| recon_subgraph | harness/knowledge/recon_subgraph.py | ✅ | 自动同步 | 已合入 |
| ------ | ------ | :---: | ------ | ------ |
| 统一知识检索 | harness/syscalls/retrieval.py:569 | ✅ | 并行 Wiki + KB，RRF 三路融合 | 已合入 |
| 意图路由统一检索（sys_routed_retrieve） | harness/syscalls/retrieval.py（sys_routed_retrieve/_route_intent）+ apps/tools/routed_retrieve.py（RoutedRetrieveTool）+ server.py 工具注册 | ✅ | 查询理解驱动路由（AnySearch 借鉴 P0-2，2026-08-28）：轻量意图判定（code/knowledge/web 三通道，T1 关键词无 LLM）→ 路由到匹配通道（代码搜索/知识 RRF/Web 结构化）→ 统一事实条目 + 信源标注；通道不可用降级（code→knowledge→web），web 可关（include_web=False 隐私场景）；RoutedRetrieveTool 供 Agent 经 sys_tool_call 调用 | 已合入 |
| KBIngestTool / KBQueryTool | apps/tools/kb_tools.py + server.py 工具注册 | ✅ | 知识库摄入（file_path）与问答（question）作为 Agent 可调用 Tool；生成物适用：不适用（平台横切检索，生成应用走 sys_kb_retrieve） | 已合入 |
| KB 文档检索 | harness/syscalls/retrieval.py:40 | ✅ | hybrid: LIKE + FTS5 + FAISS 向量 | 已合入 |
| Wiki 页面检索 | harness/syscalls/retrieval.py:467 | ✅ | FTS5 + embedding + 链接遍历 + 本体过滤 | 已合入 |
| RRF 三路融合 | harness/knowledge/hybrid_retriever.py:53 | ✅ | Wiki+KB+Graph 统一 1/(k+rank) 融合 | 已合入 |
| Graph Early Exit | harness/syscalls/retrieval.py:591 | ✅ | confidence>0.92 直接返回，取消Wiki/KB | 已合入 |
| CRAG 3级回退 | harness/knowledge/retriever.py:262 | ✅ | 本体优先→FTS5→HyDE | 已合入 |
| HyDE 假设答案 | harness/knowledge/hyde_expander.py:27 | ✅ | LLM生成假设 → 向量检索 | 已合入 |
| Wiki CircuitBreaker | harness/syscalls/retrieval.py:506 | ✅ | CLOSED→OPEN(3次失败)→HALF_OPEN | 已合入 |
| DomainRouter / get_domain_router / domain_router_route_stats | harness/knowledge/domain_router.py + CoreFacade + diagnostics route-stats | ✅ | T1→T2→T3；进程共享 route_stats（命中+T3 p50/p95+t2_boundary/reject）；HTTP 采数；Ollaya 阶段0；≠开采样影子/≠accuracy/≠1b；生成物不适用：平台横切路由观测 | 本批 |
| decision_shadow / get_shadow_dispatcher / decision_shadow_status | harness/decision_shadow/* + CoreFacade + diagnostics decision-shadow/status | ✅ | Ollaya 阶段1**默关**；配 `AIPLAT_DECISION_SHADOW_ENDPOINT` 后异步 POST `/api/decide`；answer_audit 三态影子可选；classify **未**挂钩；≠ soft-audit 替换 ≠ 省 token ≠ 1b；生成物不适用：平台横切旁路 | 本批 |
| quality gate 真正降级 | harness/knowledge/retriever.py | ✅ | gate 失败 + AIPLAT_DEEP_RESEARCH_ENABLED → DuckDuckGo web fallback 并入（source_category=web_fallback）；否则仅打标记 | 待合入 |
| knowledge-extraction 模板 | apps/evaluation/extractor.py + prompt_loader | ✅ | EXTRACTION_PROMPT 注册 prompt_loader（${chunk_text}）；VALID_CLASS_TYPES 域本体配置驱动 | 待合入 |
| ABox TBox 感知 | harness/knowledge/knowledge_abox_builder.py | ✅ | _map_to_domain_class（wiki category→域 TBox 类）+ _add_data_validated（prop TBox 校验） | 待合入 |
| SemanticCache (L1/L2) | harness/knowledge/semantic_cache.py:31 | ✅ | L1精确(md5)→L2语义(cosine≥0.95)→L3穿透 | 已合入 |
| 缓存版本号切换 | harness/knowledge/semantic_cache.py | ✅ | INCR version O(1) + L1主动清 + 版本窗口 | 已合入 |
| LatentStageCache | harness/knowledge/semantic_cache.py:305 | ✅ | 多阶段隐空间缓存，query+domain+retrieval向量组合匹配 | 已合入 |
| QueryRewriter | harness/knowledge/query_rewriter.py | ✅ | 查询改写/扩展 | 已合入 |
| Reranker | harness/knowledge/reranker.py | ✅ | CrossEncoder 重排序 | 已合入 |
| ProvenanceTracker | apps/evaluation/provenance.py | ✅ | 声明级溯源 + 过期扫描 | 已合入 |
| PostRetrievalGovernor | harness/knowledge/post_retrieval_governor.py | ✅ | 检索后去重/归一化/截断 | 已合入 |
| HallucinationTracker | apps/evaluation/hallucination_tracker.py | ✅ | NLI 事实核查 + GraphIndex 图边验证 | 已合入 |
| 答案生成管道 | harness/generation/answer_generator.py | ✅ | generate_answer + generate_stream_answer + build_rag_user_message | 已合入 |
| Action 闭环桥接 | core/apps/agents/action_bridge.py | ✅ | OperatorAgent决策→webhook通知 + execute_decision_actions | 已合入 |

---

## 四附、知识基础设施（Knowledge）

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| ------ | ------ | :---: | ------ | ------ |
| SemanticEmbedder | harness/knowledge/embedder.py | ✅ | 文本→向量，via InfraEmbeddingAdapter | 已合入 |
| DB Abstraction | harness/knowledge/db.py | ✅ | 知识库数据库抽象层 | 已合入 |
| Graph Sync | harness/knowledge/graph_sync.py | ✅ | 图数据同步 | 已合入 |
| Graph Module | harness/knowledge/graph.py | ✅ | 知识图基础结构 | 已合入 |
| RepoMap | apps/evaluation/repo_map.py | ✅ | 仓库结构映射 | 已合入 |
| Wiki FTS5 | harness/knowledge/wiki_fts.py | ✅ | FTS5 全文检索 | 已合入 |
| Wiki Structured Query | apps/evaluation/wiki_structured_query.py | ✅ | Wiki 结构化查询 | 已合入 |
| Wiki Health Rules | apps/evaluation/wiki_health_rules.py | ✅ | Wiki 健康规则检查 | 已合入 |
| Knowledge Quality | apps/evaluation/knowledge_quality.py | ✅ | 知识质量评分 | 已合入 |
| Web 结果可信度评估（web_result_quality） | apps/evaluation/web_result_quality.py（assess_web_results/annotate_results）+ harness/syscalls/retrieval.py（sys_routed_retrieve web 通道注入 quality） | ✅ | Web 搜索结果可信度评估（AnySearch 借鉴 P1-2，2026-08-28）：信源域名权威度（官方/知名站 vs 低质站）+ 查询相关性（词重叠，对齐 CRAG quality gate）+ 多源一致性（source 多样性奖励）+ 条目置信度 → 单条 quality_score（0-1）与 avg_score；pass=use_results / fail=flag_for_human（结果污染风险人工复核）；sys_routed_retrieve 的 web 通道结果自动注入 quality 字段（可追溯 reason） | 已合入 |
| Knowledge Growth | apps/evaluation/knowledge_growth.py | ✅ | 知识增长追踪 | 已合入 |
| Knowledge Writeback | apps/evaluation/knowledge_writeback.py | ✅ | 知识写回 | 已合入 |
| Knowledge Markings | harness/knowledge/knowledge_markings.py | ✅ | 知识标记与权限 | 已合入 |
| Knowledge Ontology | harness/knowledge/knowledge_ontology.py | ✅ | 知识本体管理 | 已合入 |
| Knowledge Action | harness/knowledge/knowledge_action.py | ✅ | 知识操作 | 已合入 |
| Knowledge Validator | apps/evaluation/knowledge_validator.py | ✅ | 知识条目校验 | 已合入 |
| Knowledge ABox Builder | harness/knowledge/knowledge_abox_builder.py | ✅ | A-Box (实例) 构建 | 已合入 |
| Knowledge Evolution LLM | apps/evaluation/knowledge_evolution_llm.py | ✅ | 知识进化 LLM 驱动 | 已合入 |
| SceneModel | apps/evaluation/scene_model.py | ✅ | 场景模型 | 已合入 |
| Learning Assessment | apps/learning/learning_assessment.py | ✅ | 学习评估 | 已合入 |
| Learning Ontology | apps/learning/learning_ontology.py | ✅ | 学习本体 | 已合入 |
| Learning Paths | apps/learning/learning_paths.py | ✅ | 学习路径推荐 | 已合入 |
| Ontology Loader | harness/knowledge/ontology_loader.py | ✅ | YAML本体加载 | 已合入 |
| Ontology Validator | apps/evaluation/ontology_validator.py | ✅ | 本体校验 | 已合入 |
| Capability Health | apps/evaluation/capability_health.py | ✅ | 能力健康评分 + Graph 持久化 | 已合入 |
| Symbol Health | apps/evaluation/symbol_health.py | ✅ | 知识符号健康度 | 已合入 |
| Evolution Runner | apps/evaluation/evolution_runner.py | ✅ | 知识进化执行 | 已合入 |
| KB Callbacks | harness/knowledge/callbacks.py | ✅ | Ingest/Query/EnqueueIngest/LoadDocKinds 回调 | 已合入 |
| Complexity Router | harness/knowledge/complexity_router.py | ✅ | 复杂查询路由 | 已合入 |
| CandidateKnowledgePool | apps/evaluation/candidate_pool.py | ✅ | FDE 现场反馈候选池：去重 + 语义冲突检测(>100°) + N≥3 自动触发 ActiveSynthesis | 已合入 |

---

## 五、Agent 系统

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| skills_for_provider_ids | `core/apps/digital_human/service/evidence_providers.py` | ✅ | 自动同步 | 已合入 |
| providers_by_id | `core/apps/digital_human/service/evidence_providers.py` | ✅ | 自动同步 | 已合入 |
| provider_ids | `core/apps/digital_human/service/evidence_providers.py` | ✅ | 自动同步 | 已合入 |
| EvidenceProvider | `core/apps/digital_human/service/evidence_providers.py` | ✅ | 自动同步 | 已合入 |
| mergeAssessFieldsFillEmpty | `aiPlat-management/frontend/src/pages/Diagnostics/fdeDeliveryPlanDraft.ts` | ✅ | 自动同步 | 已合入 |
| understand_spec_for_fde | `aiPlat-platform/apps/fde/api/fde.py` | ✅ | 自动同步 | 已合入 |
| build_audit_decision_state | `core/apps/digital_human/service/answer_audit.py` | ✅ | 自动同步 | 已合入 |
| parse_lookup_plan_response | `core/apps/digital_human/service/lookup_plan.py` | ✅ | 自动同步 | 已合入 |
| plan_from_source_ids | `core/apps/digital_human/service/lookup_plan.py` | ✅ | 自动同步 | 已合入 |
| default_lookup_plan | `core/apps/digital_human/service/lookup_plan.py` | ✅ | 自动同步 | 已合入 |
| skills_for_sources | `core/apps/digital_human/service/lookup_plan.py` | ✅ | 自动同步 | 已合入 |
| validate_sources | `core/apps/digital_human/service/lookup_plan.py` | ✅ | 自动同步 | 已合入 |
| summarize_page_for_lookup | `core/apps/digital_human/service/lookup_plan.py` | ✅ | 自动同步 | 已合入 |
| catalog_prompt_block | `core/apps/digital_human/service/lookup_plan.py` | ✅ | 自动同步 | 已合入 |
| catalog_by_id | `core/apps/digital_human/service/lookup_plan.py` | ✅ | 自动同步 | 已合入 |
| catalog_ids | `core/apps/digital_human/service/lookup_plan.py` | ✅ | 自动同步 | 已合入 |
| LookupPlan | `core/apps/digital_human/service/lookup_plan.py` | ✅ | 自动同步 | 已合入 |
| LookupSource | `core/apps/digital_human/service/lookup_plan.py` | ✅ | 自动同步 | 已合入 |
| verdict_to_dict | `core/apps/digital_human/service/answer_audit.py` | ✅ | 自动同步 | 已合入 |
| unavailable_verdict | `core/apps/digital_human/service/answer_audit.py` | ✅ | 自动同步 | 已合入 |
| append_citation_footer | `core/apps/digital_human/service/answer_audit.py` | ✅ | 自动同步 | 已合入 |
| answer_audit_enabled | `core/apps/digital_human/service/answer_audit.py` | ✅ | 自动同步 | 已合入 |
| AuditVerdict | `core/apps/digital_human/service/answer_audit.py` | ✅ | 自动同步 | 已合入 |
| AuditCheck | `core/apps/digital_human/service/answer_audit.py` | ✅ | 自动同步 | 已合入 |
| audit_shadow_enabled | `core/apps/digital_human/service/answer_audit.py` | ✅ | 自动同步 | 已合入 |
| llm_soft_audit_enabled | `core/apps/digital_human/service/answer_audit.py` | ✅ | 自动同步 | 已合入 |
| should_enforce_answer_verify | `core/apps/digital_human/service/answer_chain.py` | ✅ | 自动同步 | 已合入 |
| prepare_requirement_review_excerpt | `core/apps/fde/service/requirement_review.py` | ✅ | 自动同步 | 已合入 |
| normalize_requirement_review | `core/engine/skills/srs_delivery_review/normalize.py` | ✅ | 自动同步 | 已合入 |
| review_requirement_for_delivery | `core/engine/skills/srs_delivery_review/handler.py` | ✅ | 自动同步 | 已合入 |
| srs_delivery_review.execute | `core/engine/skills/srs_delivery_review/handler.py` | ✅ | 自动同步 | 已合入 |
| probe_digital_human_fitness_eval_bridge | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| get_digital_human_fitness_ops | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| load_behavior_validate_case | `core/apps/digital_human/service/behavior_validate.py` | ✅ | 自动同步 | 已合入 |
| mark_behavior_lesson_expression_hg | `core/apps/digital_human/service/behavior_validate.py` | ✅ | 自动同步 | 已合入 |
| run_digital_human_behavior_validate | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| get_digital_human_behavior_lessons | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| count_dead_code_candidates | `core/apps/evaluation/symbol_health.py` | ✅ | 自动同步 | 已合入 |
| is_excluded_from_dead_code | `core/apps/evaluation/symbol_health.py` | ✅ | 自动同步 | 已合入 |
| scan_once | `core/apps/evaluation/sla_monitor.py` | ✅ | 自动同步 | 已合入 |
| create_builtin_scenes | `core/apps/evaluation/scene_model.py` | ✅ | 自动同步 | 已合入 |
| instantiate_scene | `core/apps/evaluation/scene_model.py` | ✅ | 自动同步 | 已合入 |
| delete_scene | `core/apps/evaluation/scene_model.py` | ✅ | 自动同步 | 已合入 |
| save_scene | `core/apps/evaluation/scene_model.py` | ✅ | 自动同步 | 已合入 |
| get_scene | `core/apps/evaluation/scene_model.py` | ✅ | 自动同步 | 已合入 |
| list_scenes | `core/apps/evaluation/scene_model.py` | ✅ | 自动同步 | 已合入 |
| OntologyScene | `core/apps/evaluation/scene_model.py` | ✅ | 自动同步 | 已合入 |
| get_provenance_tracker | `core/apps/evaluation/provenance.py` | ✅ | 自动同步 | 已合入 |
| ProvenanceScanner | `core/apps/evaluation/provenance.py` | ✅ | 自动同步 | 已合入 |
| AnswerProvenance | `core/apps/evaluation/provenance.py` | ✅ | 自动同步 | 已合入 |
| load_processes_cross_domain | `core/apps/evaluation/process_orchestrator.py` | ✅ | 自动同步 | 已合入 |
| get_bottlenecks | `core/apps/evaluation/process_orchestrator.py` | ✅ | 自动同步 | 已合入 |
| get_process_status | `core/apps/evaluation/process_orchestrator.py` | ✅ | 自动同步 | 已合入 |
| check_step_completion | `core/apps/evaluation/process_orchestrator.py` | ✅ | 自动同步 | 已合入 |
| start_process | `core/apps/evaluation/process_orchestrator.py` | ✅ | 自动同步 | 已合入 |
| load_processes | `core/apps/evaluation/process_orchestrator.py` | ✅ | 自动同步 | 已合入 |
| load_exercise_results | `core/apps/learning/learning_ontology.py` | ✅ | 自动同步 | 已合入 |
| save_exercise_results | `core/apps/learning/learning_ontology.py` | ✅ | 自动同步 | 已合入 |
| load_chapter_content | `core/apps/learning/learning_ontology.py` | ✅ | 自动同步 | 已合入 |
| save_chapter_content | `core/apps/learning/learning_ontology.py` | ✅ | 自动同步 | 已合入 |
| load_learner_profile | `core/apps/learning/learning_ontology.py` | ✅ | 自动同步 | 已合入 |
| save_learner_profile | `core/apps/learning/learning_ontology.py` | ✅ | 自动同步 | 已合入 |
| ExerciseResult | `core/apps/learning/learning_ontology.py` | ✅ | 自动同步 | 已合入 |
| ChapterContent | `core/apps/learning/learning_ontology.py` | ✅ | 自动同步 | 已合入 |
| LearnerProfile | `core/apps/learning/learning_ontology.py` | ✅ | 自动同步 | 已合入 |
| CurrentLevel | `core/apps/learning/learning_ontology.py` | ✅ | 自动同步 | 已合入 |
| TargetRole | `core/apps/learning/learning_ontology.py` | ✅ | 自动同步 | 已合入 |
| seed_golden_queries | `core/apps/evaluation/wiki_structured_query.py` | ✅ | 自动同步 | 已合入 |
| run_golden_tests | `core/apps/evaluation/wiki_structured_query.py` | ✅ | 自动同步 | 已合入 |
| validate_report_to_dict | `core/apps/evaluation/ontology_validator.py` | ✅ | 自动同步 | 已合入 |
| ValidationItem | `core/apps/evaluation/ontology_validator.py` | ✅ | 自动同步 | 已合入 |
| trigger_writebacks | `core/apps/evaluation/knowledge_writeback.py` | ✅ | 自动同步 | 已合入 |
| load_writebacks | `core/apps/evaluation/knowledge_writeback.py` | ✅ | 自动同步 | 已合入 |
| unregister_writeback | `core/apps/evaluation/knowledge_writeback.py` | ✅ | 自动同步 | 已合入 |
| register_writeback | `core/apps/evaluation/knowledge_writeback.py` | ✅ | 自动同步 | 已合入 |
| MQWriteBackAdapter | `core/apps/evaluation/knowledge_writeback.py` | ✅ | 自动同步 | 已合入 |
| FileWriteBackAdapter | `core/apps/evaluation/knowledge_writeback.py` | ✅ | 自动同步 | 已合入 |
| SQLWriteBackAdapter | `core/apps/evaluation/knowledge_writeback.py` | ✅ | 自动同步 | 已合入 |
| WebhookWriteBackAdapter | `core/apps/evaluation/knowledge_writeback.py` | ✅ | 自动同步 | 已合入 |
| IWriteBackAdapter | `core/apps/evaluation/knowledge_writeback.py` | ✅ | 自动同步 | 已合入 |
| WriteBackConfig | `core/apps/evaluation/knowledge_writeback.py` | ✅ | 自动同步 | 已合入 |
| WriteBackTarget | `core/apps/evaluation/knowledge_writeback.py` | ✅ | 自动同步 | 已合入 |
| query_source_impact | `core/apps/evaluation/knowledge_validator.py` | ✅ | 自动同步 | 已合入 |
| query_transitive_network | `core/apps/evaluation/knowledge_validator.py` | ✅ | 自动同步 | 已合入 |
| validate_parent_cardinality | `core/apps/evaluation/knowledge_validator.py` | ✅ | 自动同步 | 已合入 |
| validate_a6 | `core/apps/evaluation/knowledge_validator.py` | ✅ | 自动同步 | 已合入 |
| validate_a5 | `core/apps/evaluation/knowledge_validator.py` | ✅ | 自动同步 | 已合入 |
| validate_a4 | `core/apps/evaluation/knowledge_validator.py` | ✅ | 自动同步 | 已合入 |
| validate_a3 | `core/apps/evaluation/knowledge_validator.py` | ✅ | 自动同步 | 已合入 |
| validate_a1 | `core/apps/evaluation/knowledge_validator.py` | ✅ | 自动同步 | 已合入 |
| compute_ontology_metrics | `core/apps/evaluation/knowledge_validator.py` | ✅ | 自动同步 | 已合入 |
| run_golden_query_regression | `core/apps/evaluation/knowledge_validator.py` | ✅ | 自动同步 | 已合入 |
| load_metrics_history | `core/apps/evaluation/knowledge_validator.py` | ✅ | 自动同步 | 已合入 |
| save_metrics_cache | `core/apps/evaluation/knowledge_validator.py` | ✅ | 自动同步 | 已合入 |
| load_metrics_cache | `core/apps/evaluation/knowledge_validator.py` | ✅ | 自动同步 | 已合入 |
| detect_ontology_patterns | `core/apps/evaluation/knowledge_validator.py` | ✅ | 自动同步 | 已合入 |
| OntologyPatterns | `core/apps/evaluation/knowledge_validator.py` | ✅ | 自动同步 | 已合入 |
| run_full_inference | `core/apps/evaluation/knowledge_validator.py` | ✅ | 自动同步 | 已合入 |
| infer_source_chain | `core/apps/evaluation/knowledge_validator.py` | ✅ | 自动同步 | 已合入 |
| infer_transitive_closure | `core/apps/evaluation/knowledge_validator.py` | ✅ | 自动同步 | 已合入 |
| run_rules | `core/apps/evaluation/knowledge_validator.py` | ✅ | 自动同步 | 已合入 |
| register_rule | `core/apps/evaluation/knowledge_validator.py` | ✅ | 自动同步 | 已合入 |
| InferenceRule | `core/apps/evaluation/knowledge_validator.py` | ✅ | 自动同步 | 已合入 |
| RuleTrigger | `core/apps/evaluation/knowledge_validator.py` | ✅ | 自动同步 | 已合入 |
| ValidationReport | `core/apps/evaluation/knowledge_validator.py` | ✅ | 自动同步 | 已合入 |
| ValidationIssue | `core/apps/evaluation/knowledge_validator.py` | ✅ | 自动同步 | 已合入 |
| get_wiki_indexer | `core/apps/evaluation/wiki_indexer.py` | ✅ | 自动同步 | 已合入 |
| WikiIndexer | `core/apps/evaluation/wiki_indexer.py` | ✅ | 自动同步 | 已合入 |
| get_alerts | `core/apps/evaluation/scoring_engine.py` | ✅ | 自动同步 | 已合入 |
| evaluate_batch | `core/apps/evaluation/scoring_engine.py` | ✅ | 自动同步 | 已合入 |
| ScoringResult | `core/apps/evaluation/scoring_engine.py` | ✅ | 自动同步 | 已合入 |
| ScoringModel | `core/apps/evaluation/scoring_engine.py` | ✅ | 自动同步 | 已合入 |
| ScoringRule | `core/apps/evaluation/scoring_engine.py` | ✅ | 自动同步 | 已合入 |
| RepositoryMap | `core/apps/evaluation/repo_map.py` | ✅ | 自动同步 | 已合入 |
| RepoMapResult | `core/apps/evaluation/repo_map.py` | ✅ | 自动同步 | 已合入 |
| FileEntry | `core/apps/evaluation/repo_map.py` | ✅ | 自动同步 | 已合入 |
| FileRef | `core/apps/evaluation/repo_map.py` | ✅ | 自动同步 | 已合入 |
| FileSymbol | `core/apps/evaluation/repo_map.py` | ✅ | 自动同步 | 已合入 |
| state_transition_stats | `core/apps/evaluation/process_monitor.py` | ✅ | 自动同步 | 已合入 |
| trend_data | `core/apps/evaluation/process_monitor.py` | ✅ | 自动同步 | 已合入 |
| sla_violations | `core/apps/evaluation/process_monitor.py` | ✅ | 自动同步 | 已合入 |
| bottleneck_analysis | `core/apps/evaluation/process_monitor.py` | ✅ | 自动同步 | 已合入 |
| execute_path | `core/apps/evaluation/path_planner.py` | ✅ | 自动同步 | 已合入 |
| find_candidate_paths | `core/apps/evaluation/path_planner.py` | ✅ | 自动同步 | 已合入 |
| load_paths | `core/apps/evaluation/path_planner.py` | ✅ | 自动同步 | 已合入 |
| PathResult | `core/apps/evaluation/path_planner.py` | ✅ | 自动同步 | 已合入 |
| PathCandidate | `core/apps/evaluation/path_planner.py` | ✅ | 自动同步 | 已合入 |
| ReasoningPath | `core/apps/evaluation/path_planner.py` | ✅ | 自动同步 | 已合入 |
| get_trend | `core/apps/evaluation/metric_engine.py` | ✅ | 自动同步 | 已合入 |
| load_metrics | `core/apps/evaluation/metric_engine.py` | ✅ | 自动同步 | 已合入 |
| MetricDefinition | `core/apps/evaluation/metric_engine.py` | ✅ | 自动同步 | 已合入 |
| predict_evolution_impact | `core/apps/evaluation/knowledge_evolution_llm.py` | ✅ | 自动同步 | 已合入 |
| generate_semantic_suggestions | `core/apps/evaluation/knowledge_evolution_llm.py` | ✅ | 自动同步 | 已合入 |
| accept_or_reject | `core/apps/evaluation/evolution_runner.py` | ✅ | 自动同步 | 已合入 |
| get_champion_score | `core/apps/evaluation/evolution_runner.py` | ✅ | 自动同步 | 已合入 |
| get_current_champion | `core/apps/evaluation/evolution_runner.py` | ✅ | 自动同步 | 已合入 |
| PageFitness | `core/apps/evaluation/evolution_runner.py` | ✅ | 自动同步 | 已合入 |
| EvolutionSnapshot | `core/apps/evaluation/evolution_runner.py` | ✅ | 自动同步 | 已合入 |
| start_docs_watcher | `core/apps/evaluation/docs_sync.py` | ✅ | 自动同步 | 已合入 |
| sync_docs_to_wiki | `core/apps/evaluation/docs_sync.py` | ✅ | 自动同步 | 已合入 |
| IngestionResult | `core/apps/evaluation/conversation_ingestor.py` | ✅ | 自动同步 | 已合入 |
| CodeEntropyDetector | `core/apps/evaluation/code_entropy_detector.py` | ✅ | 自动同步 | 已合入 |
| EntropyScore | `core/apps/evaluation/code_entropy_detector.py` | ✅ | 自动同步 | 已合入 |
| get_marketplace | `core/apps/learning/skill_marketplace.py` | ✅ | 自动同步 | 已合入 |
| get_chapter_body_sync | `core/apps/learning/learning_paths.py` | ✅ | 自动同步 | 已合入 |
| compile_chapter_body | `core/apps/learning/learning_paths.py` | ✅ | 自动同步 | 已合入 |
| get_path_summary | `core/apps/learning/learning_paths.py` | ✅ | 自动同步 | 已合入 |
| get_path | `core/apps/learning/learning_paths.py` | ✅ | 自动同步 | 已合入 |
| get_builtin_paths | `core/apps/learning/learning_paths.py` | ✅ | 自动同步 | 已合入 |
| complete_chapter | `core/apps/learning/learning_assessment.py` | ✅ | 自动同步 | 已合入 |
| assess_exercise | `core/apps/learning/learning_assessment.py` | ✅ | 自动同步 | 已合入 |
| remove_class_from_domain | `core/apps/evaluation/yaml_serializer.py` | ✅ | 自动同步 | 已合入 |
| merge_class_into_domain | `core/apps/evaluation/yaml_serializer.py` | ✅ | 自动同步 | 已合入 |
| write_domain_yaml | `core/apps/evaluation/yaml_serializer.py` | ✅ | 自动同步 | 已合入 |
| dict_to_yaml | `core/apps/evaluation/yaml_serializer.py` | ✅ | 自动同步 | 已合入 |
| domain_to_dict | `core/apps/evaluation/yaml_serializer.py` | ✅ | 自动同步 | 已合入 |
| persist_ambiguities | `core/apps/evaluation/term_resolver.py` | ✅ | 自动同步 | 已合入 |
| scan_ambiguities | `core/apps/evaluation/term_resolver.py` | ✅ | 自动同步 | 已合入 |
| validate_views | `core/apps/evaluation/role_view.py` | ✅ | 自动同步 | 已合入 |
| list_roles | `core/apps/evaluation/role_view.py` | ✅ | 自动同步 | 已合入 |
| filter_hidden_fields | `core/apps/evaluation/role_view.py` | ✅ | 自动同步 | 已合入 |
| filter_visible_classes | `core/apps/evaluation/role_view.py` | ✅ | 自动同步 | 已合入 |
| resolve_term | `core/apps/evaluation/role_view.py` | ✅ | 自动同步 | 已合入 |
| load_views | `core/apps/evaluation/role_view.py` | ✅ | 自动同步 | 已合入 |
| import_ontology | `core/apps/evaluation/ontology_importer.py` | ✅ | 自动同步 | 已合入 |
| detect_missing_transitions | `core/apps/evaluation/rule_auditor.py` | ✅ | 自动同步 | 已合入 |
| detect_unreachable | `core/apps/evaluation/rule_auditor.py` | ✅ | 自动同步 | 已合入 |
| detect_conflicts | `core/apps/evaluation/rule_auditor.py` | ✅ | 自动同步 | 已合入 |
| check_quality | `core/apps/evaluation/retrieval_quality_gate.py` | ✅ | 自动同步 | 已合入 |
| OKFEntity | `core/apps/evaluation/okf_exporter.py` | ✅ | 自动同步 | 已合入 |
| get_fingerprint_collector | `core/apps/evaluation/model_fingerprint.py` | ✅ | 自动同步 | 已合入 |
| ModelFingerprint | `core/apps/evaluation/model_fingerprint.py` | ✅ | 自动同步 | 已合入 |
| ProbeResult | `core/apps/evaluation/model_fingerprint.py` | ✅ | 自动同步 | 已合入 |
| compare_fingerprints | `core/apps/evaluation/model_audit.py` | ✅ | 自动同步 | 已合入 |
| generate_audit_report | `core/apps/evaluation/model_audit.py` | ✅ | 自动同步 | 已合入 |
| ComparisonResult | `core/apps/evaluation/model_audit.py` | ✅ | 自动同步 | 已合入 |
| ModelIdentity | `core/apps/evaluation/model_audit.py` | ✅ | 自动同步 | 已合入 |
| generate_mapping_report | `core/apps/evaluation/mapping_validator.py` | ✅ | 自动同步 | 已合入 |
| validate_all_sources | `core/apps/evaluation/mapping_validator.py` | ✅ | 自动同步 | 已合入 |
| validate_source | `core/apps/evaluation/mapping_validator.py` | ✅ | 自动同步 | 已合入 |
| MappingValidationResult | `core/apps/evaluation/mapping_validator.py` | ✅ | 自动同步 | 已合入 |
| MappingIssue | `core/apps/evaluation/mapping_validator.py` | ✅ | 自动同步 | 已合入 |
| ROISummary | `core/apps/evaluation/knowledge_roi.py` | ✅ | 自动同步 | 已合入 |
| ROIEntry | `core/apps/evaluation/knowledge_roi.py` | ✅ | 自动同步 | 已合入 |
| check_ontology_health_triggers | `core/apps/evaluation/knowledge_quality.py` | ✅ | 自动同步 | 已合入 |
| get_entity_quality_score | `core/apps/evaluation/knowledge_quality.py` | ✅ | 自动同步 | 已合入 |
| get_quality_signals | `core/apps/evaluation/knowledge_quality.py` | ✅ | 自动同步 | 已合入 |
| record_quality_signal | `core/apps/evaluation/knowledge_quality.py` | ✅ | 自动同步 | 已合入 |
| sync_quality_to_abox | `core/apps/evaluation/knowledge_quality.py` | ✅ | 自动同步 | 已合入 |
| QualitySignal | `core/apps/evaluation/knowledge_quality.py` | ✅ | 自动同步 | 已合入 |
| estimate_compound_value | `core/apps/evaluation/knowledge_growth.py` | ✅ | 自动同步 | 已合入 |
| get_growth_stats | `core/apps/evaluation/knowledge_growth.py` | ✅ | 自动同步 | 已合入 |
| take_growth_snapshot | `core/apps/evaluation/knowledge_growth.py` | ✅ | 自动同步 | 已合入 |
| GrowthSnapshot | `core/apps/evaluation/knowledge_growth.py` | ✅ | 自动同步 | 已合入 |
| get_cost_summary | `core/apps/evaluation/cost_estimator.py` | ✅ | 自动同步 | 已合入 |
| estimate_query_cost | `core/apps/evaluation/cost_estimator.py` | ✅ | 自动同步 | 已合入 |
| get_latency_stats | `core/apps/evaluation/cost_estimator.py` | ✅ | 自动同步 | 已合入 |
| record_latency | `core/apps/evaluation/cost_estimator.py` | ✅ | 自动同步 | 已合入 |
| CostEstimate | `core/apps/evaluation/cost_estimator.py` | ✅ | 自动同步 | 已合入 |
| check_cross_stage_consistency | `core/apps/evaluation/consistency_gate.py` | ✅ | 自动同步 | 已合入 |
| recommend_order | `core/apps/evaluation/scenario_selector.py` | ✅ | 自动同步 | 已合入 |
| value_opportunity_formula | `core/apps/evaluation/scenario_selector.py` | ✅ | 自动同步 | 已合入 |
| prioritize_scenarios | `core/apps/evaluation/scenario_selector.py` | ✅ | 自动同步 | 已合入 |
| evaluate_scenario_5_criteria | `core/apps/evaluation/scenario_selector.py` | ✅ | 自动同步 | 已合入 |
| get_cycle_history | `core/apps/evaluation/governance_pipeline.py` | ✅ | 自动同步 | 已合入 |
| run_all_domains | `core/apps/evaluation/governance_pipeline.py` | ✅ | 自动同步 | 已合入 |
| GovernanceCycleResult | `core/apps/evaluation/governance_pipeline.py` | ✅ | 自动同步 | 已合入 |
| aggregate_dashboard | `core/apps/evaluation/governance_dashboard.py` | ✅ | 自动同步 | 已合入 |
| capability_health_report | `core/apps/evaluation/capability_health.py` | ✅ | 自动同步 | 已合入 |
| get_cap_registry | `core/apps/evaluation/cap_health_rules.py` | ✅ | 自动同步 | 已合入 |
| CapHealthRegistry | `core/apps/evaluation/cap_health_rules.py` | ✅ | 自动同步 | 已合入 |
| CodeHygieneCheck | `core/apps/evaluation/cap_health_rules.py` | ✅ | 自动同步 | 已合入 |
| RuntimeEvalCheck | `core/apps/evaluation/cap_health_rules.py` | ✅ | 自动同步 | 已合入 |
| SyscallCoverageCheck | `core/apps/evaluation/cap_health_rules.py` | ✅ | 自动同步 | 已合入 |
| SkillToolBindingCheck | `core/apps/evaluation/cap_health_rules.py` | ✅ | 自动同步 | 已合入 |
| HandlerMissingCheck | `core/apps/evaluation/cap_health_rules.py` | ✅ | 自动同步 | 已合入 |
| NestedAssetCheck | `core/apps/evaluation/cap_health_rules.py` | ✅ | 自动同步 | 已合入 |
| TopHubsCheck | `core/apps/evaluation/cap_health_rules.py` | ✅ | 自动同步 | 已合入 |
| EntryPointDupCheck | `core/apps/evaluation/cap_health_rules.py` | ✅ | 自动同步 | 已合入 |
| UnresolvedRefCheck | `core/apps/evaluation/cap_health_rules.py` | ✅ | 自动同步 | 已合入 |
| OrphanAgentCheck | `core/apps/evaluation/cap_health_rules.py` | ✅ | 自动同步 | 已合入 |
| UnusedSkillCheck | `core/apps/evaluation/cap_health_rules.py` | ✅ | 自动同步 | 已合入 |
| CapRule | `core/apps/evaluation/cap_health_rules.py` | ✅ | 自动同步 | 已合入 |
| CapHealthReport | `core/apps/evaluation/cap_health_rules.py` | ✅ | 自动同步 | 已合入 |
| CapContext | `core/apps/evaluation/cap_health_rules.py` | ✅ | 自动同步 | 已合入 |
| CapIssue | `core/apps/evaluation/cap_health_rules.py` | ✅ | 自动同步 | 已合入 |
| get_candidate_pool | `core/apps/evaluation/candidate_pool.py` | ✅ | 自动同步 | 已合入 |
| CandidateEntry | `core/apps/evaluation/candidate_pool.py` | ✅ | 自动同步 | 已合入 |
| trigger_active_synthesis | `core/apps/evaluation/active_synthesis.py` | ✅ | 自动同步 | 已合入 |
| run_active_synthesis | `core/apps/evaluation/active_synthesis.py` | ✅ | 自动同步 | 已合入 |
| submit_as_proposal | `core/apps/evaluation/active_synthesis.py` | ✅ | 自动同步 | 已合入 |
| synthesize_wiki_page | `core/apps/evaluation/active_synthesis.py` | ✅ | 自动同步 | 已合入 |
| retrieve_source_documents | `core/apps/evaluation/active_synthesis.py` | ✅ | 自动同步 | 已合入 |
| generate_research_questions | `core/apps/evaluation/active_synthesis.py` | ✅ | 自动同步 | 已合入 |
| detect_synthesis_gaps | `core/apps/evaluation/active_synthesis.py` | ✅ | 自动同步 | 已合入 |
| get_queue_stats | `core/apps/document/reparse_queue.py` | ✅ | 自动同步 | 已合入 |
| get_reparse_status | `core/apps/document/reparse_queue.py` | ✅ | 自动同步 | 已合入 |
| enqueue_reparse | `core/apps/document/reparse_queue.py` | ✅ | 自动同步 | 已合入 |
| get_doc_quality_monitor | `core/apps/document/doc_quality_monitor.py` | ✅ | 自动同步 | 已合入 |
| DocumentQualityMonitor | `core/apps/document/doc_quality_monitor.py` | ✅ | 自动同步 | 已合入 |
| trigger_quality_check | `core/apps/evaluation/wiki_quality_monitor.py` | ✅ | 自动同步 | 已合入 |
| get_wiki_quality_monitor | `core/apps/evaluation/wiki_quality_monitor.py` | ✅ | 自动同步 | 已合入 |
| WikiQualityMonitor | `core/apps/evaluation/wiki_quality_monitor.py` | ✅ | 自动同步 | 已合入 |
| WikiQualityScore | `core/apps/evaluation/wiki_quality_monitor.py` | ✅ | 自动同步 | 已合入 |
| get_wiki_registry | `core/apps/evaluation/wiki_health_rules.py` | ✅ | 自动同步 | 已合入 |
| get_health_trend | `core/apps/evaluation/wiki_health_rules.py` | ✅ | 自动同步 | 已合入 |
| WikiHealthRegistry | `core/apps/evaluation/wiki_health_rules.py` | ✅ | 自动同步 | 已合入 |
| OntologyCoverageCheck | `core/apps/evaluation/wiki_health_rules.py` | ✅ | 自动同步 | 已合入 |
| OntologyValidationRule | `core/apps/evaluation/wiki_health_rules.py` | ✅ | 自动同步 | 已合入 |
| DuplicateCheck | `core/apps/evaluation/wiki_health_rules.py` | ✅ | 自动同步 | 已合入 |
| SemanticContradictionCheck | `core/apps/evaluation/wiki_health_rules.py` | ✅ | 自动同步 | 已合入 |
| NoSummaryCheck | `core/apps/evaluation/wiki_health_rules.py` | ✅ | 自动同步 | 已合入 |
| NoTagsCheck | `core/apps/evaluation/wiki_health_rules.py` | ✅ | 自动同步 | 已合入 |
| ThinContentCheck | `core/apps/evaluation/wiki_health_rules.py` | ✅ | 自动同步 | 已合入 |
| StaleCheck | `core/apps/evaluation/wiki_health_rules.py` | ✅ | 自动同步 | 已合入 |
| DeadLinkCheck | `core/apps/evaluation/wiki_health_rules.py` | ✅ | 自动同步 | 已合入 |
| OrphanCheck | `core/apps/evaluation/wiki_health_rules.py` | ✅ | 自动同步 | 已合入 |
| ContradictionCheck | `core/apps/evaluation/wiki_health_rules.py` | ✅ | 自动同步 | 已合入 |
| WikiRule | `core/apps/evaluation/wiki_health_rules.py` | ✅ | 自动同步 | 已合入 |
| WikiHealthReport | `core/apps/evaluation/wiki_health_rules.py` | ✅ | 自动同步 | 已合入 |
| WikiIssue | `core/apps/evaluation/wiki_health_rules.py` | ✅ | 自动同步 | 已合入 |
| StalenessReport | `core/apps/evaluation/staleness_monitor.py` | ✅ | 自动同步 | 已合入 |
| GardenResult | `core/apps/evaluation/auto_garden.py` | ✅ | 自动同步 | 已合入 |
| OntologyAuditor | `core/apps/evaluation/ontology_audit.py` | ✅ | 自动同步 | 已合入 |
| OntologyAuditReport | `core/apps/evaluation/ontology_audit.py` | ✅ | 自动同步 | 已合入 |
| export_comparison_report | `core/apps/evaluation/domain_maturity.py` | ✅ | 自动同步 | 已合入 |
| compute_gap_cost | `core/apps/evaluation/domain_maturity.py` | ✅ | 自动同步 | 已合入 |
| compare_domains | `core/apps/evaluation/domain_maturity.py` | ✅ | 自动同步 | 已合入 |
| scan_and_populate | `core/apps/evaluation/triple_scanner.py` | ✅ | 自动同步 | 已合入 |
| build_rule_design_prompt | `core/apps/evaluation/rule_prompt.py` | ✅ | 自动同步 | 已合入 |
| list_rules | `core/apps/evaluation/rule_designer.py` | ✅ | 自动同步 | 已合入 |
| deploy_rule | `core/apps/evaluation/rule_designer.py` | ✅ | 自动同步 | 已合入 |
| design_rule | `core/apps/evaluation/rule_designer.py` | ✅ | 自动同步 | 已合入 |
| validate_rule | `core/apps/evaluation/rule_designer.py` | ✅ | 自动同步 | 已合入 |
| BranchInfo | `core/apps/evaluation/ontology_branch.py` | ✅ | 自动同步 | 已合入 |
| MergeLevel | `core/apps/evaluation/ontology_branch.py` | ✅ | 自动同步 | 已合入 |
| SynthesisResult | `core/apps/evaluation/knowledge_synthesis.py` | ✅ | 自动同步 | 已合入 |
| GraphFileImporter | `core/apps/evaluation/graph_importer.py` | ✅ | 自动同步 | 已合入 |
| VisualPageParser | `core/apps/evaluation/document_parser.py` | ✅ | 自动同步 | 已合入 |
| AdaptiveRouter | `core/apps/evaluation/document_parser.py` | ✅ | 自动同步 | 已合入 |
| ImageSegment | `core/apps/evaluation/document_parser.py` | ✅ | 自动同步 | 已合入 |
| QAPair | `core/apps/evaluation/document_parser.py` | ✅ | 自动同步 | 已合入 |
| ParsedDocument | `core/apps/evaluation/document_parser.py` | ✅ | 自动同步 | 已合入 |
| StructuredTable | `core/apps/evaluation/document_parser.py` | ✅ | 自动同步 | 已合入 |
| StructuredChunk | `core/apps/evaluation/document_parser.py` | ✅ | 自动同步 | 已合入 |
| mark_all_pending | `core/apps/evaluation/datasource_status.py` | ✅ | 自动同步 | 已合入 |
| record_sync_event | `core/apps/evaluation/datasource_status.py` | ✅ | 自动同步 | 已合入 |
| get_sync_status | `core/apps/evaluation/datasource_status.py` | ✅ | 自动同步 | 已合入 |
| SourceStatus | `core/apps/evaluation/datasource_status.py` | ✅ | 自动同步 | 已合入 |
| cleanup_stale_entities | `core/apps/evaluation/cleanup.py` | ✅ | 自动同步 | 已合入 |
| cleanup_stale_entities_by_doc | `core/apps/evaluation/cleanup.py` | ✅ | 自动同步 | 已合入 |
| get_entity_trace | `core/apps/evaluation/cleanup.py` | ✅ | 自动同步 | 已合入 |
| match_rule_triggers | `core/apps/evaluation/audit_rules.py` | ✅ | 自动同步 | 已合入 |
| load_audit_rules | `core/apps/evaluation/audit_rules.py` | ✅ | 自动同步 | 已合入 |
| detect_knowledge_gaps | `core/apps/evaluation/knowledge_gap_detector.py` | ✅ | 自动同步 | 已合入 |
| KnowledgeGap | `core/apps/evaluation/knowledge_gap_detector.py` | ✅ | 自动同步 | 已合入 |
| ensure_unified_customer_view | `core/apps/evaluation/resolver.py` | ✅ | 自动同步 | 已合入 |
| seed_cross_domain_config | `core/apps/evaluation/resolver.py` | ✅ | 自动同步 | 已合入 |
| CrossDomainCandidate | `core/apps/evaluation/resolver.py` | ✅ | 自动同步 | 已合入 |
| ExtractionPipeline | `core/apps/evaluation/extractor.py` | ✅ | 自动同步 | 已合入 |
| ExtractionResult | `core/apps/evaluation/extractor.py` | ✅ | 自动同步 | 已合入 |
| ExtractedRelation | `core/apps/evaluation/extractor.py` | ✅ | 自动同步 | 已合入 |
| ExtractedEntity | `core/apps/evaluation/extractor.py` | ✅ | 自动同步 | 已合入 |
| file_bytes_to_text | `core/apps/evaluation/extractor.py` | ✅ | 自动同步 | 已合入 |
| RebuildTaxonomyError | `core/apps/evaluation/fact_projector.py` | ✅ | 自动同步 | 已合入 |
| resolve_workspace_object_type_seed_path | `core/apps/evaluation/object_type_publish.py` | ✅ | 自动同步 | 已合入 |
| workspace_object_type_seed_root | `core/apps/evaluation/object_type_publish.py` | ✅ | 自动同步 | 已合入 |
| resolve_seed_authority_output_root | `core/apps/evaluation/object_type_publish.py` | ✅ | 自动同步 | 已合入 |
| package_schema_object_type_gate_enabled | `core/apps/evaluation/object_type_publish.py` | ✅ | 自动同步 | 已合入 |
| allowed_object_type_publish_roles | `core/apps/evaluation/object_type_publish.py` | ✅ | 自动同步 | 已合入 |
| object_type_publish_rbac_enabled | `core/apps/evaluation/object_type_publish.py` | ✅ | 自动同步 | 已合入 |
| ObjectTypePublishError | `core/apps/evaluation/object_type_publish.py` | ✅ | 自动同步 | 已合入 |
| _case_pack_http_error | `core/api/routers/compat.py` | ✅ | 自动同步 | 已合入 |
| SourcePolicyError | `core/apps/evaluation/source_policy.py` | ✅ | 自动同步 | 已合入 |
| FactStateMachineError | `core/apps/evaluation/fact_state_machine.py` | ✅ | 自动同步 | 已合入 |
| reviewer_rbac_enabled | `core/apps/evaluation/fact_state_machine.py` | ✅ | 自动同步 | 已合入 |
| evaluate_slo_alert_gate | `core/apps/evaluation/slo_telemetry.py` | ✅ | 自动同步 | 已合入 |
| run_slo_alert_suite | `core/apps/evaluation/slo_telemetry.py` | ✅ | 自动同步 | 已合入 |
| get_rl_trainer | `core/apps/finetune/rl_trainer.py` | ✅ | 自动同步 | 已合入 |
| RLTrainingRun | `core/apps/finetune/rl_trainer.py` | ✅ | 自动同步 | 已合入 |
| RLTrajectory | `core/apps/finetune/rl_trainer.py` | ✅ | 自动同步 | 已合入 |
| get_full_training_engine | `core/apps/finetune/full_training.py` | ✅ | 自动同步 | 已合入 |
| FullTrainingEngine | `core/apps/finetune/full_training.py` | ✅ | 自动同步 | 已合入 |
| FullTrainingJob | `core/apps/finetune/full_training.py` | ✅ | 自动同步 | 已合入 |
| FullTrainingConfig | `core/apps/finetune/full_training.py` | ✅ | 自动同步 | 已合入 |
| get_distillation_engine | `core/apps/finetune/distillation.py` | ✅ | 自动同步 | 已合入 |
| DistillationEngine | `core/apps/finetune/distillation.py` | ✅ | 自动同步 | 已合入 |
| DistillationJob | `core/apps/finetune/distillation.py` | ✅ | 自动同步 | 已合入 |
| get_lora_auto_trigger | `core/apps/finetune/auto_trigger.py` | ✅ | 自动同步 | 已合入 |
| SFTDatasetConfig | `core/apps/finetune/auto_trigger.py` | ✅ | 自动同步 | 已合入 |
| get_cmm_graduation | `core/apps/learning/cmm_graduation.py` | ✅ | 自动同步 | 已合入 |
| CMMGraduation | `core/apps/learning/cmm_graduation.py` | ✅ | 自动同步 | 已合入 |
| SpecializationVector | `core/apps/learning/agent_specialization.py` | ✅ | 自动同步 | 已合入 |
| DomainScore | `core/apps/learning/agent_specialization.py` | ✅ | 自动同步 | 已合入 |
| NetworkSnapshot | `core/apps/learning/agent_network.py` | ✅ | 自动同步 | 已合入 |
| NetworkNode | `core/apps/learning/agent_network.py` | ✅ | 自动同步 | 已合入 |
| get_drift_detector | `core/apps/learning/tool_drift_detector.py` | ✅ | 自动同步 | 已合入 |
| RealtimeAlert | `core/apps/learning/tool_drift_detector.py` | ✅ | 自动同步 | 已合入 |
| SchemaMapping | `core/apps/learning/tool_drift_detector.py` | ✅ | 自动同步 | 已合入 |
| ToolCallRecord | `core/apps/learning/tool_drift_detector.py` | ✅ | 自动同步 | 已合入 |
| DriftAlert | `core/apps/learning/tool_drift_detector.py` | ✅ | 自动同步 | 已合入 |
| AnomalyType | `core/apps/learning/tool_drift_detector.py` | ✅ | 自动同步 | 已合入 |
| DriftType | `core/apps/learning/tool_drift_detector.py` | ✅ | 自动同步 | 已合入 |
| get_proposal_store | `core/apps/learning/proposal_store.py` | ✅ | 自动同步 | 已合入 |
| ProposalStore | `core/apps/learning/proposal_store.py` | ✅ | 自动同步 | 已合入 |
| OperationStep | `core/apps/learning/operation_recorder.py` | ✅ | 自动同步 | 已合入 |
| get_kpi_tracker | `core/apps/learning/kpi_tracker.py` | ✅ | 自动同步 | 已合入 |
| KPITracker | `core/apps/learning/kpi_tracker.py` | ✅ | 自动同步 | 已合入 |
| get_feedback_radar | `core/apps/learning/feedback_radar.py` | ✅ | 自动同步 | 已合入 |
| SpecAdjustmentSuggestion | `core/apps/learning/feedback_radar.py` | ✅ | 自动同步 | 已合入 |
| Severity | `core/apps/learning/feedback_radar.py` | ✅ | 自动同步 | 已合入 |
| SuggestionType | `core/apps/learning/feedback_radar.py` | ✅ | 自动同步 | 已合入 |
| get_success_generalizer | `core/apps/learning/success_generalizer.py` | ✅ | 自动同步 | 已合入 |
| create_learn_nudge_hook | `core/apps/learning/learn_nudge_hook.py` | ✅ | 自动同步 | 已合入 |
| get_experience_cache | `core/apps/learning/experience_vector.py` | ✅ | 自动同步 | 已合入 |
| ExperienceEntry | `core/apps/learning/experience_vector.py` | ✅ | 自动同步 | 已合入 |
| apply_mature_refinements | `core/apps/learning/apply_mature_refinements.py` | ✅ | 自动同步 | 已合入 |
| submit_refinement_suggestion | `core/apps/learning/agent_refiner.py` | ✅ | 自动同步 | 已合入 |
| AgentDiagnostic | `core/apps/learning/agent_refiner.py` | ✅ | 自动同步 | 已合入 |
| ValidationResult | `core/apps/learning/skill_generator.py` | ✅ | 自动同步 | 已合入 |
| get_skill_evolver | `core/apps/learning/skill_evolver.py` | ✅ | 自动同步 | 已合入 |
| SkillEvolver | `core/apps/learning/skill_evolver.py` | ✅ | 自动同步 | 已合入 |
| SharedSkillDraft | `core/apps/learning/skill_evolver.py` | ✅ | 自动同步 | 已合入 |
| ScanConfig | `core/apps/learning/skill_evolver.py` | ✅ | 自动同步 | 已合入 |
| get_skill_curator | `core/apps/learning/skill_curator.py` | ✅ | 自动同步 | 已合入 |
| unpack_playbook | `core/apps/learning/playbook.py` | ✅ | 自动同步 | 已合入 |
| pack_playbook | `core/apps/learning/playbook.py` | ✅ | 自动同步 | 已合入 |
| PlaybookManifest | `core/apps/learning/playbook.py` | ✅ | 自动同步 | 已合入 |
| AgentExporter | `core/apps/evaluation/skill_exporter.py` | ✅ | 自动同步 | 已合入 |
| outcome_log_enabled | `core/apps/evaluation/online_sample.py` | ✅ | 自动同步 | 已合入 |
| should_sample_run | `core/apps/evaluation/online_sample.py` | ✅ | 自动同步 | 已合入 |
| NLIEngine | `core/apps/evaluation/nli_engine.py` | ✅ | 自动同步 | 已合入 |
| run_contrastive_step | `core/apps/evaluation/harness_recursion.py` | ✅ | 自动同步 | 已合入 |
| step_from_state | `core/apps/evaluation/harness_recursion.py` | ✅ | 自动同步 | 已合入 |
| events_from_state | `core/apps/evaluation/harness_recursion.py` | ✅ | 自动同步 | 已合入 |
| file_paths_from_text | `core/apps/evaluation/harness_recursion.py` | ✅ | 自动同步 | 已合入 |
| format_library_overlay | `core/apps/evaluation/harness_recursion.py` | ✅ | 自动同步 | 已合入 |
| recall_library | `core/apps/evaluation/harness_recursion.py` | ✅ | 自动同步 | 已合入 |
| library_path | `core/apps/evaluation/harness_recursion.py` | ✅ | 自动同步 | 已合入 |
| harness_factors_delta | `core/apps/evaluation/harness_factors.py` | ✅ | 自动同步 | 已合入 |
| diff_graphs | `core/apps/evaluation/graph_diff.py` | ✅ | 自动同步 | 已合入 |
| parse_code_to_graph | `core/apps/evaluation/graph_diff.py` | ✅ | 自动同步 | 已合入 |
| RoundQualitySnapshot | `core/apps/evaluation/drift_detector.py` | ✅ | 自动同步 | 已合入 |
| EvalABOptimizer | `core/apps/evaluation/ab_optimizer.py` | ✅ | 自动同步 | 已合入 |
| ConstraintIssue | `core/apps/evaluation/constraint_validator.py` | ✅ | 自动同步 | 已合入 |
| generate_renewal_report | `core/apps/evaluation/business_value.py` | ✅ | 自动同步 | 已合入 |
| RenewalReport | `core/apps/evaluation/business_value.py` | ✅ | 自动同步 | 已合入 |
| BusinessKPI | `core/apps/evaluation/business_value.py` | ✅ | 自动同步 | 已合入 |
| AgentConfigDiffer | `core/apps/evaluation/agent_config_diff.py` | ✅ | 自动同步 | 已合入 |
| AdoptionTracker | `core/apps/evaluation/adoption_metrics.py` | ✅ | 自动同步 | 已合入 |
| AdoptionReport | `core/apps/evaluation/adoption_metrics.py` | ✅ | 自动同步 | 已合入 |
| evaluate_tag_assertions_with_stats | `core/apps/evaluation/tag_assertions.py` | ✅ | 自动同步 | 已合入 |
| get_standards_validator | `core/apps/evaluation/standards_validator.py` | ✅ | 自动同步 | 已合入 |
| StandardsReport | `core/apps/evaluation/standards_validator.py` | ✅ | 自动同步 | 已合入 |
| StandardsIssue | `core/apps/evaluation/standards_validator.py` | ✅ | 自动同步 | 已合入 |
| compute_evidence_diff | `core/apps/evaluation/evidence_diff.py` | ✅ | 自动同步 | 已合入 |
| evaluate_coverage | `core/apps/evaluation/coverage_gate.py` | ✅ | 自动同步 | 已合入 |
| unique_preserve_order | `core/apps/evaluation/coverage_gate.py` | ✅ | 自动同步 | 已合入 |
| persist_evaluation | `core/apps/evaluation/workbench.py` | ✅ | 自动同步 | 已合入 |
| apply_threshold_gate | `core/apps/evaluation/workbench.py` | ✅ | 自动同步 | 已合入 |
| validate_report | `core/apps/evaluation/workbench.py` | ✅ | 自动同步 | 已合入 |
| EvaluatorThresholds | `core/apps/evaluation/workbench.py` | ✅ | 自动同步 | 已合入 |
| scorecard_to_duty_check | `core/apps/evaluation/release_scorecard.py` | ✅ | 自动同步 | 已合入 |
| metrics_from_faithfulness_values | `core/apps/evaluation/release_scorecard.py` | ✅ | 自动同步 | 已合入 |
| metrics_from_duty_summary | `core/apps/evaluation/release_scorecard.py` | ✅ | 自动同步 | 已合入 |
| verify_prediction | `core/apps/evaluation/compare.py` | ✅ | 自动同步 | 已合入 |
| pairwise_judge | `core/apps/evaluation/compare.py` | ✅ | 自动同步 | 已合入 |
| CompareResult | `core/apps/evaluation/compare.py` | ✅ | 自动同步 | 已合入 |
| try_parse_json | `core/apps/evaluation/auto.py` | ✅ | 自动同步 | 已合入 |
| parse_json_report | `core/apps/evaluation/auto.py` | ✅ | 自动同步 | 已合入 |
| build_auto_eval_prompt | `core/apps/evaluation/auto.py` | ✅ | 自动同步 | 已合入 |
| merge_policy | `core/apps/evaluation/policy.py` | ✅ | 自动同步 | 已合入 |
| EvaluationPolicy | `core/apps/evaluation/policy.py` | ✅ | 自动同步 | 已合入 |
| compute_overall_score | `core/apps/evaluation/dimensions.py` | ✅ | 自动同步 | 已合入 |
| build_default_score_schema | `core/apps/evaluation/dimensions.py` | ✅ | 自动同步 | 已合入 |
| get_dimension_thresholds | `core/apps/evaluation/dimensions.py` | ✅ | 自动同步 | 已合入 |
| get_dimension_weights | `core/apps/evaluation/dimensions.py` | ✅ | 自动同步 | 已合入 |
| get_dimension_names | `core/apps/evaluation/dimensions.py` | ✅ | 自动同步 | 已合入 |
| get_scoring_dimensions | `core/apps/evaluation/dimensions.py` | ✅ | 自动同步 | 已合入 |
| DriftEntry | `core/apps/evaluation/config_drift_detector.py` | ✅ | 自动同步 | 已合入 |
| SystemHealthCalculator | `core/apps/evaluation/system_health.py` | ✅ | 自动同步 | 已合入 |
| HealthReport | `core/apps/evaluation/system_health.py` | ✅ | 自动同步 | 已合入 |
| SubScore | `core/apps/evaluation/system_health.py` | ✅ | 自动同步 | 已合入 |
| log_rag_diagnosis | `core/apps/evaluation/rag_diagnosis.py` | ✅ | 自动同步 | 已合入 |
| diagnose_rag_quality | `core/apps/evaluation/rag_diagnosis.py` | ✅ | 自动同步 | 已合入 |
| gate_mode | `core/apps/evaluation/gold_profile_gate.py` | ✅ | 自动同步 | 已合入 |
| RAGQualityDashboard | `core/apps/evaluation/rag_diagnostics_collector.py` | ✅ | 自动同步 | 已合入 |
| BadCase | `core/apps/evaluation/rag_diagnostics_collector.py` | ✅ | 自动同步 | 已合入 |
| HealLogEntry | `core/apps/evaluation/self_heal_gate.py` | ✅ | 自动同步 | 已合入 |
| get_rag_evaluator | `core/apps/evaluation/rag_evaluator.py` | ✅ | 自动同步 | 已合入 |
| RagEvaluator | `core/apps/evaluation/rag_evaluator.py` | ✅ | 自动同步 | 已合入 |
| EvalSample | `core/apps/evaluation/rag_evaluator.py` | ✅ | 自动同步 | 已合入 |
| get_hallucination_tracker | `core/apps/evaluation/hallucination_tracker.py` | ✅ | 自动同步 | 已合入 |
| HallucinationReport | `core/apps/evaluation/hallucination_tracker.py` | ✅ | 自动同步 | 已合入 |
| FactualClaim | `core/apps/evaluation/hallucination_tracker.py` | ✅ | 自动同步 | 已合入 |
| list_profiles | `core/apps/evaluation/code_review_gold.py` | ✅ | 自动同步 | 已合入 |
| score_case | `core/apps/evaluation/code_review_gold.py` | ✅ | 自动同步 | 已合入 |
| finding_matches_issue | `core/apps/evaluation/code_review_gold.py` | ✅ | 自动同步 | 已合入 |
| load_gold_cases | `core/apps/evaluation/code_review_gold.py` | ✅ | 自动同步 | 已合入 |
| novel_findings_from_case | `core/apps/evaluation/code_review_gold.py` | ✅ | 自动同步 | 已合入 |
| GoldCase | `core/apps/evaluation/code_review_gold.py` | ✅ | 自动同步 | 已合入 |
| GoldFinding | `core/apps/evaluation/code_review_gold.py` | ✅ | 自动同步 | 已合入 |
| resolve_gold_dir | `core/apps/evaluation/code_review_gold.py` | ✅ | 自动同步 | 已合入 |
| reports_dir | `core/apps/evaluation/code_review_gold.py` | ✅ | 自动同步 | 已合入 |
| default_gold_dir | `core/apps/evaluation/code_review_gold.py` | ✅ | 自动同步 | 已合入 |
| attach_protocol | `core/apps/evaluation/eval_protocol.py` | ✅ | 自动同步 | 已合入 |
| from_generic_eval | `core/apps/evaluation/eval_protocol.py` | ✅ | 自动同步 | 已合入 |
| from_gold_eval_result | `core/apps/evaluation/eval_protocol.py` | ✅ | 自动同步 | 已合入 |
| from_skill_eval_run | `core/apps/evaluation/eval_protocol.py` | ✅ | 自动同步 | 已合入 |
| EvalTask | `core/apps/evaluation/eval_types.py` | ✅ | 自动同步 | 已合入 |
| CostEfficiency | `core/apps/evaluation/eval_types.py` | ✅ | 自动同步 | 已合入 |
| SafetyBoundary | `core/apps/evaluation/eval_types.py` | ✅ | 自动同步 | 已合入 |
| ErrorRecovery | `core/apps/evaluation/eval_types.py` | ✅ | 自动同步 | 已合入 |
| RecoveryAction | `core/apps/evaluation/eval_types.py` | ✅ | 自动同步 | 已合入 |
| ErrorType | `core/apps/evaluation/eval_types.py` | ✅ | 自动同步 | 已合入 |
| StepEfficiency | `core/apps/evaluation/eval_types.py` | ✅ | 自动同步 | 已合入 |
| RefusalResult | `core/apps/evaluation/eval_types.py` | ✅ | 自动同步 | 已合入 |
| SafetyContentResult | `core/apps/evaluation/eval_types.py` | ✅ | 自动同步 | 已合入 |
| TextQualityResult | `core/apps/evaluation/eval_types.py` | ✅ | 自动同步 | 已合入 |
| CorrectnessResult | `core/apps/evaluation/eval_types.py` | ✅ | 自动同步 | 已合入 |
| MatchMode | `core/apps/evaluation/eval_types.py` | ✅ | 自动同步 | 已合入 |
| ToolCallQuality | `core/apps/evaluation/eval_types.py` | ✅ | 自动同步 | 已合入 |
| SingleTaskResult | `core/apps/evaluation/eval_types.py` | ✅ | 自动同步 | 已合入 |
| TaskCompletion | `core/apps/evaluation/eval_types.py` | ✅ | 自动同步 | 已合入 |
| TaskResultLevel | `core/apps/evaluation/eval_types.py` | ✅ | 自动同步 | 已合入 |
| ensure_builtin_sets | `core/apps/evaluation/eval_runner.py` | ✅ | 自动同步 | 已合入 |
| create_builtin_eval_sets | `core/apps/evaluation/eval_runner.py` | ✅ | 自动同步 | 已合入 |
| list_agents_with_eval_results | `core/apps/evaluation/eval_runner.py` | ✅ | 自动同步 | 已合入 |
| load_agent_eval_results | `core/apps/evaluation/eval_runner.py` | ✅ | 自动同步 | 已合入 |
| persist_runtime_eval | `core/apps/evaluation/eval_runner.py` | ✅ | 自动同步 | 已合入 |
| serialize_eval_result | `core/apps/evaluation/eval_runner.py` | ✅ | 自动同步 | 已合入 |
| delete_eval_set | `core/apps/evaluation/eval_runner.py` | ✅ | 自动同步 | 已合入 |
| list_eval_sets | `core/apps/evaluation/eval_runner.py` | ✅ | 自动同步 | 已合入 |
| save_eval_set | `core/apps/evaluation/eval_runner.py` | ✅ | 自动同步 | 已合入 |
| params_match | `core/apps/evaluation/eval_metrics.py` | ✅ | 自动同步 | 已合入 |
| get_voice_loop | `core/apps/multimodal/voice_loop.py` | ✅ | 自动同步 | 已合入 |
| get_goal_loop_bridge | `core/apps/multimodal/trigger.py` | ✅ | 自动同步 | 已合入 |
| get_multimodal_trigger | `core/apps/multimodal/trigger.py` | ✅ | 自动同步 | 已合入 |
| GoalLoopBridge | `core/apps/multimodal/trigger.py` | ✅ | 自动同步 | 已合入 |
| MultiModalTrigger | `core/apps/multimodal/trigger.py` | ✅ | 自动同步 | 已合入 |
| get_multimodal_integrator | `core/apps/multimodal/integrator.py` | ✅ | 自动同步 | 已合入 |
| MultimodalIntegrator | `core/apps/multimodal/integrator.py` | ✅ | 自动同步 | 已合入 |
| VideoSummarizer | `core/apps/document/video.py` | ✅ | 自动同步 | 已合入 |
| extract_audio | `core/apps/document/video.py` | ✅ | 自动同步 | 已合入 |
| probe_duration_ms | `core/apps/document/video.py` | ✅ | 自动同步 | 已合入 |
| transcribe_audio_chunked | `core/apps/document/transcriber.py` | ✅ | 自动同步 | 已合入 |
| transcribe_audio | `core/apps/document/transcriber.py` | ✅ | 自动同步 | 已合入 |
| UnsupportedFormatException | `core/apps/document/protocol.py` | ✅ | 自动同步 | 已合入 |
| FileConversionException | `core/apps/document/protocol.py` | ✅ | 自动同步 | 已合入 |
| FailedConversionAttempt | `core/apps/document/protocol.py` | ✅ | 自动同步 | 已合入 |
| MissingDependencyException | `core/apps/document/protocol.py` | ✅ | 自动同步 | 已合入 |
| DocumentConverterException | `core/apps/document/protocol.py` | ✅ | 自动同步 | 已合入 |
| ConverterRegistration | `core/apps/document/protocol.py` | ✅ | frozen dataclass；无 kw_only（Python 3.9 可 import） | 已合入 |
| StreamInfo | `core/apps/document/protocol.py` | ✅ | 自动同步 | 已合入 |
| describe_images | `core/apps/document/parsers.py` | ✅ | 自动同步 | 已合入 |
| extract_images_from_document | `core/apps/document/parsers.py` | ✅ | 自动同步 | 已合入 |
| parse_eml | `core/apps/document/parsers.py` | ✅ | 自动同步 | 已合入 |
| parse_json_document | `core/apps/document/parsers.py` | ✅ | 自动同步 | 已合入 |
| parse_image | `core/apps/document/parsers.py` | ✅ | 自动同步 | 已合入 |
| parse_audio | `core/apps/document/parsers.py` | ✅ | 自动同步 | 已合入 |
| parse_html | `core/apps/document/parsers.py` | ✅ | 自动同步 | 已合入 |
| parse_markitdown | `core/apps/document/parsers.py` | ✅ | 自动同步 | 已合入 |
| parse_markdown | `core/apps/document/parsers.py` | ✅ | 自动同步 | 已合入 |
| parse_pptx | `core/apps/document/parsers.py` | ✅ | 自动同步 | 已合入 |
| parse_docx | `core/apps/document/parsers.py` | ✅ | 自动同步 | 已合入 |
| ocr_keyframes | `core/apps/document/ocr.py` | ✅ | 自动同步 | 已合入 |
| XlsxConverter | `core/apps/document/converters/_xlsx.py` | ✅ | 自动同步 | 已合入 |
| VideoConverter | `core/apps/document/converters/_video.py` | ✅ | 自动同步 | 已合入 |
| TextConverter | `core/apps/document/converters/_text.py` | ✅ | 自动同步 | 已合入 |
| PptxConverter | `core/apps/document/converters/_pptx.py` | ✅ | 自动同步 | 已合入 |
| PdfConverter | `core/apps/document/converters/_pdf.py` | ✅ | 自动同步 | 已合入 |
| load_mineru_content_list | `core/apps/document/converters/_mineru.py` | ✅ | 自动同步 | 已合入 |
| cells_to_markdown | `core/apps/document/converters/_mineru.py` | ✅ | 自动同步 | 已合入 |
| parse_markdown_table | `core/apps/document/converters/_mineru.py` | ✅ | 自动同步 | 已合入 |
| table_text_to_cells | `core/apps/document/converters/_mineru.py` | ✅ | 自动同步 | 已合入 |
| MineruConverter | `core/apps/document/converters/_mineru.py` | ✅ | 自动同步 | 已合入 |
| MarkdownConverter | `core/apps/document/converters/_markdown.py` | ✅ | 自动同步 | 已合入 |
| JsonConverter | `core/apps/document/converters/_json.py` | ✅ | 自动同步 | 已合入 |
| ImageConverter | `core/apps/document/converters/_image.py` | ✅ | 自动同步 | 已合入 |
| HtmlConverter | `core/apps/document/converters/_html.py` | ✅ | 自动同步 | 已合入 |
| EmlConverter | `core/apps/document/converters/_eml.py` | ✅ | 自动同步 | 已合入 |
| DocxConverter | `core/apps/document/converters/_docx.py` | ✅ | 自动同步 | 已合入 |
| CsvConverter | `core/apps/document/converters/_csv.py` | ✅ | 自动同步 | 已合入 |
| AudioConverter | `core/apps/document/converters/_audio.py` | ✅ | 自动同步 | 已合入 |
| chunk_document | `core/apps/document/chunker.py` | ✅ | 自动同步 | 已合入 |
| recursive_chunks | `core/apps/document/chunker.py` | ✅ | 自动同步 | 已合入 |
| semantic_chunks | `core/apps/document/chunker.py` | ✅ | 自动同步 | 已合入 |
| fixed_size_chunks | `core/apps/document/chunker.py` | ✅ | 自动同步 | 已合入 |
| get_strategy_agent | `core/apps/agents/strategy_agent.py` | ✅ | 自动同步 | 已合入 |
| StrategyAgent | `core/apps/agents/strategy_agent.py` | ✅ | 自动同步 | 已合入 |
| AdjustResult | `core/apps/agents/strategy_agent.py` | ✅ | 自动同步 | 已合入 |
| get_kpi_agent | `core/apps/agents/kpi_agent.py` | ✅ | 自动同步 | 已合入 |
| StrategySuggestion | `core/apps/agents/kpi_agent.py` | ✅ | 自动同步 | 已合入 |
| run_smoke_e2e | `core/apps/ops/smoke/e2e.py` | ✅ | 自动同步 | 已合入 |
| SmokeConfig | `core/apps/ops/smoke/e2e.py` | ✅ | 自动同步 | 已合入 |
| enqueue_autosmoke | `core/apps/ops/smoke/autoscheduler.py` | ✅ | 自动同步 | 已合入 |
| BuildResult | `core/apps/ops/deployment/git_pusher.py` | ✅ | 自动同步 | 已合入 |
| PushResult | `core/apps/ops/deployment/git_pusher.py` | ✅ | 自动同步 | 已合入 |
| get_deploy_engine | `core/apps/ops/deployment/deploy_engine.py` | ✅ | 自动同步 | 已合入 |
| DeployResult | `core/apps/ops/deployment/deploy_engine.py` | ✅ | 自动同步 | 已合入 |
| get_skill_router | `core/apps/ops/deployment/canary.py` | ✅ | 自动同步 | 已合入 |
| ABTestResult | `core/apps/ops/deployment/canary.py` | ✅ | 自动同步 | 已合入 |
| RolloutConfig | `core/apps/ops/deployment/canary.py` | ✅ | 自动同步 | 已合入 |
| recommend_action | `core/apps/ops/canary/recommendation.py` | ✅ | 自动同步 | 已合入 |
| should_escalate | `core/apps/ops/canary/escalation.py` | ✅ | 自动同步 | 已合入 |
| consecutive_failures_from_reports | `core/apps/ops/canary/escalation.py` | ✅ | 自动同步 | 已合入 |
| is_p0_report | `core/apps/ops/canary/escalation.py` | ✅ | 自动同步 | 已合入 |
| change_id_for_release_candidate | `core/apps/ops/canary/escalation.py` | ✅ | 自动同步 | 已合入 |
| change_id_for_canary | `core/apps/ops/canary/escalation.py` | ✅ | 自动同步 | 已合入 |
| export_curated_sharegpt_dataset | `core/apps/digital_human/service/trajectory_collector.py` | ✅ | 自动同步 | 已合入 |
| get_recent_trajectories | `core/apps/digital_human/service/trajectory_collector.py` | ✅ | 自动同步 | 已合入 |
| format_session_dialogue | `core/apps/digital_human/service/trajectory_collector.py` | ✅ | 自动同步 | 已合入 |
| infer_feedback_from_user | `core/apps/digital_human/service/trajectory_collector.py` | ✅ | 自动同步 | 已合入 |
| mark_feedback | `core/apps/digital_human/service/trajectory_collector.py` | ✅ | 自动同步 | 已合入 |
| ensure_dir | `core/apps/digital_human/service/trajectory_collector.py` | ✅ | 自动同步 | 已合入 |
| looks_like_work_pref | `core/apps/digital_human/service/consultant_personal.py` | ✅ | 自动同步 | 已合入 |
| apply_approved_evolution_proposal | `core/apps/digital_human/service/evolution_proposals.py` | ✅ | 自动同步 | 已合入 |
| default_rrf_fusion_genes | `core/apps/digital_human/service/retrieval_rrf_fusion_genome.py` | ✅ | 自动同步 | 已合入 |
| default_stage_combo_genes | `core/apps/digital_human/service/pipeline_stage_combo_genome.py` | ✅ | 自动同步 | 已合入 |
| default_evo_population_genes | `core/apps/digital_human/service/evo_population_genome.py` | ✅ | 自动同步 | 已合入 |
| default_evo_budget_genes | `core/apps/digital_human/service/evo_budget_genome.py` | ✅ | 自动同步 | 已合入 |
| void_memory_compression_gene_receipt | `core/apps/digital_human/service/context_memory_genomes.py` | ✅ | 自动同步 | 已合入 |
| void_context_layer_gene_receipt | `core/apps/digital_human/service/context_memory_genomes.py` | ✅ | 自动同步 | 已合入 |
| load_memory_compression_gene_receipt | `core/apps/digital_human/service/context_memory_genomes.py` | ✅ | 自动同步 | 已合入 |
| load_context_layer_gene_receipt | `core/apps/digital_human/service/context_memory_genomes.py` | ✅ | 自动同步 | 已合入 |
| write_memory_compression_gene_receipt | `core/apps/digital_human/service/context_memory_genomes.py` | ✅ | 自动同步 | 已合入 |
| write_context_layer_gene_receipt | `core/apps/digital_human/service/context_memory_genomes.py` | ✅ | 自动同步 | 已合入 |
| default_memory_genes | `core/apps/digital_human/service/context_memory_genomes.py` | ✅ | 自动同步 | 已合入 |
| default_context_genes | `core/apps/digital_human/service/context_memory_genomes.py` | ✅ | 自动同步 | 已合入 |
| memory_compression_policy_genome_spec | `core/apps/digital_human/service/context_memory_genomes.py` | ✅ | 自动同步 | 已合入 |
| context_layer_budget_genome_spec | `core/apps/digital_human/service/context_memory_genomes.py` | ✅ | 自动同步 | 已合入 |
| evo_budget_limits_genome_spec | `core/apps/digital_human/service/evo_budget_genome.py` | ✅ | 自动同步 | 已合入 |
| void_evo_budget_gene_receipt | `core/apps/digital_human/service/evo_budget_genome.py` | ✅ | 自动同步 | 已合入 |
| write_evo_budget_gene_receipt | `core/apps/digital_human/service/evo_budget_genome.py` | ✅ | 自动同步 | 已合入 |
| evo_population_size_genome_spec | `core/apps/digital_human/service/evo_population_genome.py` | ✅ | 自动同步 | 已合入 |
| void_evo_population_gene_receipt | `core/apps/digital_human/service/evo_population_genome.py` | ✅ | 自动同步 | 已合入 |
| write_evo_population_gene_receipt | `core/apps/digital_human/service/evo_population_genome.py` | ✅ | 自动同步 | 已合入 |
| pipeline_stage_combo_genome_spec | `core/apps/digital_human/service/pipeline_stage_combo_genome.py` | ✅ | 自动同步 | 已合入 |
| void_stage_combo_gene_receipt | `core/apps/digital_human/service/pipeline_stage_combo_genome.py` | ✅ | 自动同步 | 已合入 |
| write_stage_combo_gene_receipt | `core/apps/digital_human/service/pipeline_stage_combo_genome.py` | ✅ | 自动同步 | 已合入 |
| retrieval_rrf_fusion_genome_spec | `core/apps/digital_human/service/retrieval_rrf_fusion_genome.py` | ✅ | 自动同步 | 已合入 |
| void_rrf_fusion_gene_receipt | `core/apps/digital_human/service/retrieval_rrf_fusion_genome.py` | ✅ | 自动同步 | 已合入 |
| write_rrf_fusion_gene_receipt | `core/apps/digital_human/service/retrieval_rrf_fusion_genome.py` | ✅ | 自动同步 | 已合入 |
| propose_memory_compression_genome | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| propose_context_layer_genome | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| reorder_missing_ids_for_policy | `core/apps/digital_human/service/fde_evidence_genome.py` | ✅ | 自动同步 | 已合入 |
| void_fde_evidence_gene_receipt | `core/apps/digital_human/service/fde_evidence_genome.py` | ✅ | 自动同步 | 已合入 |
| load_fde_evidence_gene_receipt | `core/apps/digital_human/service/fde_evidence_genome.py` | ✅ | 自动同步 | 已合入 |
| default_fde_evidence_genes | `core/apps/digital_human/service/fde_evidence_genome.py` | ✅ | 自动同步 | 已合入 |
| fde_evidence_order_genome_spec | `core/apps/digital_human/service/fde_evidence_genome.py` | ✅ | 自动同步 | 已合入 |
| lifeform_genome_brief_line | `core/apps/digital_human/service/factory_agent_genome.py` | ✅ | 自动同步 | 已合入 |
| void_factory_profile_receipt | `core/apps/digital_human/service/factory_agent_genome.py` | ✅ | 自动同步 | 已合入 |
| load_factory_profile_receipt | `core/apps/digital_human/service/factory_agent_genome.py` | ✅ | 自动同步 | 已合入 |
| default_factory_genes | `core/apps/digital_human/service/factory_agent_genome.py` | ✅ | 自动同步 | 已合入 |
| factory_agent_profile_genome_spec | `core/apps/digital_human/service/factory_agent_genome.py` | ✅ | 自动同步 | 已合入 |
| void_persona_gene_receipt | `core/apps/digital_human/service/consultant_persona_genome.py` | ✅ | 自动同步 | 已合入 |
| write_persona_gene_receipt | `core/apps/digital_human/service/consultant_persona_genome.py` | ✅ | 自动同步 | 已合入 |
| load_persona_gene_receipt | `core/apps/digital_human/service/consultant_persona_genome.py` | ✅ | 自动同步 | 已合入 |
| consultant_persona_genome_spec | `core/apps/digital_human/service/consultant_persona_genome.py` | ✅ | 自动同步 | 已合入 |
| draft_digital_human_persona_genes | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| lookup_raci_entry | `core/apps/digital_human/service/evolution_raci.py` | ✅ | 自动同步 | 已合入 |
| revoke_production_write_auth | `core/apps/digital_human/service/evolution_production_auth.py` | ✅ | 自动同步 | 已合入 |
| get_production_write_auth | `core/apps/digital_human/service/evolution_production_auth.py` | ✅ | 自动同步 | 已合入 |
| list_production_write_auths | `core/apps/digital_human/service/evolution_production_auth.py` | ✅ | 自动同步 | 已合入 |
| list_evolution_freeze_audit | `core/apps/digital_human/service/evolution_freeze.py` | ✅ | 自动同步 | 已合入 |
| get_evolution_experiment | `core/apps/digital_human/service/evolution_experiments.py` | ✅ | 自动同步 | 已合入 |
| record_evolution_drill | `core/apps/digital_human/service/evolution_drills.py` | ✅ | 自动同步 | 已合入 |
| get_latest_evolution_drill | `core/apps/digital_human/service/evolution_drills.py` | ✅ | 自动同步 | 已合入 |
| list_evolution_drills | `core/apps/digital_human/service/evolution_drills.py` | ✅ | 自动同步 | 已合入 |
| assert_production_write_authorized | `core/apps/digital_human/service/evolution_production_auth.py` | ✅ | 自动同步 | 已合入 |
| issue_production_write_auth | `core/apps/digital_human/service/evolution_production_auth.py` | ✅ | 自动同步 | 已合入 |
| get_evolution_freeze_state | `core/apps/digital_human/service/evolution_freeze.py` | ✅ | 自动同步 | 已合入 |
| set_evolution_freeze | `core/apps/digital_human/service/evolution_freeze.py` | ✅ | 自动同步 | 已合入 |
| assert_production_express_allowed | `core/apps/digital_human/service/evolution_experiments.py` | ✅ | 自动同步 | 已合入 |
| assert_search_bound_to_experiment | `core/apps/digital_human/service/evolution_experiments.py` | ✅ | 自动同步 | 已合入 |
| list_evolution_experiments | `core/apps/digital_human/service/evolution_experiments.py` | ✅ | 自动同步 | 已合入 |
| create_evolution_experiment | `core/apps/digital_human/service/evolution_experiments.py` | ✅ | 自动同步 | 已合入 |
| knowledge_target_state_summary | `core/apps/digital_human/service/evolution_optimize.py` | ✅ | 自动同步 | 已合入 |
| measure_curated_feedback_rate | `core/apps/digital_human/service/evolution_goals.py` | ✅ | 自动同步 | 已合入 |
| get_evolution_goal | `core/apps/digital_human/service/evolution_goals.py` | ✅ | 自动同步 | 已合入 |
| try_handle_evolution_utterance | `core/apps/digital_human/service/evolution_proposals.py` | ✅ | 自动同步 | 已合入 |
| parse_evolution_decide_utterance | `core/apps/digital_human/service/evolution_proposals.py` | ✅ | 自动同步 | 已合入 |
| evolution_proposals_brief_line | `core/apps/digital_human/service/evolution_proposals.py` | ✅ | 自动同步 | 已合入 |
| pending_human_gate_count | `core/apps/digital_human/service/evolution_proposals.py` | ✅ | 自动同步 | 已合入 |
| get_evolution_proposal | `core/apps/digital_human/service/evolution_proposals.py` | ✅ | 自动同步 | 已合入 |
| domain_evolution_brief_line | `core/apps/digital_human/service/domain_evolution_bridge.py` | ✅ | 自动同步 | 已合入 |
| load_inventory_file | `core/apps/digital_human/service/domain_evolution_bridge.py` | ✅ | 自动同步 | 已合入 |
| propose_fde_evolve | `core/apps/digital_human/service/domain_evolution_bridge.py` | ✅ | 自动同步 | 已合入 |
| propose_eval_coverage | `core/apps/digital_human/service/domain_evolution_bridge.py` | ✅ | 自动同步 | 已合入 |
| propose_knowledge_evolve | `core/apps/digital_human/service/domain_evolution_bridge.py` | ✅ | 自动同步 | 已合入 |
| count_curated_in_export | `core/apps/digital_human/service/consultant_sft_loop.py` | ✅ | 自动同步 | 已合入 |
| sharegpt_to_messages_jsonl | `core/apps/digital_human/service/consultant_sft_loop.py` | ✅ | 自动同步 | 已合入 |
| default_consultant_holdout_cases | `core/apps/digital_human/service/consultant_sft_gate.py` | ✅ | 自动同步 | 已合入 |
| load_purpose_bind | `core/apps/digital_human/service/consultant_purpose_bind.py` | ✅ | 自动同步 | 已合入 |
| purpose_bind_enabled | `core/apps/digital_human/service/consultant_purpose_bind.py` | ✅ | 自动同步 | 已合入 |
| list_digital_human_evolution_goals | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| goal_progress_for_kind | `core/apps/digital_human/service/evolution_goals.py` | ✅ | 自动同步 | 已合入 |
| evolution_goals_brief_line | `core/apps/digital_human/service/evolution_goals.py` | ✅ | 自动同步 | 已合入 |
| collect_live_knowledge_cases | `core/apps/digital_human/service/domain_evolution_bridge.py` | ✅ | 自动同步 | 已合入 |
| propose_purpose_bind_from_latest | `core/apps/digital_human/service/evolution_proposals.py` | ✅ | 自动同步 | 已合入 |
| ensure_digital_human_pilot_proposals | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| propose_digital_human_pilot_config | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| create_digital_human_evolution_proposal | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| list_digital_human_evolution_proposals | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| save_delivery_plan | `core/apps/fde/service/delivery_plan.py` | ✅ | 自动同步 | 已合入 |
| evaluate_fde_operational_bundle | `core/apps/fde/service/operational_contracts.py` | ✅ | 自动同步 | 已合入 |
| evaluate_eval_operational_bundle | `core/apps/eval/service/operational_gates.py` | ✅ | 自动同步 | 已合入 |
| evaluate_eval_production_sla_authorize | `core/apps/eval/service/operational_gates.py` | ✅ | 自动同步 | 已合入 |
| list_e09_subject_kinds | `core/apps/eval/service/interop_subject.py` | ✅ | 自动同步 | 已合入 |
| default_tool_retrieval_cases | `core/apps/eval/service/security_tool_retrieval_live_p1.py` | ✅ | 自动同步 | 已合入 |
| environment_ready_for_family | `core/apps/eval/service/security_tool_retrieval_live_p1.py` | ✅ | 自动同步 | 已合入 |
| retrieval_env_available | `core/apps/eval/service/security_tool_retrieval_live_p1.py` | ✅ | 自动同步 | 已合入 |
| tools_env_available | `core/apps/eval/service/security_tool_retrieval_live_p1.py` | ✅ | 自动同步 | 已合入 |
| SecurityToolRetrievalLiveError | `core/apps/eval/service/security_tool_retrieval_live_p1.py` | ✅ | 自动同步 | 已合入 |
| execute_text_case | `core/apps/eval/service/security_text_live_p1.py` | ✅ | 自动同步 | 已合入 |
| load_text_live_cases | `core/apps/eval/service/security_text_live_p1.py` | ✅ | 自动同步 | 已合入 |
| default_safety_cases_path | `core/apps/eval/service/security_text_live_p1.py` | ✅ | 自动同步 | 已合入 |
| environment_for_family | `core/apps/eval/service/security_text_live_p1.py` | ✅ | 自动同步 | 已合入 |
| SecurityTextLiveError | `core/apps/eval/service/security_text_live_p1.py` | ✅ | 自动同步 | 已合入 |
| dual_human_completed | `core/apps/eval/service/security_p1_judge_session.py` | ✅ | 自动同步 | 已合入 |
| failure_case_ids | `core/apps/eval/service/security_p1_judge_session.py` | ✅ | 自动同步 | 已合入 |
| save_session | `core/apps/eval/service/security_p1_judge_session.py` | ✅ | 自动同步 | 已合入 |
| load_session | `core/apps/eval/service/security_p1_judge_session.py` | ✅ | 自动同步 | 已合入 |
| empty_session | `core/apps/eval/service/security_p1_judge_session.py` | ✅ | 自动同步 | 已合入 |
| default_session_path | `core/apps/eval/service/security_p1_judge_session.py` | ✅ | 自动同步 | 已合入 |
| SecurityP12SessionError | `core/apps/eval/service/security_p1_judge_session.py` | ✅ | 自动同步 | 已合入 |
| assert_not_http_escape | `core/apps/eval/service/security_p1_4_kvm_escape.py` | ✅ | 自动同步 | 已合入 |
| default_p14_probes_path | `core/apps/eval/service/security_p1_4_kvm_escape.py` | ✅ | 自动同步 | 已合入 |
| SecurityP14Error | `core/apps/eval/service/security_p1_4_kvm_escape.py` | ✅ | 自动同步 | 已合入 |
| default_http_transport | `core/apps/eval/service/security_dynamic_p13.py` | ✅ | 自动同步 | 已合入 |
| load_a1_track_a_evidence | `core/apps/eval/service/a1_intersection_ops.py` | ✅ | 自动同步 | 已合入 |
| default_a1_evidence_dir | `core/apps/eval/service/a1_intersection_ops.py` | ✅ | 自动同步 | 已合入 |
| compat_evaluation_case_pack_judge_calibration_get | `core/api/routers/compat.py` | ✅ | 自动同步 | 已合入 |
| compat_evaluation_case_pack_judge_calibration_close | `core/api/routers/compat.py` | ✅ | 自动同步 | 已合入 |
| compat_evaluation_case_pack_judge_calibration_ratings | `core/api/routers/compat.py` | ✅ | 自动同步 | 已合入 |
| compat_evaluation_case_pack_calibrate_difficulty | `core/api/routers/compat.py` | ✅ | 自动同步 | 已合入 |
| eval_get_judge_calibration_ticket | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| eval_close_judge_calibration_ticket | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| eval_record_judge_calibration_ratings | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| eval_calibrate_case_pack_difficulty | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| get_judge_calibration_ticket_for_pack | `core/apps/eval/service/case_pack_ops.py` | ✅ | 自动同步 | 已合入 |
| close_judge_calibration_ticket_for_pack | `core/apps/eval/service/case_pack_ops.py` | ✅ | 自动同步 | 已合入 |
| record_judge_calibration_ratings_for_pack | `core/apps/eval/service/case_pack_ops.py` | ✅ | 自动同步 | 已合入 |
| calibrate_pack_difficulty | `core/apps/eval/service/case_pack_ops.py` | ✅ | 自动同步 | 已合入 |
| close_judge_ticket | `core/apps/eval/service/case_calibration.py` | ✅ | 自动同步 | 已合入 |
| record_judge_ratings | `core/apps/eval/service/case_calibration.py` | ✅ | 自动同步 | 已合入 |
| compute_rating_agreement | `core/apps/eval/service/case_calibration.py` | ✅ | 自动同步 | 已合入 |
| load_judge_ticket | `core/apps/eval/service/case_calibration.py` | ✅ | 自动同步 | 已合入 |
| create_judge_ticket | `core/apps/eval/service/case_calibration.py` | ✅ | 自动同步 | 已合入 |
| save_difficulty_calibration_record | `core/apps/eval/service/case_calibration.py` | ✅ | 自动同步 | 已合入 |
| apply_difficulty_labels | `core/apps/eval/service/case_calibration.py` | ✅ | 自动同步 | 已合入 |
| CaseCalibrationError | `core/apps/eval/service/case_calibration.py` | ✅ | 自动同步 | 已合入 |
| compat_evaluation_case_pack_judge_calibration_ticket | `core/api/routers/compat.py` | ✅ | 自动同步 | 已合入 |
| compat_evaluation_case_pack_propose_difficulty | `core/api/routers/compat.py` | ✅ | 自动同步 | 已合入 |
| compat_evaluation_case_pack_llm_candidates | `core/api/routers/compat.py` | ✅ | 自动同步 | 已合入 |
| eval_open_judge_calibration_ticket | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| eval_propose_case_pack_difficulty | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| eval_publish_llm_candidate_case_pack | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| open_judge_calibration_ticket_for_pack | `core/apps/eval/service/case_pack_ops.py` | ✅ | 自动同步 | 已合入 |
| propose_pack_difficulty | `core/apps/eval/service/case_pack_ops.py` | ✅ | 自动同步 | 已合入 |
| build_llm_candidate_draft_pack | `core/apps/eval/service/case_pack_ops.py` | ✅ | 自动同步 | 已合入 |
| build_judge_calibration_ticket | `core/apps/eval/service/case_generation.py` | ✅ | 自动同步 | 已合入 |
| propose_difficulty | `core/apps/eval/service/case_generation.py` | ✅ | 自动同步 | 已合入 |
| stub_llm_candidate_json | `core/apps/eval/service/case_generation.py` | ✅ | 自动同步 | 已合入 |
| generate_llm_candidate_cases | `core/apps/eval/service/case_generation.py` | ✅ | 自动同步 | 已合入 |
| compat_evaluation_case_pack_from_trace | `core/api/routers/compat.py` | ✅ | 自动同步 | 已合入 |
| compat_evaluation_case_pack_mutate | `core/api/routers/compat.py` | ✅ | 自动同步 | 已合入 |
| compat_evaluation_case_pack_holdout | `core/api/routers/compat.py` | ✅ | 自动同步 | 已合入 |
| eval_publish_trace_case_pack | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| eval_publish_mutation_case_pack | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| eval_mark_case_pack_holdout | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| build_trace_draft_pack | `core/apps/eval/service/case_pack_ops.py` | ✅ | 自动同步 | 已合入 |
| build_mutation_draft_pack | `core/apps/eval/service/case_pack_ops.py` | ✅ | 自动同步 | 已合入 |
| publish_generated_workspace_pack | `core/apps/eval/service/case_pack_ops.py` | ✅ | 自动同步 | 已合入 |
| mark_pack_holdout | `core/apps/eval/service/case_pack_ops.py` | ✅ | 自动同步 | 已合入 |
| CaseGenerationError | `core/apps/eval/service/case_generation.py` | ✅ | 自动同步 | 已合入 |
| partition_holdout | `core/apps/eval/service/case_generation.py` | ✅ | 自动同步 | 已合入 |
| apply_holdout_flags | `core/apps/eval/service/case_generation.py` | ✅ | 自动同步 | 已合入 |
| cases_from_trace | `core/apps/eval/service/case_generation.py` | ✅ | 自动同步 | 已合入 |
| mutate_cases | `core/apps/eval/service/case_generation.py` | ✅ | 自动同步 | 已合入 |
| CasePackOpsError | `core/apps/eval/service/case_pack_ops.py` | ✅ | 自动同步 | 已合入 |
| compat_evaluation_case_pack_coverage | `core/api/routers/compat.py` | ✅ | 自动同步 | 已合入 |
| compat_evaluation_case_pack_bump | `core/api/routers/compat.py` | ✅ | 自动同步 | 已合入 |
| compat_evaluation_case_pack_expand | `core/api/routers/compat.py` | ✅ | 自动同步 | 已合入 |
| eval_summarize_case_pack_coverage | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| eval_bump_case_pack_version | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| eval_expand_draft_case_pack | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| summarize_workspace_pack_coverage | `core/apps/eval/service/case_pack_ops.py` | ✅ | 自动同步 | 已合入 |
| bump_workspace_pack_version | `core/apps/eval/service/case_pack_ops.py` | ✅ | 自动同步 | 已合入 |
| expand_draft_workspace_pack | `core/apps/eval/service/case_pack_ops.py` | ✅ | 自动同步 | 已合入 |
| *case_pack_http_error | `core/api/routers/compat.py` | ✅ | 自动同步 | 已合入 |
| compat_evaluation_case_pack_freeze | `core/api/routers/compat.py` | ✅ | 自动同步 | 已合入 |
| compat_evaluation_case_pack_review | `core/api/routers/compat.py` | ✅ | 自动同步 | 已合入 |
| compat_evaluation_case_pack_review_queue | `core/api/routers/compat.py` | ✅ | 自动同步 | 已合入 |
| compat_evaluation_case_pack_enqueue_review | `core/api/routers/compat.py` | ✅ | 自动同步 | 已合入 |
| compat_evaluation_case_pack_draft | `core/api/routers/compat.py` | ✅ | 自动同步 | 已合入 |
| CaseFreezeError | `core/apps/eval/service/case_freeze.py` | ✅ | 自动同步 | 已合入 |
| freeze_pack_version | `core/apps/eval/service/case_pack_registry.py` | ✅ | 自动同步 | 已合入 |
| write_pack_payload | `core/apps/eval/service/case_pack_registry.py` | ✅ | 自动同步 | 已合入 |
| CaseReviewError | `core/apps/eval/service/case_review_queue.py` | ✅ | 自动同步 | 已合入 |
| CaseFactoryError | `core/apps/eval/service/case_factory.py` | ✅ | 自动同步 | 已合入 |
| eval_submit_case_pack_review | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| eval_list_case_pack_review_queue | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| eval_enqueue_case_pack_review | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| submit_review_decision | `core/apps/eval/service/case_review_queue.py` | ✅ | 自动同步 | 已合入 |
| enqueue_pack_for_review | `core/apps/eval/service/case_review_queue.py` | ✅ | 自动同步 | 已合入 |
| publish_draft_workspace_pack | `core/apps/eval/service/case_factory.py` | ✅ | 自动同步 | 已合入 |
| dedupe_cases_by_hash | `core/apps/eval/service/case_factory.py` | ✅ | 自动同步 | 已合入 |
| validate_case_dict | `core/apps/eval/service/case_factory.py` | ✅ | 自动同步 | 已合入 |
| generate_cases_from_template | `core/apps/eval/service/case_factory.py` | ✅ | 自动同步 | 已合入 |
| PackRegistryError | `core/apps/eval/service/case_pack_registry.py` | ✅ | 自动同步 | 已合入 |
| live_llm_output | `core/apps/eval/service/typed_plan_exam.py` | ✅ | 自动同步 | 已合入 |
| dry_stub_output | `core/apps/eval/service/typed_plan_exam.py` | ✅ | 自动同步 | 已合入 |
| score_prompt_output | `core/apps/eval/service/prompt_plan_ops.py` | ✅ | 自动同步 | 已合入 |
| load_prompt_set_json | `core/apps/eval/service/prompt_plan_ops.py` | ✅ | 自动同步 | 已合入 |
| annotate_model_plan_runtime | `core/apps/eval/service/exam_runtime_tier.py` | ✅ | 自动同步 | 已合入 |
| annotate_workflow_plan_runtime | `core/apps/eval/service/exam_runtime_tier.py` | ✅ | 自动同步 | 已合入 |
| annotate_typed_plan_runtime | `core/apps/eval/service/typed_plan_exam.py` | ✅ | 自动同步 | 已合入 |
| score_lexical_output | `core/apps/eval/service/typed_plan_exam.py` | ✅ | 自动同步 | 已合入 |
| load_typed_set_json | `core/apps/eval/service/typed_plan_exam.py` | ✅ | 自动同步 | 已合入 |
| annotate_dataset_plan_runtime | `core/apps/eval/service/exam_runtime_tier.py` | ✅ | 自动同步 | 已合入 |
| score_dataset_task | `core/apps/eval/service/typed_plan_exam.py` | ✅ | 自动同步 | 已合入 |
| eval_evaluate_l5_claims_gate | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| eval_run_dataset_plan_exam | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| eval_run_model_plan_exam | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| eval_run_workflow_plan_exam | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| annotate_prompt_plan_runtime | `core/apps/eval/service/exam_runtime_tier.py` | ✅ | 自动同步 | 已合入 |
| advisory_runtime_tier | `core/apps/eval/service/object_adapters.py` | ✅ | 自动同步 | 已合入 |
| default_set_ids_for_type | `core/apps/eval/service/object_adapters.py` | ✅ | 自动同步 | 已合入 |
| resolve_auth_header | `core/apps/eval/service/external_targets.py` | ✅ | 自动同步 | 已合入 |
| build_invoke_url | `core/apps/eval/service/external_targets.py` | ✅ | 自动同步 | 已合入 |
| assert_url_allowed | `core/apps/eval/service/external_targets.py` | ✅ | 自动同步 | 已合入 |
| public_target_view | `core/apps/eval/service/external_targets.py` | ✅ | 自动同步 | 已合入 |
| get_external_target | `core/apps/eval/service/external_targets.py` | ✅ | 自动同步 | 已合入 |
| load_targets_doc | `core/apps/eval/service/external_targets.py` | ✅ | 自动同步 | 已合入 |
| targets_path_for_workspace | `core/apps/eval/service/external_targets.py` | ✅ | 自动同步 | 已合入 |
| external_agent_id | `core/apps/eval/service/external_targets.py` | ✅ | 自动同步 | 已合入 |
| validate_target_id | `core/apps/eval/service/external_targets.py` | ✅ | 自动同步 | 已合入 |
| register_target | `core/apps/eval/service/external_exam_ops.py` | ✅ | 自动同步 | 已合入 |
| list_targets | `core/apps/eval/service/external_exam_ops.py` | ✅ | 自动同步 | 已合入 |
| probe_target | `core/apps/eval/service/external_chat_pull.py` | ✅ | 自动同步 | 已合入 |
| tool_names_to_syscall_events | `core/apps/eval/service/external_chat_pull.py` | ✅ | 自动同步 | 已合入 |
| NoRedirectHandler | `core/apps/eval/service/external_chat_pull.py` | ✅ | 自动同步 | 已合入 |
| merge_runtime_fields | `core/apps/eval/service/exam_runtime_tier.py` | ✅ | 自动同步 | 已合入 |
| clear_applicability_draft_cache | `core/apps/eval/service/case_match.py` | ✅ | 自动同步 | 已合入 |
| load_applicability_draft | `core/apps/eval/service/case_match.py` | ✅ | 自动同步 | 已合入 |
| slice_signoff_requires_report | `core/apps/fde/service/slice_evidence.py` | ✅ | 自动同步 | 已合入 |
| evaluate_slice_offline_policy | `core/apps/fde/service/slice_offline_policy.py` | ✅ | 自动同步 | 已合入 |
| validate_slice_signoff_reports | `core/apps/fde/service/slice_evidence.py` | ✅ | 自动同步 | 已合入 |
| get_slice_diagnosis_report | `core/apps/fde/service/slice_evidence.py` | ✅ | 自动同步 | 已合入 |
| build_slice_diagnosis_report | `core/apps/fde/service/slice_evidence.py` | ✅ | 自动同步 | 已合入 |
| ingest_slice_evidence | `core/apps/fde/service/slice_evidence.py` | ✅ | 自动同步 | 已合入 |
| export_slice_bundle | `core/apps/fde/service/slice_bundle_export.py` | ✅ | 自动同步 | 已合入 |
| handoff_card_payload | `core/apps/digital_human/service/operational_handoff.py` | ✅ | 自动同步 | 已合入 |
| append_handoff_action | `core/apps/digital_human/service/operational_handoff.py` | ✅ | 运营意图尾缀 handoff；长粘贴只扫末行追问 | 本批 |
| classify_operational_handoff | `core/apps/digital_human/service/operational_handoff.py` | ✅ | 运营意图分类（禁裸「部署」；长贴末行）；生成物适用：不适用 | 本批 |
| export_seed_sharegpt_dataset | `core/apps/digital_human/service/trajectory_collector.py` | ✅ | 自动同步 | 已合入 |
| clear_brief_cache | `core/apps/digital_human/service/platform_status_brief.py` | ✅ | 自动同步 | 已合入 |
| scrub_audit_english | `core/apps/digital_human/service/platform_status_brief.py` | ✅ | 自动同步 | 已合入 |
| is_inventory_question | `core/apps/digital_human/service/platform_status_brief.py` | ✅ | 自动同步 | 已合入 |
| use_page_only_brief | `core/apps/digital_human/service/platform_status_brief.py` | ✅ | 自动同步 | 已合入 |
| asks_cross_page_entity / has_mixed_page_intent / mixed_intent_scope_note / would_use_page_only_brief | `core/apps/digital_human/service/platform_status_brief.py` | ✅ | 混合意图：本页+跨页并存时保留全站简报；生成物适用：不适用（顾问横切） | 本批 |
| asks_open_item_audit | `core/apps/digital_human/service/platform_status_brief.py` | ✅ | 自动同步 | 已合入 |
| is_page_followup | `core/apps/digital_human/service/platform_status_brief.py` | ✅ | 自动同步 | 已合入 |
| page_data_has_live_facts | `core/apps/digital_human/service/platform_status_brief.py` | ✅ | 自动同步 | 已合入 |
| asks_app_vs_agent | `core/apps/digital_human/service/platform_status_brief.py` | ✅ | 自动同步 | 已合入 |
| refers_to_current_screen | `core/apps/digital_human/service/platform_status_brief.py` | ✅ | 自动同步 | 已合入 |
| clear_reload_cache | `core/apps/digital_human/service/consultant_reload.py` | ✅ | 自动同步 | 已合入 |
| load_constitution_fresh | `core/apps/digital_human/service/consultant_reload.py` | ✅ | 自动同步 | 已合入 |
| apply_system_prompt | `core/apps/digital_human/service/consultant_reload.py` | ✅ | 自动同步 | 已合入 |
| read_agent_system_prompt | `core/apps/digital_human/service/consultant_reload.py` | ✅ | 自动同步 | 已合入 |
| parse_agent_system_prompt | `core/apps/digital_human/service/consultant_reload.py` | ✅ | 自动同步 | 已合入 |
| constitution_path | `core/apps/digital_human/service/consultant_reload.py` | ✅ | 自动同步 | 已合入 |
| agent_md_path | `core/apps/digital_human/service/consultant_reload.py` | ✅ | 自动同步 | 已合入 |
| remember_style_pref | `core/apps/digital_human/service/consultant_personal.py` | ✅ | 自动同步 | 已合入 |
| remember_from_user | `core/apps/digital_human/service/consultant_personal.py` | ✅ | 自动同步 | 已合入 |
| looks_like_short_style | `core/apps/digital_human/service/consultant_personal.py` | ✅ | 自动同步 | 已合入 |
| looks_like_lasting_note | `core/apps/digital_human/service/consultant_personal.py` | ✅ | 自动同步 | 已合入 |
| memory_path | `core/apps/digital_human/service/consultant_personal.py` | ✅ | 自动同步 | 已合入 |
| sanitize_tenant_id | `core/apps/digital_human/service/consultant_personal.py` | ✅ | 自动同步 | 已合入 |
| clear_knowledge_caches | `core/apps/digital_human/service/consultant_knowledge.py` | ✅ | 自动同步 | 已合入 |
| answer_cites_platform | `core/apps/digital_human/service/consultant_knowledge.py` | ✅ | 自动同步 | 已合入 |
| looks_external_generic_question | `core/apps/digital_human/service/consultant_knowledge.py` | ✅ | 自动同步 | 已合入 |
| register_agents_prompts | `core/apps/agents/prompts.py`（含 `agent-sop-design`） | ✅ | Agent autofill SOP 设计走 prompt_loader，不再在 router 内联 f-string | 已合入 |
| get_value_baseline_view | `core/apps/org/service/org_value_translation.py` | ✅ | 自动同步 | 已合入 |
| load_value_baseline | `core/apps/org/service/org_value_translation.py` | ✅ | 自动同步 | 已合入 |
| append_events | `core/apps/org/service/org_usage.py` | ✅ | 自动同步 | 已合入 |
| events_from_run | `core/apps/org/service/org_usage.py` | ✅ | 自动同步 | 已合入 |
| reject_skill_draft | `core/apps/org/service/org_skill_draft.py` | ✅ | 自动同步 | 已合入 |
| approve_skill_draft | `core/apps/org/service/org_skill_draft.py` | ✅ | 自动同步 | 已合入 |
| list_skill_candidates | `core/apps/org/service/org_skill_draft.py` | ✅ | 自动同步 | 已合入 |
| drafts_dir | `core/apps/org/service/org_skill_draft.py` | ✅ | 自动同步 | 已合入 |
| get_signoff_progress | `core/apps/org/service/org_signoff_progress.py` | ✅ | 自动同步 | 已合入 |
| load_signoff_progress | `core/apps/org/service/org_signoff_progress.py` | ✅ | 自动同步 | 已合入 |
| default_progress | `core/apps/org/service/org_signoff_progress.py` | ✅ | 自动同步 | 已合入 |
| progress_path | `core/apps/org/service/org_signoff_progress.py` | ✅ | 自动同步 | 已合入 |
| get_run | `core/apps/org/service/org_runtime.py` | ✅ | 自动同步 | 已合入 |
| list_runs | `core/apps/org/service/org_runtime.py` | ✅ | 自动同步 | 已合入 |
| patch_goal | `core/apps/org/service/org_runtime.py` | ✅ | 自动同步 | 已合入 |
| set_goal_status | `core/apps/org/service/org_runtime.py` | ✅ | 自动同步 | 已合入 |
| list_goals | `core/apps/org/service/org_runtime.py` | ✅ | 自动同步 | 已合入 |
| ensure_pilot_goal | `core/apps/org/service/org_runtime.py` | ✅ | 自动同步 | 已合入 |
| list_posts | `core/apps/org/service/org_post.py` | ✅ | 自动同步 | 已合入 |
| load_posts | `core/apps/org/service/org_post.py` | ✅ | 自动同步 | 已合入 |
| validate_post | `core/apps/org/service/org_post.py` | ✅ | 自动同步 | 已合入 |
| normalize_post | `core/apps/org/service/org_post.py` | ✅ | 自动同步 | 已合入 |
| list_memory | `core/apps/org/service/org_memory.py` | ✅ | 自动同步 | 已合入 |
| adapter_declared | `core/apps/org/service/org_live_adapter.py` | ✅ | 自动同步 | 已合入 |
| live_config | `core/apps/org/service/org_live_adapter.py` | ✅ | 自动同步 | 已合入 |
| preview_write | `core/apps/org/service/org_io.py` | ✅ | 自动同步 | 已合入 |
| interface_ready_for_outbound | `core/apps/org/service/org_interface.py` | ✅ | 自动同步 | 已合入 |
| resolve_interface_raw | `core/apps/org/service/org_interface.py` | ✅ | 自动同步 | 已合入 |
| load_live_raw | `core/apps/org/service/org_interface.py` | ✅ | 自动同步 | 已合入 |
| load_event_allowlist | `core/apps/org/service/org_ingress.py` | ✅ | 自动同步 | 已合入 |
| build_dispatch_evidence | `core/apps/org/service/org_ingress.py` | ✅ | 自动同步 | 已合入 |
| resolve_actor | `core/apps/org/service/org_ingress.py` | ✅ | 自动同步 | 已合入 |
| ingress_status | `core/apps/org/service/org_ingress.py` | ✅ | 自动同步 | 已合入 |
| normalize_channel | `core/apps/org/service/org_ingress.py` | ✅ | 自动同步 | 已合入 |
| ensure_approval_rules_seed | `core/apps/org/service/org_h4_seed.py` | ✅ | 自动同步 | 已合入 |
| probe_sandbox_conflict | `core/apps/org/service/org_fleet.py` | ✅ | 自动同步 | 已合入 |
| request_fleet_or_run | `core/apps/org/service/org_fleet.py` | ✅ | 自动同步 | 已合入 |
| set_allow_fleet | `core/apps/org/service/org_fleet.py` | ✅ | 自动同步 | 已合入 |
| live_unlock_marker_path | `core/apps/org/service/org_field_ops.py` | ✅ | 自动同步 | 已合入 |
| default_rules | `core/apps/org/service/org_auto_pass.py` | ✅ | 自动同步 | 已合入 |
| sandbox_switch_on | `core/apps/org/service/org_auto_pass.py` | ✅ | 自动同步 | 已合入 |
| audit_path | `core/apps/org/service/org_auto_pass.py` | ✅ | 自动同步 | 已合入 |
| rules_path | `core/apps/org/service/org_auto_pass.py` | ✅ | 自动同步 | 已合入 |
| list_domain_packs | `core/apps/org/service/domain_pack_install.py` | ✅ | 自动同步 | 已合入 |
| packs_root | `core/apps/org/service/domain_pack_install.py` | ✅ | 自动同步 | 已合入 |
| edge_auto_apply_switch_on | `core/apps/fde/service/v_wave_guard.py` | ✅ | 自动同步 | 已合入 |
| live_yaml_hash | `core/apps/fde/service/k_wave_signal.py` | ✅ | 自动同步 | 已合入 |
| live_yaml_path | `core/apps/fde/service/k_wave_signal.py` | ✅ | 自动同步 | 已合入 |
| signals_path | `core/apps/fde/service/k_wave_signal.py` | ✅ | 自动同步 | 已合入 |
| ledger_path | `core/apps/fde/service/k_wave_propose.py` | ✅ | 自动同步 | 已合入 |
| is_approved_for_resolve | `core/apps/fde/service/k_wave_arbit.py` | ✅ | 自动同步 | 已合入 |
| list_tickets | `core/apps/fde/service/k_wave_arbit.py` | ✅ | 自动同步 | 已合入 |
| get_ticket | `core/apps/fde/service/k_wave_arbit.py` | ✅ | 自动同步 | 已合入 |
| tickets_path | `core/apps/fde/service/k_wave_arbit.py` | ✅ | 自动同步 | 已合入 |
| locate_via_ontology_async | `core/apps/fde/service/governance_deepen.py` | ✅ | 自动同步 | 已合入 |
| prioritize_gaps | `core/apps/fde/service/clarify_dialog.py` | ✅ | 自动同步 | 已合入 |
| simple_extract_fields | `core/apps/fde/service/clarify_dialog.py` | ✅ | 自动同步 | 已合入 |
| guess_agent_display_name | `core/apps/common/create_dialog_utils.py` | ✅ | 自动同步 | 已合入 |
| agent_create_corpus_ready | `core/apps/common/create_dialog_utils.py` | ✅ | 自动同步 | 已合入 |
| join_user_corpus | `core/apps/common/create_dialog_utils.py` | ✅ | 自动同步 | 已合入 |
| is_draft_ready | `core/apps/common/create_dialog_utils.py` | ✅ | 自动同步 | 已合入 |
| parse_clarify_payload | `core/apps/common/create_dialog_utils.py` | ✅ | 自动同步 | 已合入 |
| history_as_text | `core/apps/common/create_dialog_utils.py` | ✅ | 自动同步 | 已合入 |
| trim_history | `core/apps/common/create_dialog_utils.py` | ✅ | 自动同步 | 已合入 |
| extract_json_object | `core/apps/common/create_dialog_utils.py` | ✅ | 对话创建 JSON 解析收敛：委托 `json_utils.parse_json` / `extract_json_safe`（fence+平衡括号）；Agent/Skill create-dialog 去掉本地 `_extract_json` 副本 | 已合入 |
| maybe_upload_tool_clarify | `core/apps/common/upload_create_clarify.py` | ✅ | 对象存储上传 Tool 创建：白话问哪家云/桶/链接公开性，禁 endpoint/env 追问；厂商映射 SDK+常规 env 草稿 | 已合入 |
| maybe_upload_mcp_clarify | `core/apps/common/upload_create_clarify.py` | ✅ | 同上，MCP 创建对话入口 | 已合入 |
| parse_upload_plain_facts | `core/apps/common/upload_create_clarify.py` | ✅ | 从用户口语解析 vendor/bucket/link_mode | 已合入 |
| synthesize_upload_tool_description | `core/apps/common/upload_create_clarify.py` | ✅ | 按厂商模板合成 ≥80 字上传 Tool description | 已合入 |
| looks_like_upload_create | `core/apps/common/upload_create_clarify.py` | ✅ | 上传/云存储创建意图启发式 | 已合入 |
| hints_for_mcp_draft | `core/apps/common/boundary_hints.py` | ✅ | 自动同步 | 已合入 |
| hints_for_tool_draft | `core/apps/common/boundary_hints.py` | ✅ | 自动同步 | 已合入 |
| wants_outbound_network | `core/apps/common/boundary_hints.py` | ✅ | 自动同步 | 已合入 |
| mentions_external_system | `core/apps/common/boundary_hints.py` | ✅ | 自动同步 | 已合入 |
| save_escort_exit | `core/apps/fde/service/customer_success.py` | ✅ | 自动同步 | 已合入 |
| get_escort_exit | `core/apps/fde/service/customer_success.py` | ✅ | 自动同步 | 已合入 |
| refresh_handover_from_usage | `core/apps/fde/service/customer_success.py` | ✅ | 自动同步 | 已合入 |
| list_preflight_runs | `core/apps/fde/service/security_preflight.py` | ✅ | 自动同步 | 已合入 |
| get_latest_preflight | `core/apps/fde/service/security_preflight.py` | ✅ | 自动同步 | 已合入 |
| list_evolve_proposals | `core/apps/fde/service/evolve_proposal_gate.py` | ✅ | 自动同步 | 已合入 |
| list_delivery_sessions | `core/apps/fde/service/delivery_pipeline_session.py` | ✅ | 自动同步 | 已合入 |
| get_delivery_session | `core/apps/fde/service/delivery_pipeline_session.py` | ✅ | 自动同步 | 已合入 |
| load_delivery_template | `core/apps/fde/service/delivery_pipeline_session.py` | ✅ | 自动同步 | 已合入 |
| generate_delivery_plan | `core/apps/fde/service/delivery_plan.py` | ✅ | 需求文本→FDE 实施计划（骨架+LLM 填空）；生成物适用：已接线（FDE 工作台「交付计划」Tab / CoreFacade） | 本批 |
| srs_delivery_review / review_fde_requirement_for_delivery | `core/engine/skills/srs_delivery_review/` + CoreFacade + `POST /delivery-plan/review-requirement` + 小朱口令 `fde.srs_delivery_review` | ✅ | 交付前审阅 SRS（readiness/score/gaps；execution_type=handler）；同包 `bootstrap_fde_from_requirement` 供 FDE ②③；生成物适用：已接线（FDE 交付计划门 + 小朱 + 选域预填） | 本批 |
| get_delivery_plan | `core/apps/fde/service/delivery_plan.py` | ✅ | 读取/可选刷新交付计划进度；生成物适用：已接线 | 本批 |
| refresh_delivery_plan_progress | `core/apps/fde/service/delivery_plan.py` | ✅ | 按 pipeline_snapshot 重算步骤 status/pct（禁假进度）；`domain_new` 在 standard 或已绑业务域时 skipped；同步骨架 ops；生成物适用：已接线 | 本批 |
| patch_delivery_plan_step | `core/apps/fde/service/delivery_plan.py` | ✅ | 人工勾选无 auto_check 步骤；生成物适用：已接线 | 本批 |
| patch_delivery_plan_honesty_locks | `core/apps/fde/service/delivery_plan.py` | ✅ | 人工修订/清空宣称边界诚实锁（不重跑生成）；生成物适用：已接线 | 本批 |
| load_delivery_plan_skeleton | `core/apps/fde/service/delivery_plan.py` | ✅ | 加载八步+新建域固定骨架；`domain_new.yaml` ops 指向 `/knowledge/business?tab=domains&action=generate`；refresh 会用骨架 ops 纠正落盘旧文案；生成物适用：已接线 | 本批 |
| generate_fde_delivery_plan / get_fde_delivery_plan / patch_fde_delivery_plan_step / patch_fde_delivery_plan_honesty_locks | `core/api/core_facade.py` | ✅ | CoreFacade 交付计划入口；生成物适用：已接线 | 本批 |
| POST/GET /delivery-plan* / PUT honesty-locks | `aiPlat-platform/apps/fde/api/fde_delivery_plan.py` | ✅ | 管理端交付计划 API（含诚实锁修订）；生成物适用：已接线（FDE Dashboard） | 本批 |
| 编辑诚实锁（画面） | `FdeDeliveryPlanTab.tsx` + `pageDataBridge.ts`（`deliveryPlanHonestyLocks`）+ `fdeGlossary.ts` | ✅ | 顶栏编辑保存诚实锁；顾问靠 DOM+实况，无 per-page hard；生成物适用：已接线 | 本批 |
| clearLoadedRequirement | `FdeDeliveryPlanTab.tsx` + 平台答法害操作规则（DOM「清除」按钮） | ✅ | 「清除已载入」按钮常显；删/清问句由平台规则指地图按钮；生成物适用：已接线 | 本批 |
| 平台答法规则 next_step / 去向 / 删清 | `core/apps/digital_human/service/page_guides.py` | ✅ | 全站统一；动态来自 `*下一步` / 本屏首选去向 / DOM；无 per-page hard 数组；生成物适用：不适用 | 本批 |
| deliveryPlanDoneStatus | `FdeDeliveryPlanTab.tsx` + `pageDataBridge.ts` | ✅ | 已生成≠做完：完成度实况字段；生成物适用：已接线 | 本批 |
| deliveryPlanPhaseOutline + honesty locks | `FdeDeliveryPlanTab.tsx` + `voice_pipeline._strip_consultant_cot` | ✅ | 阶段大纲/诚实锁原文上报；宣称边界只认贴文/大纲字面；生成物适用：已接线 | 本批 |
| Gate0 已填证据旁注 | `FdePlanShell` / `FdeGate0Panel` + `fdeDeliveryPlanModel`（gate0EvidenceLines） | ✅ | Gate0 证据在①与左侧说明卡；交付计划页不再重复阶段列表；生成物适用：已接线 | 本批 |
| run_fde_agent_one_shot | `core/apps/fde/service/agent.py` | ✅ | 自动同步 | 已合入 |
| ClarifyTurnInput | `core/apps/fde/service/clarify_dialog.py` | ✅ | 自动同步 | 已合入 |
| run_clarify_turn | `core/apps/fde/service/clarify_dialog.py` | ✅ | 自动同步 | 已合入 |
| collect_turn | `core/apps/digital_human/service/trajectory_collector.py` | ✅ | 自动同步 | 已合入 |
| session_file_path / recent_session_turns（tenant） | `core/apps/digital_human/service/trajectory_collector.py` | ✅ | 轨迹按 `tenants/{tenant}/` 隔离；生成物适用：不适用（顾问横切） | 本批 |
| voice_chat_handler | `core/apps/digital_human/service/voice_pipeline.py` | ✅ | 自动同步 | 已合入 |
| try_answer_from_page_guides | `core/apps/digital_human/service/page_guides.py` | ✅ | 平台统一答法：下一步/去向/删清→DOM；无 per-page hard 数组；生成物适用：不适用（顾问横切） | 本批 |
| analyze_page_map / format_page_analysis_for_prompt | `core/apps/digital_human/service/analyze_page.py` + `aiPlat-core/core/workspace_seeds/skills/analyze_page` | ✅ | 问时页面地图→析页；由 platform_consultant 按需 sys_skill_call；生成物适用：不适用 | 本批 |
| query_platform_knowledge / is_mechanism_question | `core/apps/digital_human/service/query_platform_knowledge.py` + `aiPlat-core/core/workspace_seeds/skills/query_platform_knowledge` | ✅ | 域 YAML + CAPABILITIES/受控 Wiki + **代码图/能力图现行短摘**；机制题 skip Wiki；非 CRAG；生成物适用：不适用 | 本批 |
| bias_plan_for_mechanism | `core/apps/digital_human/service/lookup_plan.py` | ✅ | 兼容旧入口；**已 noop**（不再硬塞 graph）；选源=Provider+LLM；生成物适用：不适用 | 本批 |
| wiki_allows_current_retrieval | `core/apps/digital_human/service/consultant_knowledge.py` | ✅ | 受控 Wiki 过滤 design/draft/roadmap/expired 等非现行 status；生成物适用：不适用 | 本批 |
| excerpt_system_truth / excerpt_code_graph / excerpt_capability_graph | `core/apps/digital_human/service/system_truth_excerpt.py` + `code_graph_persist.search_symbols` | ✅ | 小朱机制题从 code_graph.db/cap_graph.db 抽现行符号源码；同义词仅作检索索引；生成物适用：不适用 | 本批 |
| understand_ask / verify_answer / run_verify_bundle / apply_answer_verify_gate | `core/apps/digital_human/service/answer_chain.py` + `aiPlat-core/core/workspace_seeds/skills/answer_verify` + `voice_pipeline._enforce_answer_verify_with_retry` | ✅ | 答链理解+核对；出答强制门（失败重试一次/诚实降级）；字段题挡空科普；platform_consultant required_skills；生成物适用：不适用 | 本批 |
| select_lookup_plan / format_lookup_hint / load_source_catalog | `core/apps/digital_human/service/lookup_plan.py` + `evidence_providers.py` + `voice_pipeline.generate_answer` | ✅ | LLM 从已接线 Provider 选源（无人写 when_to_use YAML）；非法 id 丢弃；失败保守默认；**无**机制硬偏置；生成物适用：不适用 | 本批 |
| list_providers / refetch_provider / catalog_prompt_lines | `core/apps/digital_human/service/evidence_providers.py` | ✅ | 答链权威源代码注册表；闭集=已接线 refetch；生成物适用：不适用 | 本批 |
| extract_field_tokens / extract_dom_labels / format_dom_excerpt / format_page_data_excerpt | `core/apps/digital_human/service/evidence_excerpt.py` | ✅ | verify/audit 共用结构抽取；pageData 白话短摘（去地图 JSON）；生成物适用：不适用 | 本批 |
| run_answer_audit / build_cited_evidence / refetch_source / AnswerAuditBadge | `core/apps/digital_human/service/answer_audit.py` + `voice_pipeline` WS `audit` + `AnswerAuditBadge.tsx` | ✅ | 卫生门 + **独立裁决**（Ollaya `/api/decide` 或 clarify 审计模；输入=问句+答文+重查摘）；人写硬规不再出 trusted；生成物适用：不适用 | 本批 |
| independent_judge_enabled / audit_judge_mode | `core/apps/digital_human/service/answer_audit.py` | ✅ | 独立裁决开关与后端选择 auto|ollaya|llm；生成物适用：不适用 | 本批 |
| check_xiaozhu_howto_sync / howto SSOT | `scripts/check_xiaozhu_howto_sync.py` + `ontologyCanvasHowto.ts` / `reasoningPathsHowto.ts` + arch §102 | ✅ | 小朱画布答法 SSOT 与 consultantLayerA 同步门禁；禁历史错答措辞；生成物适用：不适用 | 本批 |
| checkPageDataBoundary / assertPageDataBoundary / check_pagedata_boundary | `pageDataBoundary.ts` + `scripts/check_pagedata_boundary.py` + arch §102b | ✅ | pageData 形状门禁：禁 PreferredPath/非画布 HowTo；运行时告警+CI 硬拦；生成物适用：不适用 | 本批 |
| xiaozhu_answer_gold | `core/tests/unit/test_harness/test_digital_human/test_xiaozhu_answer_gold.py` | ✅ | 高频错题确定性金标（去向/诊断报告/画面操作/字段核对）；生成物适用：不适用 | 本批 |
| XiaozhuPage | `aiPlat-management/frontend/src/pages/Workspace/Xiaozhu/XiaozhuPage.tsx` | ✅ | `/workspace/xiaozhu` 小朱工作台；浮层入口；同源 useVoiceChat；生成物适用：不适用 | 本批 |
| DispatchContext / load_commands / normalize_utterance / resolve_command_id / dispatch / try_dispatch_utterance | `core/apps/digital_human/service/consultant_command_dispatch.py` | ✅ | 小朱进化口令薄 dispatch；生成物适用：不适用（顾问横切） | 本批 |
| handle_domain_scan / handle_pilot_ensure / handle_purpose_bind_propose / handle_persona_genome_propose / handle_decide / handle_apply / handle_approve_by_index / handle_rollback / handle_feedback_propose / handle_status_query | `core/apps/digital_human/service/consultant_command_handlers.py` | ✅ | 注册表动态入口；生成物适用：不适用 | 本批 |
| check_and_record | `core/apps/digital_human/service/consultant_command_rate_limit.py` | ✅ | 口令频控落盘；生成物适用：不适用 | 本批 |
| build_platform_status_brief | `core/apps/digital_human/service/platform_status_brief.py` | ✅ | 顾问实况简报（工作区资产/菜单/页面对齐；含 deliveryPlanClearUploadHowTo→清除已载入需求） | 本批 |
| build_on_demand_pack | `core/apps/digital_human/service/consultant_knowledge.py` | ✅ | 概念题按需注入 CAPABILITIES/registry + 受控 Wiki 短摘 | 已合入 |
| build_controlled_wiki_excerpts | `core/apps/digital_human/service/consultant_knowledge.py` | ✅ | 白名单 Wiki 短摘（非 CRAG；简报优先） | 已合入 |
| page_data_has_glossary | `core/apps/digital_human/service/consultant_knowledge.py` | ✅ | 检测 pageData 是否含 guideGlossary（Layer A） | 已合入 |
| ensure_unreported_page_field_note | `core/apps/digital_human/service/consultant_knowledge.py` | ✅ | 无 glossary/审核实况时字段题前置未上报科目说明 | 已合入 |
| load_constitution_card | `core/apps/digital_human/service/consultant_knowledge.py` | ✅ | 顾问心智卡（consultant_constitution.md；人手维护；非默认真相源；生成物适用：不适用） | 已合入 |
| ensure_generic_disclaimer | `core/apps/digital_human/service/consultant_knowledge.py` | ✅ | 外部泛知识答句前置「非本平台资产」标注 | 已合入 |
| load_personal_notes | `core/apps/digital_human/service/consultant_personal.py` | ✅ | 租户级小朱个人笔记 | 已合入 |
| remember_from_turn | `core/apps/digital_human/service/consultant_personal.py` | ✅ | 从对话轮次写入持久笔记 | 已合入 |
| remember_correction | `core/apps/digital_human/service/consultant_personal.py` | ✅ | 「不对/应该是」纠偏写入个人笔记；生成物适用：不适用（顾问横切） | 本批 |
| maybe_submit_digital_human_sft | `core/apps/digital_human/service/consultant_sft_loop.py` | ✅ | 策展达标自动 Dataset+Job（不切生产路由）；生成物适用：不适用（顾问横切） | 本批 |
| submit_digital_human_curated_sft | `core/api/core_facade.py` | ✅ | CoreFacade 薄封装 maybe_submit；生成物适用：不适用 | 本批 |
| create_evolution_proposal / list_evolution_proposals / decide_evolution_proposal | `core/apps/digital_human/service/evolution_proposals.py` | ✅ | 小朱受控进化提案台账（HUMAN_GATE；production_model_changed 恒 false）；生成物适用：不适用（顾问横切） | 本批 |
| explain_evolution_proposal / slim_evolution_proposal_for_ui | `core/apps/digital_human/service/evolution_proposals.py` | ✅ | 待批提案浮层可读说明（是什么/同意会怎样/建议）；WS slim 字段；生成物适用：不适用 | 本批 |
| maybe_propose_from_feedback / maybe_propose_sft_promote | `core/apps/digital_human/service/evolution_proposals.py` | ✅ | 反馈/SFT 成功→提案；生成物适用：不适用 | 本批 |
| list/create/decide_digital_human_evolution_proposal | `core/api/core_facade.py` | ✅ | CoreFacade 进化提案入口；生成物适用：不适用 | 本批 |
| propose_pilot_config / ensure_pilot_config_proposals / evo_pilot_candidates_brief_line | `core/apps/digital_human/service/evolution_proposals.py` | ✅ | Phase2：三试点→HUMAN_GATE；批准→evo台账+沙箱Canary（禁 use_global_router）；生成物适用：不适用 | 本批 |
| propose/ensure_digital_human_pilot**| `core/api/core_facade.py` | ✅ | CoreFacade 试点提案入口；生成物适用：不适用 | 本批 |
| evaluate_sft_promote_gate | `core/apps/digital_human/service/consultant_sft_gate.py` | ✅ | sft_promote 最小 holdout 结构门（失败→APPROVED 不 APPLIED；不改选模）；生成物适用：不适用 | 本批 |
| evaluate_digital_human_sft_promote_gate | `core/api/core_facade.py` | ✅ | CoreFacade 薄封装；生成物适用：不适用 | 本批 |
| write_purpose_bind / active_consultant_bind_meta / purpose_bind_brief_line | `core/apps/digital_human/service/consultant_purpose_bind.py` | ✅ | 第二道人批绑定回执；默认不改选模；`AIPLAT_DH_PURPOSE_BIND=1` 才顾问热路径可读；生成物适用：不适用 | 本批 |
| maybe_propose_purpose_bind / propose_digital_human_purpose_bind / get_digital_human_purpose_bind | `evolution_proposals` + `core_facade` | ✅ | sft_promote APPLIED 后链式待批；生成物适用：不适用 | 本批 |
| register_consultant_persona_genome / propose_consultant_persona_genes / draft_persona_genes_from_notes | `consultant_persona_genome.py` | ✅ | `consultant.persona.v1`（D.interaction）；笔记→离散档（含 tool_policy）；批准仅回执；不改全局选模、不热改 ControlProfile；生成物适用：不适用 | 本批 |
| register_digital_human_persona_genome / propose_digital_human_persona_genes / get_digital_human_persona_genes | `core_facade` | ✅ | 顾问人格 Genome Facade；生成物适用：不适用 | 本批 |
| register_factory_agent_profile_genome / propose_factory_agent_profile / write_factory_profile_receipt / list_lifeform_genome_briefs | `factory_agent_genome.py` | ✅ | `factory.agent_profile.v1`（D.factory）；`factory_genome` 人批回执；不热更新；生成物适用：已接线 | 本批 |
| probe_lifeform_gene_receipts / lifeform_genome_brief_line | `factory_agent_genome.py` | ✅ | 沙箱探针只读汇总各生命体基因回执 + 简报计数；不改热路径；生成物适用：不适用 | 本批 |
| register_factory_agent_genome / propose_factory_agent_genome / get_factory_agent_genome / list_evo_lifeform_genomes / probe_evo_lifeform_gene_receipts | `core_facade` | ✅ | 工厂档案 Genome Facade + 回执探针；生成物适用：已接线 | 本批 |
| register_fde_evidence_order_genome / propose_fde_evidence_order_genes / write_fde_evidence_gene_receipt | `fde_evidence_genome.py` | ✅ | `fde.evidence_order.v1`（D.fde）；`fde_genome` 人批回执；覆盖≠accuracy；生成物适用：不适用 | 本批 |
| register_eval_retest_policy_genome / propose_eval_retest_policy_genes / write_eval_retest_gene_receipt | `eval_retest_genome.py` | ✅ | `eval.retest_policy.v1`（D.eval）；`eval_genome` 人批回执；不改门禁；生成物适用：已接线（补测策略对照） | 本批 |
| register_fde_evidence_genome / propose_fde_evidence_genome / get_fde_evidence_genome / register_eval_retest_genome / propose_eval_retest_genome / get_eval_retest_genome | `core_facade` | ✅ | FDE/评测 Genome Facade；生成物适用：评测侧已接线 | 本批 |
| build_fde_skill_assembly / build_eval_skill_assembly | `evo_compute/skill_assembly.py` | ✅ | FDE/评测 skill_assembly.v1；生成物适用：评测已接线 | 本批 |
| register_context_layer_budget_genome / propose_context_layer_budget_genes / register_memory_compression_policy_genome / propose_memory_compression_policy_genes | `context_memory_genomes.py` | ✅ | `context.layer_budget.v1` / `memory.compression_policy.v1` 沙箱回执；不改 ControlProfile；生成物适用：不适用 | 本批 |
| register_context_layer_genome / get_context_layer_genome / register_memory_compression_genome / get_memory_compression_genome | `core_facade` | ✅ | 上下文/记忆 Genome Facade；生成物适用：不适用 | 本批 |
| register_evo_budget_limits_genome / propose_evo_budget_limits_genes / load_evo_budget_gene_receipt | `evo_budget_genome.py` | ✅ | `evo.budget_limits.v1`（D.evolution）草案回执；不调用 set_budget_policy/approve_budget；不关 HUMAN_GATE；生成物适用：不适用 | 本批 |
| register_evo_budget_genome / propose_evo_budget_genome / get_evo_budget_genome / build_evolution_skill_assembly | `core_facade` / `skill_assembly` | ✅ | 进化预算 Genome Facade + 装配；生成物适用：不适用 | 本批 |
| register_pipeline_stage_combo_genome / propose_pipeline_stage_combo_genes / load_stage_combo_gene_receipt | `pipeline_stage_combo_genome.py` | ✅ | `pipeline.stage_combo.v1`（D.exec）沙箱回执；不改 Pipeline/全局路由；生成物适用：不适用 | 本批 |
| register_stage_combo_genome / propose_stage_combo_genome / get_stage_combo_genome / build_exec_skill_assembly | `core_facade` / `skill_assembly` | ✅ | 阶段组合 Genome Facade + 装配；生成物适用：不适用 | 本批 |
| register_retrieval_rrf_fusion_genome / propose_retrieval_rrf_fusion_genes / load_rrf_fusion_gene_receipt | `retrieval_rrf_fusion_genome.py` | ✅ | `retrieval.rrf_fusion.v1`（D.knowledge）沙箱回执；不改 hybrid_retriever 热路径；生成物适用：不适用 | 本批 |
| register_rrf_fusion_genome / propose_rrf_fusion_genome / get_rrf_fusion_genome / build_knowledge_skill_assembly | `core_facade` / `skill_assembly` | ✅ | RRF 融合 Genome Facade + 装配；生成物适用：不适用 | 本批 |
| register_evo_population_size_genome / propose_evo_population_size_genes / load_evo_population_gene_receipt | `evo_population_genome.py` | ✅ | `evo.population_size.v1`（D.evolution）草案回执；不改 orchestrator 默认；不关 HUMAN_GATE；生成物适用：不适用 | 本批 |
| register_evo_population_genome / propose_evo_population_genome / get_evo_population_genome | `core_facade` | ✅ | 进化种群 Genome Facade；生成物适用：不适用 | 本批 |
| build_context_skill_assembly / build_memory_skill_assembly | `evo_compute/skill_assembly.py` | ✅ | 上下文/记忆 skill_assembly.v1（sandbox_only）；生成物适用：不适用 | 本批 |
| build_skill_assembly / build_consultant_skill_assembly / build_factory_agent_skill_assembly | `evo_compute/skill_assembly.py` | ✅ | 跨生命体 skill_assembly.v1 器官+基因引用；工厂默认 `genes_ref=factory.agent_profile.v1`；生成物适用：已接线 | 本批 |
| build_evo_skill_assembly / build_factory_agent_assembly | `core_facade` | ✅ | 装配描述 Facade；生成物适用：已接线 | 本批 |
| scan_domain_evolution_proposals / apply_domain_evolution_proposal | `core/apps/digital_human/service/domain_evolution_bridge.py` | ✅ | FDE/评测/知识→HUMAN_GATE；批准只写回执；e5_claimed 恒 false；生成物适用：不适用 | 本批 |
| build_fde_inventory_from_delivery_plans / refresh_domain_inventories | `core/apps/digital_human/service/domain_evolution_bridge.py` | ✅ | FDE 证据库存：交付计划骨架 required + 落盘计划 done→covered；scan only_missing 补写；生成物适用：不适用 | 本批 |
| list_evolution_goals / measure_evolution_goal / measure_all_evolution_goals | `core/apps/digital_human/service/evolution_goals.py` | ✅ | 七域机读进化目标（含记忆压缩/ContextBus）+可测回执+benefit；e5_claimed 恒 false；生成物适用：不适用 | 本批 |
| list/measure_digital_human_evolution_goals | `core/api/core_facade.py` | ✅ | CoreFacade 七域目标入口；生成物适用：不适用 | 本批 |
| get_evolution_status_snapshot / get_digital_human_evolution_status / behavior_lessons_ops_summary / fitness_ops_summary / probe_fitness_eval_bridge | `evolution_status.py` + `core_facade` | ✅ | 进化运营快照：健康切片+人批+实验+**EV20 behavior_lessons**+**EV04 fitness**（硬约束+夹具自检+**eval_bridge 草稿**；`production_eval_bridged` 恒 false）；e5_claimed 恒 false；生成物适用：不适用 | 本批 |
| run_behavior_validate_case / run_behavior_validate_file | `digital_human/service/behavior_validate.py` | ✅ | EV20 最小对照复跑：control vs treatment → EvaluatePort（默认 stub）→ `record_verification` 载荷；不改 SKILL.md；样例 `reports/.../behavior-validate-d-exec-sample.json`；生成物适用：不适用 | 本批 |
| propose_behavior_lesson_expression / propose_digital_human_behavior_lesson_expression | `behavior_validate.py` + `core_facade` + EvolutionStatus | ✅ | EV20 P-prog-3：已验证 promote_draft → `behavior_lesson` HUMAN_GATE；批准仅台账 ack，skill_md_auto_write 恒 false；生成物适用：不适用 | 本批 |
| create/list_evolution_experiment · assert_**bound/express · resolve_search_experiment_bind | `evolution_experiments.py` + Facade/HTTP | ✅ | EV16 最小实验台账；Neg-UM/HG/E5；搜索绑定统一解析；生成物适用：不适用 | 本批 |
| DE/ES/GA/PSO experiment_bind · canary Neg-HG · pilot→experiment | `orchestrator/ga/pso` + `canary_bridge` + `evolution_proposals` | ✅ | 受管搜索 opt-in（allow_unmanaged_search）；全局 Canary 生产写 HG/E5；试点提案自动挂实验；生成物适用：不适用 | 本批 |
| set/get_evolution_freeze · assert_production_write_not_frozen | `evolution_freeze.py` + Facade/HTTP + EvolutionStatus | ✅ | EV18 冻结窗：拦新 production_write、许 rollback、审计 jsonl；生成物适用：不适用 | 本批 |
| load_raci_roster · assert_approver_separation | `evolution_raci.py` + decide 路径 | ✅ | L.5 Owner≠Approver；signoff.filled=false 不得 core_ready；生成物适用：不适用 | 本批 |
| list_freeze_authorized_actors · assert_freeze_operator | `evolution_raci.py` + freeze 开闭 | ✅ | OD4 冻结窗仅 Owner∨security_veto；旁路 env；生成物适用：不适用 | 本批 |
| list_freeze_authorized_actors · assert_freeze_operator | `evolution_raci.py` + freeze 开闭 | ✅ | OD4 冻结窗仅 Owner∨security_veto；旁路 env；生成物适用：不适用 | 本批 |
| run_and_record_rollback_drill · evolution_drill_ops_summary | `evolution_drills.py` + Facade/HTTP + drills/ | ✅ | EV19 演练落台账+标准证据目录；30d SLA advisory；生成物适用：不适用 | 本批 |
| assert_partition_role · guarded_surrogate_fitness | `partition_guard.py` + DE/ES/GA/PSO | ✅ | Neg-PL：搜索禁 holdout/regression；生成物适用：不适用 | 本批 |
| issue/revoke/assert_production_write_auth | `evolution_production_auth.py` + canary 全局路径 | ✅ | EV12/Neg-PW：无授权拒 production_write；生成物适用：不适用 | 本批 |
| assert_ais_detect_only · attempt_ais_auto_repair | `ais.py` + Facade | ✅ | EV13/Neg-AIS：禁 auto_repair 写生产；生成物适用：不适用 | 本批 |
| run_stub_host_journey · stub**_port | `stub_host.py` + Facade | ✅ | EV14 假宿主三端口可运行切片（非第二宿主认证）；生成物适用：不适用 | 本批 |
| run_evo_system_negatives_suite · evaluate_evo_system_negatives_gate | `negatives_suite.py` + Facade/HTTP/UI | ✅ | 附录 N.2；套件字段恒 false；徽章见 core_approval；生成物适用：不适用 | 本批 |
| append_goal_metrics / load_all_series / load_goal_series | `core/apps/digital_human/service/evolution_metrics.py` | ✅ | goal_metrics.jsonl 节流落盘与曲线读取；生成物适用：不适用 | 本批 |
| propose_memory_evolve / propose_context_evolve | `domain_evolution_bridge.py` | ✅ | 记忆/上下文 HUMAN_GATE 仅回执；不改压缩默认/ContextBus 实现；生成物适用：不适用 | 本批 |
| record_context_bus_diagnostics / get_context_bus_diagnostics_samples | `core/harness/knowledge/context_bus.py` | ✅ | ContextBus 组装诊断 ring+落盘供七域测量；生成物适用：不适用 | 本批 |
| rollback_evolution_proposal / rollback_digital_human_evolution_proposal | `evolution_proposals.py` + `core_facade` | ✅ | APPLIED/APPROVED→ROLLED_BACK 有界撤销（purpose_bind 清回执等）；不改生产选模；生成物适用：不适用 | 本批 |
| void_purpose_bind | `consultant_purpose_bind.py` | ✅ | 作废 purpose_bind.json；生成物适用：不适用 | 本批 |
| GET/POST digital-human/evolution/* | `core/api/routers/digital_human_evolution.py` | ✅ | status/decide/rollback HTTP；管理端 `/diagnostics/evolution-status`；生成物适用：不适用 | 本批 |
| propose_from_low_rated_trajectories / build_eval_remediation_plan / build_fde_completion_plan / optimize_pilot_genes_sandbox | `core/apps/digital_human/service/evolution_optimize.py` | ✅ | Phase B 最小优化闭环：低好评→seed_qa、评测/FDE 补齐清单、试点沙箱 DE；不写生产；生成物适用：不适用 | 本批 |
| propose_digital_human_low_rated_seeds / optimize_digital_human_pilot_genes | `core/api/core_facade.py` | ✅ | CoreFacade Phase B 入口；生成物适用：不适用 | 本批 |
| build_digital_human_fde_inventory / refresh_digital_human_domain_inventories | `core/api/core_facade.py` | ✅ | CoreFacade FDE 库存生成/刷新；生成物适用：不适用 | 本批 |
| scan_digital_human_domain_evolution | `core/api/core_facade.py` | ✅ | CoreFacade 三域扫描入口；生成物适用：不适用 | 本批 |
| refresh_consultant_prompt | `core/apps/digital_human/service/consultant_reload.py` | ✅ | AGENT.md/心智卡 mtime 热载 | 已合入 |
| captureVisiblePage | `frontend/src/lib/captureVisiblePage.ts` | ✅ | 可见页 chrome 短摘（非 DOM dump） | 已合入 |
| evaluate_four_questions | `core/apps/fde/service/four_questions.py` | ✅ | 自动同步 | 已合入 |
| default_provider_name | `core/apps/agents/base.py` | ✅ | 自动同步 | 已合入 |
| get_provider_factories | `` | ✅ | 自动同步 | 已合入 |
| ACPProvider | `` | ✅ | 自动同步 | 已合入 |
| InProcessProvider | `` | ✅ | 自动同步 | 已合入 |
| ProviderResult | `` | ✅ | 自动同步 | 已合入 |
| ProviderCapabilities | `` | ✅ | 自动同步 | 已合入 |
| SubagentProviders | `apps/agents/subagent/providers.py` | ✅ | 子代理 provider 抽象 (in_process/acp/process, P1-A3 + P3-2) | 已合入 |
| **continue_execution** | `apps/agents/subagent/coordinator.py` | ✅ | continuable 编排：复用保留 agent 续接已完结子代理（DSH send_message 对齐，2026-08-24） | 已合入 |
| ProcessProvider | `apps/agents/subagent/providers.py` | ✅ | fork 式子进程隔离传输 (P3-2, DSH fork 借鉴), python -m process_runner | 已合入 |
| process_runner | `apps/agents/subagent/process_runner.py` | ✅ | 子进程执行器: stdin JSON → stdout ProviderResult (P3-2) | 已合入 |
| ACPClient | `core/acp/client.py` | ✅ | ACP WebSocket client — start/continue 包装 chat 协议 (P1-A3) | 已合入 |
| SubagentCoordinator | `apps/agents/subagent/coordinator.py` | ✅ | 自动同步 | 已合入 |
| run_voice_brainstorm | `` | ✅ | 自动同步 | 已合入 |
| BaseAgent | `` | ✅ | 自动同步 | 已合入 |
| kpi_agent | apps/agents/kpi_agent.py | ✅ | 自动同步 | 已合入 |

| strategy_agent | apps/agents/strategy_agent.py | ✅ | 自动同步 | 已合入 |
| ------ | ------ | :---: | ------ | ------ |
| 7 种 Agent 实现类 | apps/agents/ | ✅ | ReAct/Conversational/PlanExecute/RAG/MultiAgent/MaterialsChat/Pipeline | 已合入 |
| AGENT.md 系统 | `aiPlat-core/core/apps/agents/discovery.py` | ✅ | YAML frontmatter → PipelineStageConfig | 已合入 |
| 交接5字段 | [概念] | ✅ | AGENT.md 规范 — 文档条目；做了什么/产出物/如何验证/已知问题/下一步 | 待核实 |
| SubAgent 协调器 | apps/agents/subagent/coordinator.py | ✅ | execute_single(host_id)/parallel(host_ids)/sequential(host_ids)/fanout；生成物适用：平台横切 | 已合入 · Q7-shi |
| 5 个内置 SubAgent | apps/agents/subagent/registry.py | ✅ | reviewer/debugger/tester/docs/perf | 已合入 |
| ParallelExecutor | apps/agents/parallel_executor.py | ✅ | Map-Reduce, max_concurrency=5, 异常隔离 | 已合入 |
| PipelineCompiler | apps/agents/pipeline_compiler.py | ✅ | AGENT.md stages[] YAML → PipelineStageConfig | 已合入 |
| MFA (TOTP) | aiPlat-platform/auth/mfa.py | ✅ | P0-B2：RFC 6238 零依赖 TOTP 生成/校验/扫码 URI + admin 强制策略 + 3 REST 端点（setup/verify/disable） | 已合入 |
| Agent SDK | aiplat-sdk/ | ✅ | L1 Agent/L2 Pipeline/L3 ReActLoop — execute/stream/chat 全路径可用；P0-B1 修复 bind_skill/bind_tool 未初始化缺陷 + 回归测试 | 已合入 |
| FanOut 并行 | apps/agents/parallel_executor.py | ✅ | 已接线 | 已合入 |
| DelegateManager | harness/infrastructure/delegate_tool.py | ✅ | 子Agent委托 + 资源预算隔离 + 重试退避 + 输出摘要(§5.26) | 已合入 |
| OperatorAgent | apps/agents/operator_agent.py | ✅ | 运维决策助手 — 消费RunContext → 结构化JSON(severity/impact/actions/can_continue) | 已合入 |
| operator-decision prompt | harness/utils/prompt_loader.py | ✅ | 决策框架 + 输出格式 + 约束规则 | 已合入 |
| test_report_orchestrator | aiPlat-platform/apps/factory OR workspace agent | ✅ | 测试报告修复编排器 — 接收project_id→读取测试报告→Bug归属阶段→逐阶段调regenerate触发修复→下游级联重建 | 已合入 |
| 共享检索管道 | harness/knowledge/orchestrated_retrieval.py | ✅ | traverse_ontology_graph + ontology_first_retrieve + build_reasoning_path | 已合入 |
| HyDE 检索统一 | harness/knowledge/hyde_expander.py | ✅ | hyde_retrieve() 封装全管道(生成→检索→格式化) | 已合入 |
| 成本路由决策 | apps/evaluation/cost_estimator.py | ✅ | resolve_routing_mode() 统一成本→路由映射 | 已合入 |
| 查询守卫 | harness/knowledge/query_guard.py | ✅ | sanitize_query + enforce_scope | 已合入 |
| 语义缓存钩子 | harness/knowledge/semantic_cache_hook.py | ✅ | try_cache_hit + write_cache_result (任意Agent复用) | 已合入 |
| PipelineTracer | harness/utils/pipeline_tracer.py | ✅ | 时序轨道上下文管理器 | 已合入 |
| 会话摘要器 | harness/utils/turn_summarizer.py | ✅ | question+answer → 中文摘要 | 已合入 |
| 答案提取器 | harness/utils/answer_extractor.py | ✅ | 循环输出 → 纯文本答案 | 已合入 |
| 重复循环守卫 | harness/utils/repetition_guard.py | ✅ | 检测并截断 LLM 退化重复循环（n-gram 重复检测，qwen2.5:3b 实测 7943 字符/230 次重复 → 截断为 120 字符前缀），core_chat 接入 | 已合入 |
| 琐问处理器 | harness/utils/trivial_handlers.py | ✅ | 时间/数学表达式即时响应 | 已合入 |
| Agent 评估代码生成（唯一入口） | `core/apps/eval/agent_eval.py` + CoreFacade `generate_agent_eval` / `inspect_agent_eval` / `enqueue_listed_agent_eval` | ✅ | 评估工程师绑定 `eval_code_generator`；HTTP `POST /entropy/eval/generate/{id}` 薄代理；Agent 上架 listed 异步入队；诊断页可生成/查看 skip 原因；生成物不适用（平台横切评估脚手架，不进入研发团队流水线） | 已合入 |

---

## 六、Skill 系统

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| build_ontology_domain_cards | `core/engine/skills/srs_delivery_review/bootstrap.py` | ✅ | 自动同步 | 已合入 |
| empty_bootstrap_payload | `core/engine/skills/srs_delivery_review/bootstrap.py` | ✅ | 自动同步 | 已合入 |
| build_toc_map | `core/engine/skills/srs_delivery_review/toc.py` | ✅ | 自动同步 | 已合入 |
| requirement_text_sha256 | `core/engine/skills/srs_delivery_review/handler.py` | ✅ | 自动同步 | 已合入 |
| tool_dry_run_impl_draft | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| tool_discard_impl_draft | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| tool_preview_impl_draft | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| skill_dry_run_handler_draft | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| skill_run_l1_sandbox_trial / run_l1_sandbox_trial | `core/api/core_facade.py` + `core/harness/maintenance/asset_compat.py` | ✅ | 外援 X07 L1 静态沙箱试调用（非 microVM）；生成物适用：已接线（Skill COMPAT） | 本批 |
| skill_set_semantic_probe_result / set_semantic_probe_result | `core/api/core_facade.py` + `core/harness/maintenance/asset_compat.py` | ✅ | 外援 X08 显式语义探针（禁止自动升 L2）；生成物适用：已接线 | 本批 |
| skill_discard_handler_draft | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| skill_preview_handler_draft | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| write_handler_draft_from_script | `core/harness/maintenance/asset_compat.py` | ✅ | 自动同步 | 已合入 |
| skill_schedulable_error | `core/harness/maintenance/asset_compat.py` | ✅ | 自动同步 | 已合入 |
| read_skill_compat | `core/harness/maintenance/asset_compat.py` | ✅ | 自动同步 | 已合入 |
| write_skill_compat | `core/harness/maintenance/asset_compat.py` | ✅ | 自动同步 | 已合入 |
| compute_skill_compat | `core/harness/maintenance/asset_compat.py` | ✅ | 自动同步 | 已合入 |
| skill_enable_handler_draft | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| skill_asset_compat_finalize | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| is_skill_schedulable | `core/harness/maintenance/asset_compat.py` | ✅ | 自动同步 | 已合入 |
| enable_handler_draft | `core/harness/maintenance/asset_compat.py` | ✅ | 自动同步 | 已合入 |
| finalize_skill_compat | `core/harness/maintenance/asset_compat.py` | ✅ | 自动同步 | 已合入 |
| scan_untrusted_skill_text | `core/apps/skills/skill_boundary.py` | ✅ | 自动同步 | 已合入 |
| content_gate_findings | `core/harness/maintenance/skill_boundary.py` | ✅ | ContentGate 启发式 findings（block/degrade/warn） | 本批 |
| content_gate_level | `core/harness/maintenance/skill_boundary.py` | ✅ | ContentGate 最高严重级别 | 本批 |
| apply_content_gate_to_compat | `core/harness/maintenance/skill_boundary.py` | ✅ | 合流写入 COMPAT issues/schedulable；生成物适用：已接线（导入横切） | 本批 |
| skill_skip_reason | `core/apps/skills/skill_boundary.py` | ✅ | 自动同步 | 已合入 |
| enable_skill_result | `core/apps/skills/skill_boundary.py` | ✅ | 自动同步 | 已合入 |
| resolve_e2e_url | `aiPlat-core/core/engine/skills/e2e_test/SKILL.md` | ✅ | 自动同步 | 已合入 |
| scaffold_spec_from_recon | `aiPlat-core/core/engine/skills/e2e_test/SKILL.md` | ✅ | 自动同步 | 已合入 |
| e2e_test | `aiPlat-core/core/engine/skills/e2e_test/SKILL.md` | ✅ | 自动同步 | 已合入 |
| orphan_finalize_status_payload | `core/harness/utils/execute_session.py` | ✅ | 自动同步 | 已合入 |
| orphan_seal_requires_quality_review | `core/harness/utils/execute_session.py` | ✅ | 自动同步 | 已合入 |
| procedural_memory_block | `core/harness/routing/skill_routing.py` | ✅ | 自动同步 | 已合入 |
| skill_catalog_entry | `core/harness/routing/skill_routing.py` | ✅ | 自动同步 | 已合入 |
| skill_trigger_text | `core/harness/routing/skill_routing.py` | ✅ | 自动同步 | 已合入 |
| scan_skill_dir | `` | ✅ | 自动同步 | 已合入 |
| _resolve_auto_trigger_allowed | `core/apps/skills/discovery.py` | ✅ | 自动同步 | 已合入 |
| UserModeTriggerSoftPass | `core/management/lint_rules/skill_quality.py` | ✅ | 自动同步 | 已合入 |
| InvocationModeCheck | `core/management/lint_rules/skill_quality.py` | ✅ | 自动同步 | 已合入 |
| MisplacedFileCompletionCheck | `core/management/lint_rules/skill_quality.py` | ✅ | 自动同步 | 已合入 |
| SkillNoOpPhrasesCheck | `core/management/lint_rules/skill_quality.py` | ✅ | 自动同步 | 已合入 |
| diff_security_score | `core/engine/skills/autoreview/routing.py` | ✅ | 自动同步 | 已合入 |
| ReviewRouting | `core/engine/skills/autoreview/routing.py` | ✅ | 自动同步 | 已合入 |
| build_sample_payload | `core/management/execution_examples.py` | ✅ | 自动同步 | 已合入 |
| rewrite_copied_description_values | `core/management/execution_examples.py` | ✅ | 自动同步 | 已合入 |
| examples_copy_field_descriptions | `core/management/execution_examples.py` | ✅ | 自动同步 | 已合入 |
| example_covers_required_schema | `core/management/execution_examples.py` | ✅ | 自动同步 | 已合入 |
| schema_from_io_list | `core/management/execution_examples.py` | ✅ | 自动同步 | 已合入 |
| resolve_skill_example_schema | `core/management/execution_examples.py` | ✅ | 自动同步 | 已合入 |
|_resolve_claude_md_inject_mode | `core/harness/syscalls/llm.py` | ✅ | 自动同步 | 已合入 |
| extract_skill_delivery_answer | `core/harness/utils/execute_session.py` | ✅ | 自动同步 | 已合入 |
| extract_file_sections | `core/harness/utils/inline_autoreview_workspace.py` | ✅ | 自动同步 | 已合入 |
| coerce_inline_delivery_text | `core/harness/utils/inline_autoreview_workspace.py` | ✅ | 自动同步 | 已合入 |
| stage_inline_delivery | `core/harness/utils/inline_autoreview_workspace.py` | ✅ | 自动同步 | 已合入 |
| autoreview_git_env_for_inline | `core/harness/utils/inline_autoreview_workspace.py` | ✅ | 自动同步 | 已合入 |
| emit_pre_llm_prep_close | `core/harness/utils/execute_session.py` | ✅ | 自动同步 | 已合入 |
| pre_llm_prep_close_ids | `core/harness/utils/execute_session.py` | ✅ | 自动同步 | 已合入 |
| llm_generate_event_stall_limit | `core/harness/utils/execute_session.py` | ✅ | 自动同步 | 已合入 |
| apply_workspace_skill_quality_fix | `core/api/routers/workspace_skills.py` | ✅ | 自动同步 | 已合入 |
| apply_engine_skill_quality_fix | `core/api/routers/engine_skills.py` | ✅ | 自动同步 | 已合入 |
| apply_quality_sop_to_skill_md | `core/management/execution_quality_review.py` | ✅ | 自动同步 | 已合入 |
| review_workspace_agent_output | `core/api/routers/workspace_agents.py` | ✅ | 自动同步 | 已合入 |
| review_engine_agent_output | `core/api/routers/agents.py` | ✅ | 自动同步 | 已合入 |
| review_workspace_skill_output | `core/api/routers/workspace_skills.py` | ✅ | 自动同步 | 已合入 |
| review_engine_skill_output | `core/api/routers/engine_skills.py` | ✅ | 自动同步 | 已合入 |
| resolve_pipeline_stage_review_binding | `core/management/execution_quality_review.py` | ✅ | 自动同步 | 已合入 |
| has_any_session_lock_for_run | `core/services/execution_store/metrics_mixin.py` | ✅ | 自动同步 | 已合入 |
| has_active_session_lock_for_run | `core/services/execution_store/metrics_mixin.py` | ✅ | 自动同步 | 已合入 |
| delete_expired_session_locks | `core/services/execution_store/metrics_mixin.py` | ✅ | 自动同步 | 已合入 |
| _looks_architecture | `core/management/execution_quality_review.py` | ✅ | 自动同步 | 已合入 |
| run_store_io | `core/services/execution_store/_base.py` | ✅ | 自动同步 | 已合入 |
| _output_schema_payload_keys | `core/apps/skills/registry.py` | ✅ | 自动同步 | 已合入 |
| sanitize_architecture_third_party | `core/management/execution_quality_review.py` | ✅ | 自动同步 | 已合入 |
| 架构分期 W1–W6 确定性补全 | `ensure_architecture_rollout_weeks`（`execution_quality_review`；delivery+review） | ✅ | 输入要求 6 周试点但产物只有「一个车间」时，按上报/审批/派修/看板补 W1–W6 + 风险；生成物适用（执行横切） | 已合入 |
| build_sop_handoff_appendix | `core/management/asset_audit.py` | ✅ | 自动同步 | 已合入 |
| build_sop_quality_appendix | `core/management/asset_audit.py` | ✅ | 自动同步 | 已合入 |
| fix_append_sop_goal | `core/management/asset_audit.py` | ✅ | 自动同步 | 已合入 |
| fix_append_sop_flow | `core/management/asset_audit.py` | ✅ | 自动同步 | 已合入 |
| fix_append_sop_role | `core/management/asset_audit.py` | ✅ | 自动同步 | 已合入 |
| fix_append_sop_handoff | `core/management/asset_audit.py` | ✅ | 自动同步 | 已合入 |
| fix_append_sop_quality | `core/management/asset_audit.py` | ✅ | 自动同步 | 已合入 |
| upsert_sop_appendix | `core/management/asset_audit.py` | ✅ | 自动同步 | 已合入 |
| upsert_sop_skill_refs_appendix | `core/management/asset_audit.py` | ✅ | 自动同步 | 已合入 |
| list_workspace_tool_names | `core/management/asset_audit.py` | ✅ | 自动同步 | 已合入 |
| list_workspace_agent_catalog | `core/management/asset_audit.py` | ✅ | 自动同步 | 已合入 |
| infer_id_from_label | `core/management/asset_audit.py` | ✅ | 自动同步 | 已合入 |
| infer_http_url_from_text | `core/management/asset_audit.py` | ✅ | 自动同步 | 已合入 |
| infer_mcp_allowed_tools | `core/management/asset_audit.py` | ✅ | 自动同步 | 已合入 |
| infer_mcp_endpoint | `core/management/asset_audit.py` | ✅ | 自动同步 | 已合入 |
| summarize_audit_issues | `core/management/asset_audit.py` | ✅ | 自动同步 | 已合入 |
| audit_mcp_server_config | `core/api/routers/mcp_admin.py` | ✅ | 自动同步 | 已合入 |
| audit_tool_config | `core/api/routers/tools.py` | ✅ | 自动同步 | 已合入 |
| audit_workspace_skill | `core/api/routers/workspace_skills.py` | ✅ | 自动同步 | 已合入 |
| UnrealizedSideEffectCheck | `core/management/lint_rules/side_effects.py` | ✅ | 自动同步 | 已合入 |
| skill_result_if_unrealized_side_effects | `core/harness/execution/skill_side_effect_gate.py` | ✅ | 自动同步 | 已合入 |
| unrealized_side_effect_reason | `core/harness/execution/skill_side_effect_gate.py` | ✅ | 自动同步 | 已合入 |
| WorkflowManager.dedupe_workflows | `core/management/workflow_manager.py` | ✅ | 自动同步 | 已合入 |
| WorkflowManager.find_equivalent | `core/management/workflow_manager.py` | ✅ | 自动同步 | 已合入 |
| AgentManager.dedupe_agents | `core/management/agent_manager.py` | ✅ | 自动同步 | 已合入 |
| AgentManager.find_equivalent | `core/management/agent_manager.py` | ✅ | 自动同步 | 已合入 |
| dedupe_workspace_agents | `core/api/routers/workspace_agents.py` | ✅ | 自动同步 | 已合入 |
| sanitize_execution_examples | `core/management/execution_examples.py` | ✅ | 审核/LLM/落盘用例统一清洗：禁止 description 或「示例：」当值；Agent/Skill/Tool/MCP 共用 | 已合入 |
| llm_examples_pass_schema_gate | `core/management/execution_examples.py` | ✅ | LLM 用例 ≥2 条且覆盖必填类型后才算成功；失败回退启发式且不写盘 | 已合入 |
| accept_llm_execution_examples | `core/management/execution_examples.py` | ✅ | **先拒抄 description 的原文**，再 sanitize/thin；禁止把「示例：说明」洗成路径后当 LLM 成功 | 已合入 |
| sop_excerpt_from_markdown | `core/management/execution_examples.py` | ✅ | 生成用例 prompt 注入 SKILL/AGENT 正文节选 | 已合入 |
| build_agent_task_examples | `core/management/execution_examples.py` | ✅ | 自动同步 | 已合入 |
| examples_are_generic | `core/management/execution_examples.py` | ✅ | 自动同步 | 已合入 |
| build_examples_from_input_schema | `core/management/execution_examples.py` | ✅ | 自动同步 | 已合入 |
| build_param_smoke_examples | `core/management/execution_examples.py` | ✅ | Tool/MCP 主路径+边界+复杂冒烟用例 | 已合入 |
| build_workflow_start_examples | `core/management/execution_examples.py` | ✅ | Workflow Start 测试输入用例 | 已合入 |
| workflow_example_to_start_inputs | `core/management/execution_examples.py` | ✅ | 用例 JSON → start_inputs | 已合入 |
| hints_for_skill_draft | `core/apps/common/boundary_hints.py` | ✅ | 自动同步 | 已合入 |
| hints_for_agent_draft | `core/apps/common/boundary_hints.py` | ✅ | 自动同步 | 已合入 |
| run_team_create_dialog_turn | `core/apps/builder/service/team_create_dialog.py` | ✅ | 自动同步 | 已合入 |
| run_mcp_create_dialog_turn | `core/apps/workbench/service/mcp_create_dialog.py` | ✅ | 自动同步 | 已合入 |
| run_tool_create_dialog_turn | `core/apps/tools/service/tool_create_dialog.py` | ✅ | 自动同步 | 已合入 |
| list_workspace_templates | `core/api/routers/workspace_agents.py` | ✅ | 自动同步 | 已合入 |
| upload_workspace_template | `core/api/routers/workspace_agents.py` | ✅ | 自动同步 | 已合入 |
| run_agent_create_dialog_turn | `core/apps/builder/service/agent_create_dialog.py` | ✅ | 自动同步 | 已合入 |
| run_skill_create_dialog_turn | `core/apps/skills/service/skill_create_dialog.py` | ✅ | 自动同步 | 已合入 |
| generate_workspace_skill_execution_examples | `core/api/routers/workspace_skills.py` | ✅ | SOP 节选 + 磁盘 schema（含 YAML input 列表）；`persist` 仅 `source=llm` | 已合入 |
| generate_engine_skill_execution_examples | `POST /skills/{id}/generate-execution-examples` + Core `ExecuteSkillModal` | ✅ | 与工作区同一 `run_generate_skill_execution_examples`；执行页「填入」+ LLM 生成 | 已合入 · 生成物适用（执行横切） |
| run_generate_skill_execution_examples | `core/apps/skills/service/skill_execution_examples_llm.py` | ✅ | 工作区/引擎共用生成+落盘门禁 | 已合入 |
| generate_skill_execution_examples_llm | `core/apps/skills/service/skill_execution_examples_llm.py` | ✅ | skill_execution 模型+SOP 节选；**原文先过 schema 门再清洗**（禁止把「示例：说明」洗成路径后当 LLM 成功）；失败启发式且不落盘 | 已合入 |
| generate_agent_execution_examples_llm | `core/apps/agents/service/agent_execution_examples_llm.py` | ✅ | 同门禁 + SOP 节选；编码/执行器冲突回退；启发式不写 AGENT.md | 已合入 |
| generate_workspace_agent_execution_examples | `core/api/routers/workspace_agents.py` | ✅ | SOP 节选；`persist` 仅 `source=llm`；启发式不写 AGENT.md | 已合入 |
| AgentManager.persist_execution_examples | `core/management/agent_manager.py` | ✅ | 自动同步 | 已合入 |
| generate_skill_autofill | `core/apps/skills/service/skill_autofill.py` | ✅ | 自动同步 | 已合入 |
| BaseSkill | `apps/skills/base.py` | ✅ | 自动同步 | 已合入 |
| SkillManager | `aiPlat-core/core/management/skill_manager.py` | ✅ | 自动同步 | 已合入 |
| Skill asset compat（Phase A） | `harness/maintenance/asset_compat.py`（apps re-export）+ InstallReport `assets[]` + `sys_skill_call` gate + `POST …/enable-handler-draft` + Skills「可用性」列 | ✅ | `COMPAT.yaml` tier/schedulable；脚本仅写 `handler.py.draft`；列表/导入三态；生成物适用：已接线（Skill 导入横切） | 本批 |
| Skill §5.4 升格预览页 | `preview_handler_draft` / `discard_handler_draft` / `dry_run_handler_draft` + `GET …/handler-draft-preview` + `POST …/discard|dry-run|enable-handler-draft` + `HandlerDraftUpgradeModal` | ✅ | 预览摘要/可改权限/SOP 差异→静态试跑→确认启用或丢弃（**非**一键直启用）；启用审计含 `draft_sha256`+`permissions_at_enable`；生成物适用：已接线（Skill 升格横切） | 本批 |
| Tool §5.4 升格预览页 | `preview_tool_impl_draft` / `discard_tool_impl_draft` / `dry_run_tool_impl_draft` + `ToolImplUpgradeModal` | ✅ | 对齐 Skill：预览→静态试跑→启用/丢弃，替代 Tools 一键直启用；生成物适用：已接线（Tool 升格横切） | 本批 |
| Hermetic MCP install→sync E2E | `aiPlat-core/core/tests/unit/test_tools/test_mcp_install_sync_hermetic_e2e.py` + `local_tools_server` stdio | ✅ | 本地假服务器（非公网/GitHub）；install→COMPAT connectable→sync→connected（失败诚实回落 connectable）；生成物适用：已接线（MCP 导入横切） | 本批 |
| Agent asset compat（Phase B） | `harness/maintenance/asset_compat.py` + `AgentInstaller` InstallReport `assets[]` + `run_workspace_agent` chat-lite gate + Agents「可用性」列 | ✅ | `persona_ready`/`bound_ready`/`needs_binding`/`blocked`；缺依赖仍可对话、全功能受限；生成物适用：已接线（Agent 导入横切） | 本批 |
| finalize_agent_compat | `core/harness/maintenance/asset_compat.py` | ✅ | 写出 Agent `COMPAT.yaml`（依赖级联） | 本批 |
| compute_agent_compat | `core/harness/maintenance/asset_compat.py` | ✅ | 评分 Agent tier / chat_ok / full_ok | 本批 |
| is_agent_chat_ok | `core/harness/maintenance/asset_compat.py` | ✅ | 无 COMPAT fail-open；blocked 拒绝对话 | 本批 |
| is_agent_fully_usable | `core/harness/maintenance/asset_compat.py` | ✅ | needs_binding → False（chat-lite） | 本批 |
| agent_asset_compat_finalize | `core/api/core_facade.py` | ✅ | CoreFacade 入口写 Agent COMPAT | 本批 |
| Tool/MCP asset compat（Phase C） | `harness/maintenance/asset_compat.py` + MCPInstaller/Runtime + `sys_tool_call` gate + Tools/MCP「可用性」列 + enable-impl-draft | ✅ | Tool `mapped`/`schema_only`/`needs_impl`；MCP `connectable`/`connected`/`gated`；断连不假绿；生成物适用：已接线（导入横切） | 本批 |
| finalize_mcp_compat / mark_mcp_connection | `core/harness/maintenance/asset_compat.py` | ✅ | MCP COMPAT 写出与连接态回写 | 本批 |
| finalize_tool_compat / enable_tool_impl_draft | `core/harness/maintenance/asset_compat.py` | ✅ | Tool COMPAT + `.py.draft` 启用 | 本批 |
| is_mcp_schedulable / is_tool_schedulable | `core/harness/maintenance/asset_compat.py` | ✅ | 无 COMPAT fail-open | 本批 |
| mcp_asset_compat_finalize / tool_asset_compat_finalize / tool_enable_impl_draft | `core/api/core_facade.py` | ✅ | CoreFacade Phase C 入口 | 本批 |
| list_mcp_gated_tools / confirm_mcp_tool / revoke_mcp_tool_confirm | `harness/maintenance/asset_compat.py` + `workspace/mcp/.../gated-tools` + `McpGatedToolsModal` | ✅ | MCP gated 逐工具确认（`policy.confirmed_tools`）；生成物适用：已接线（导入横切） | 本批 |
| mcp_list_gated_tools / mcp_confirm_tool / mcp_revoke_tool_confirm | `core/api/core_facade.py` | ✅ | CoreFacade gated 确认入口 | 本批 |
| Tool discovery/listing Phase D | `apps/tools/discovery.py` + `lifecycle.py` + CoreFacade report | ✅ | COMPAT 不可调度禁止热加载；published/listed 上架门；`register_with_report` 闭环；生成物适用：已接线 | 本批 |
| register_with_report | `core/apps/tools/discovery.py` | ✅ | 热加载 + skipped/assets[] | 本批 |
| tool_discovery_register_with_report | `core/api/core_facade.py` | ✅ | CoreFacade Phase D 入口 | 本批 |
| Phase D wrap：COMPAT 守卫 + discovery report | `scripts/check_asset_compat_gates.py` §98 + server lifespan + diagnostics/workspace endpoints | ✅ | 静态防回归；启动缓存 last report；只读诊断；生成物适用：已接线 | 本批 |
| Python 可读性注释守卫（全平台） | `scripts/check_python_docstring_guard.py` + `architecture_guard.sh` §99 + `pre-commit-hook.sh`；规约：工作区 `CLAUDE.md` 3a | ✅ | 触及面强制：模块 docstring / public+Args / 安全控制流「为什么」/ 禁废话注释；生成物适用：不适用（平台横切工程规范守卫） | 本批 |
| get_last_discovery_report / last_report_or_refresh | `core/apps/tools/discovery.py` | ✅ | 缓存/刷新 discovery report | 本批 |
| tool_discovery_last_report | `core/api/core_facade.py` | ✅ | CoreFacade 只读 last report | 本批 |

| review_report | engine/skills/autoreview/review_report.py | ✅ | 自动同步 | 已合入 |
| ------ | ------ | :---: | ------ | ------ |
| SkillRegistry | apps/skills/registry.py | ✅ | 注册/启用/禁用/版本管理/semver回滚 | 已合入 |
| **autoreview skill** | engine/skills/autoreview/ | ✅ | 自动代码审查引擎：单引擎/硬投票面板/MoA Deep Mode、3套preset、Scope Governor、auto_fixer (git stash回滚) | 已合入 |
| Code Review Gold Eval（ReviewBench 对齐） | `apps/evaluation/code_review_gold.py` + `scripts/eval_code_review_gold.py` + `POST /api/platform/apps/code-review-gold/evaluate` + `GET .../reports` + 种子 `workspace_seeds/eval/code_review_gold/`（**40 条 batch**） | ✅ | 租户黄金 PR 集 × 噪声档位 → P/R/P0/评论数/耗时；JSONL；`--install-seeds`；`--match-only`；`harness_factors` 快照；生成物适用：已接线（apps/eval 横切评测） | 已合入 |
| 同档位黄金集门禁（model/prompt 变更） | `apps/evaluation/gold_profile_gate.py` + `compute_agent_diff` 附加 `gold_gate` + `CoreFacade.evaluate_gold_profile_gate` | ✅ | 高风险变更须同 profile 近期非回归 gold；附 `harness_factor_delta` 漂移警告；生成物适用：已接线（Agent 配置 HITL 横切） | 已合入 |
| Novel→经验→Team Brain | `apps/evaluation/novel_experience_bridge.py` + `_maybe_record_novel` + ExperienceStore.confirm_promotion | ✅ | 未匹配 P0/P1 → experience pending（P0 require_review）；升级确认后 `publish_team_brain_manual`；**永不改 gold**；`AIPLAT_NOVEL_TO_EXPERIENCE`；生成物适用：已接线 | 已合入 |
| Harness 实验因子快照 | `apps/evaluation/harness_factors.py` | ✅ | gold 报告记录 coding_policy / done_verify / meta_tool / sandbox / isolate 等，防「只测 model=」幻觉；生成物适用：已接线 | 已合入 |
| autoreview handler | engine/skills/autoreview/handler.py | ✅ | 执行入口：温度分层(0.6探索/0.3决策)、preset加载、引擎隔离；支持 `inline_code` 审查 Agent ## FILE 产物（无 git diff 时） | 已合入 |
| autoreview diff_loader | engine/skills/autoreview/diff_loader.py | ✅ | Git Diff驱动：8000 tokens截断、dev/null保护、拒绝全仓库审查 | 已合入 |
| autoreview aggregator | engine/skills/autoreview/report_aggregator.py | ✅ | MoA投票聚合：行号锚点+3级投票+Aggregator LLM综合判断 | 已合入 |
| autoreview evidence_chain | engine/skills/autoreview/review_report.py | ✅ | v2.2: build_evidence()+clean_evidence()+to_markdown自动附加+_persist_review持久化 | 已合入 |
| autoreview pipeline_stage | engine/skills/autoreview/pipeline_stage.yaml | ✅ | depends_on[code_gen,test_gen], failure_strategy:skip_stage, timeout:120s | 已合入 |
| SkillExecutor | apps/skills/executor.py | ✅ | Agent调用 + 独立执行双路径 | 已合入 |
| skill_side_effect_gate | harness/execution/skill_side_effect_gate.py | ✅ | prompt 声明 write/network/exec 且无 handler 则拒绝执行（SIDE_EFFECT_UNREALIZED）；未声明 effects 时用 SOP/play_url 等证据推断上传类副作用；生成类 effects 用 emit | 已合入 |
| file_operations handler | engine/skills/file_operations/handler.py | ✅ | 假 prompt 改走 sys_tool_call → FileOperationsTool | 已合入 |
| skill_call syscall | harness/syscalls/skill.py | ✅ | PolicyGate + ApprovalGate + 审计；Agent 已绑定 required_skills 中途免二次 HITL（`is_agent_bound_required_skill`） | 已合入 |
| is_agent_bound_required_skill | apps/tools/skill_tools.py | ✅ | 判断 skill 是否在运行中 Agent 的 `_bound_skill_ids`；用于 PolicyGate 豁免二次审批 | 已合入 |
| 5 准入标准 | docs/skills/architecture.md | ✅ | 独立/边界/复用/治理/执行单元 | 已合入 |
| 副作用声明 | [概念] | ✅ | SKILL.md frontmatter — 文档条目；effects: type/idempotent/rollback | 待核实 |
| EvolutionEngine | apps/skills/evolution/engine.py | ✅ | AI草稿→模拟→人工审批 | 已合入 |
| Skill Lint 10规则 | management/lint_rules.yaml | ✅ | name/version/category/schema 校验 | 已合入 |
| Skill 质量 lint（no-op / FILE 错绑 / invocation_mode） | `management/lint_rules/skill_quality.py` | ✅ | 空话短语、非 codegen 误用 ## FILE: completion、user/auto 与 auto_trigger_allowed 对齐检测 | 已合入 |
| Engine Skill 全量质量 lint | `scripts/lint_engine_skills.py` + arch_guard §46 `engine_skill_quality_lint` | ✅ | 扫 `core/engine/skills/*/SKILL.md`：handler/hybrid 配对、FILE 验收错绑、no-op、invocation_mode 冲突；**E4** 未知 `execution_type`、prompt+mutating effects 无 handler；CI + pre-commit（改 engine SKILL 时）阻断；生成物不适用（引擎横切） | 已合入 |
| Skill invocation_mode | `aiPlat-core/core/engine/skills/e2e_test/SKILL.md` `invocation_mode: user\|auto` + `auto_trigger_allowed` | ✅ | user=仅显式调用（SkillMatcher/candidates 跳过）；auto=可自动路由；工作区 autofill 默认 user；engine 默认 auto | 已合入 · 生成物适用（已接线：discovery/contract/routing） |
| Skill Corpus syscalls（agentic skill router） | `harness/syscalls/skill_corpus.py`（`sys_skill_corpus_search` / `inspect` / `select`） | ✅ | 可搜索含 disabled 的 skill 语料 → 检视元数据 → 显式 select 取正文并审计；生成物不适用（引擎横切 syscall） | 已合入 |
| unrealized_side_effect | management/lint_rules/side_effects.py | ✅ | prompt 声明 write/network 且无 handler → lint error（不一键编造 handler） | 已合入 |
| 滑动窗口衰减追踪 | apps/skills/registry.py | ✅ | recent_pass_rate + decayed_at | 已合入 |
| AutoLearner | harness/evo_compute/evolution_engine.py | ✅ | 失败分析→SkillDraft→审批→注册 | 已合入 |
| AutoLearner.simulate confidence uplift | `harness/learning/__init__.py` | ✅ | 神经层：模拟 pass_rate≥0.8 抬升 confidence，使 `process_pending(0.9)` 可达；simulate 不直接 approve；生成物适用：不适用 | 本批 |
| SkillRouting | harness/routing/skill_routing.py | ✅ | Canary/A-B/Shadow/Auto-Rollback | 已合入 |
| SkillRouting weight persist | `harness/routing/skill_routing.py`（`~/.aiplat/routing/skill_weights.json`；`AIPLAT_SKILL_WEIGHT_PERSIST`） | ✅ | `/routing/learn` 调权落盘，重启后 hydrate 保 ReAct skill 排序；生成物适用：不适用（引擎横切） | 本批 |
| Completion Criterion | [概念] | ✅ | 30个 SKILL.md frontmatter — 统计数据；每个 skill 显式声明完成条件，5类模板（知识/生成/工程/测试/交互） | 待核实 |
| Grilling 追问技能 | engine/skills/grilling/SKILL.md | ✅ | Matt Pocock 风格：一次一问 + ≤3推荐选项 + 读文件原则 | 已合入 |
| **GrillingBridge** | ⚠️ deprecated core/api/core_facade.py:1103-1276` + `routers/grilling.py | ✅ | v2.9: 11入口统一需求澄清 —— start/answer/skip/finalize API + 10种默认维度 + domain YAML interview_dimensions + GrillPanel前端组件(modal/sidebar/inline) | 已合入 |
| **migrate-classify** | aiPlat-core/core/api/routers/wiki.py:2703` + `graph_index.py:212 | ✅ | v2.9: 本体类重命名安全迁移 —— YAML改名 + GraphIndex节点class_name批量更新 | 已合入 |
| **DomainRouter 自动失效** | aiPlat-core/core/api/routers/wiki_ontology_engine.py:1408` + `aiPlat-core/core/api/core_facade.py:2310+ | ✅ | v2.9: 本体YAML CRUD操作后自动失效DomainRouter缓存，下次classify()重建索引 | 已合入 |
| **auto_ontology_pipeline** | aiPlat-core/core/api/core_facade.py:1037 | ✅ | v2.9: 文档变化→本体引擎自动触发，闭合向量KB→Wiki→GraphIndex三段断层 | 已合入 |
| **Adamic-Adar 图相似度** | aiPlat-core/core/harness/ontology_engine/graph_index.py:619-691` + `graph_inference.py:145 | ✅ | v2.9: AA(u,v)=Σ1/log(deg(z)) — 稀有共享邻居权重加权，推理边置信度加成 | 已合入 |
| **Louvain 社区检测** | aiPlat-core/core/harness/ontology_engine/graph_index.py:695-782 | ✅ | v2.9: 模块度优化的社区发现算法，169节点中检测出5个知识群落 | 已合入 |
| **Deep Research Level 4** | ⚠️ deprecated aiPlat-core/core/harness/syscalls/retrieval_crag.py:133-196` + `materials_chat.py:526 | ✅ | v2.9: CRAG四级降级 — DuckDuckGo联网搜索(AIPLAT_DEEP_RESEARCH_ENABLED) | 已合入 |
| **Entity Title Cleaner** | ontology_engine/engine.py:151 | ✅ | v2.9: _clean_entity_title() — 自动剥离###/-/1./**粗体**等markdown噪声 | 已合入 |
| **知识漂移治理** | aiPlat-core/core/apps/evaluation/staleness_monitor.py` + `harness/knowledge/wiki_engine.py | ✅ | v2.9: 来源追溯(detect_communities source_doc_id)+权威优先级(source_priority)+漂移告警(24h cron) | 已合入 |
| **Drift Status API** | api/routers/diagnostics.py:2498-2585 | ✅ | v2.9: GET /diagnostics/drift-status + POST /diagnostics/drift-rebuild — 漂移报告+自动重建 | 已合入 |
| **wiki_retriever authority** | aiPlat-core/core/harness/knowledge/wiki_retriever.py:589-634 | ✅ | v2.9: 检索评分增加authority维度(15%)，source_priority≥8强制置顶 | 已合入 |
| **GrillingGate 运行时注入** | loop/base.py:247-340 | ✅ | v2.9: ReActLoop推理前自动检测输入歧义，无需Agent声明required_skills | 已合入 |
| **docs/ watch_directory** | ⚠️ deprecated api/rest/routes.py:3282 | ✅ | v2.9: /platform/kb/watch端点修复+docs/目录已配置30s轮询自动同步 | 已合入 |
| **SystemHealth Index** | `apps/evaluation/system_health.py` + `api/routers/diagnostics.py` | ✅ | v2.9: EWMA加权聚合4子系统(OntologyAudit+Staleness+ConfigDrift+EvalMetrics)→0-100指数 | 已合入 |
| **SelfHealGate** | apps/evaluation/self_heal_gate.py | ✅ | v2.9: 3级自愈门控(AUTO/SUGGEST/REJECT)+业务重要性加权(production降级) | 已合入 |
| **ConstraintValidator** | apps/evaluation/constraint_validator.py | ✅ | v2.9: 4种过期检测(file/model/phase/skill)→CRITICAL/HIGH/WARNING | 已合入 |
| **BusinessValueTranslator** | aiPlat-core/core/apps/evaluation/business_value.py(planned)` + `frontend/src/pages/Diagnostics/BusinessValueReport.tsx | ✅ | v2.9: 技术评分→业务KPI翻译(5维度+per-agent明细+续费报告) | 已合入 |
| **EvalMetrics P0-P2** | aiPlat-core/core/harness/evaluation/eval_metrics.py`+`eval_types.py | ✅ | v2.9: TrajectoryMatch(3模式)+Correctness(expectedResponse)+TextQuality(3维1call)+ContentSafety+Refusal | 已合入 |
| **ConfigDriftDetector** | apps/evaluation/config_drift_detector.py | ✅ | v2.9: 4维漂移检测(hitl/skill/model/phase)+24h cron | 已合入 |
| **AgentConfigDiff** | apps/evaluation/agent_config_diff.py | ✅ | v2.9: AGENT.md版本对比(added/removed/changed+risk_level)→HITL审批 | 已合入 |
| **SkillExporter** | aiPlat-core/core/apps/evaluation/skill_exporter.py | ✅ | v2.9: SKILL.md→OpenAI/LangChain/Anthropic三格式导出 | 已合入 |
| **AdoptionMetrics** | apps/evaluation/adoption_metrics.py | ✅ | v2.9: 员工采纳度(agent调用+GrillRate+HITL行为+抵触热点)+培训效果对比 | 已合入 |
| **OntologyAudit** | aiPlat-core/core/apps/evaluation/ontology_audit.py | ✅ | v2.9: 类覆盖率/关系密度/状态机活跃度/孤儿检测→治理建议 | 已合入 |
| PostprocessCorrector | `core/apps/evaluation/postprocess.py` | ✅ | 输出小修：JSON 垃圾字符/围栏/尾逗号，避免整段重问模型 | 已合入 |
| evaluate_tag_assertions | `core/apps/evaluation/tag_assertions.py` | ✅ | 浏览器证据按 tag 断言（快照/控制台/网络/耗时） | 已合入 |
| Leading Words 术语表 | [概念] | ✅ | 8个工程先验词汇（tight loop/tracer bullet/deep module/seam等） | 已合入 |
| Action Type 操作契约 | harness/interfaces/skill.py` + `apps/skills/executor.py | ✅ | submission_criteria前置校验 + permissions角色控制 + side_effects声明 + _evaluate_criterion()执行前拦截 | 已合入 |
| field-assessment HMESI增强 | apps/skills/registry.py:1651-1690 | ✅ | 诊断报告注入历史案例检索(search_pages)+跨域类比(discover_cross_domain_analogs)+§4.65预期干预效果表格(HMESI Step 3) | 已合入 |
| 诊断溯源（证据等级） | apps/skills/registry.py:1318-1323` + `:1692-1710 | ✅ | §1表格新增证据等级列(本体实例/历史案例/LLM推测)+system prompt注入三级标注规则，至少50%行需有据可查 | 已合入 |
| **canary_runner** | engine/skills/canary_runner/SKILL.md | ✅ | 灰度发布执行器（prompt），调用 /fde/canary API | 已合入 |
| **manual_generator** | engine/skills/manual_generator/SKILL.md | ✅ | 交付手册生成器（prompt），调用 /fde/manual/generate | 已合入 |
| **register_fde_prompts** | apps/fde/prompts/**init**.py | ✅ | FDE域prompt自动注册（7个），启动时回调注册 | 已合入 |
| **模块 Prompt 管理系统 | [概念] | ✅ | apps/{module}/prompts.py（6 模块）— 模板架构；prompt_loader 域 prompt 迁移至各模块：fde(8)/builder(8)/skills(4)/eval(2)/knowledge(5)/workbench(4) | 待核实 |
| **finetune 模块搬迁** | apps/finetune/ | ✅ | 从 harness/finetune/ + schemas_finetune.py 搬迁至标准模块目录结构 | 已合入 |
| **common_schemas** | apps/common_schemas.py | ✅ | 平台层通用响应模型（StatusResponse/ListResponse/ItemResponse）— 替换全系统 response_model=dict | 已合入 |

---

## 七、安全与治理

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| e2e_recon_wiring | `core/harness/observability/architecture_health.py` | ✅ | 自动同步 | 已合入 |
| execution_seal_wiring | `core/harness/observability/architecture_health.py` | ✅ | 自动同步 | 已合入 |
| resolve_task_context | `core/harness/infrastructure/gates/approval_reviewer.py` | ✅ | 自动同步 | 已合入 |
| provenance_forces_hard_floor | `core/harness/infrastructure/gates/session_write_provenance.py` | ✅ | 自动同步 | 已合入 |
| record_session_write | `core/harness/infrastructure/gates/session_write_provenance.py` | ✅ | 自动同步 | 已合入 |
| SessionWriteProvenance | `core/harness/infrastructure/gates/session_write_provenance.py` | ✅ | 自动同步 | 已合入 |
| redact_tool_args | `core/harness/infrastructure/gates/approval_reviewer.py` | ✅ | 自动同步 | 已合入 |
| review_proposed_action | `core/harness/infrastructure/gates/approval_reviewer.py` | ✅ | 自动同步 | 已合入 |
| set_unattended_attendance | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| resolve_unattended_approval | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| list_unattended_approval_inbox | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| refuse_unattended_self_approve | `core/harness/infrastructure/gates/approval_inbox.py` | ✅ | 自动同步 | 已合入 |
| park_if_unattended | `core/harness/infrastructure/gates/approval_inbox.py` | ✅ | 自动同步 | 已合入 |
| ApprovalInboxStore | `core/harness/infrastructure/gates/approval_inbox.py` | ✅ | 自动同步 | 已合入 |
| evaluate_tool_shell_risk | `core/harness/infrastructure/gates/shell_command_risk.py` | ✅ | 自动同步 | 已合入 |
| analyze_shell_command | `core/harness/infrastructure/gates/shell_command_risk.py` | ✅ | 自动同步 | 已合入 |
| build_approval_provenance | `core/harness/infrastructure/gates/approval_gate.py` | ✅ | 自动同步 | 已合入 |
| check_hard_floor | `core/harness/infrastructure/gates/approval_gate.py` | ✅ | 自动同步 | 已合入 |
| build_architecture_health_report | `core/harness/observability/architecture_health.py` | ✅ | 自动同步 | 已合入 |
| truncate_repetition | `core/harness/utils/repetition_guard.py` | ✅ | 自动同步 | 已合入 |
| arch_guard_b84 | `scripts/architecture_guard.sh` | ✅ | 自动同步 | 已合入 |
| PromptAuditRules | `core/harness/audit/prompt_audit_rules.py` | ✅ | 提示词审计规则 | 已合入 |
| coupling_metrics | `scripts/coupling_metrics.py` + `scripts/baselines/coupling_baseline.json` | ✅ | 耦合度量基线：AST import-degree → avg_degree/max_degree(non-agg)/top-20 + baseline ratchet（roadmap §0.2） | 待合入 |
| §94b BOUNDARY 覆盖 | `scripts/architecture_guard.sh` | ✅ | harness 48 一级子目录 BOUNDARY.yaml 全量覆盖检查（roadmap §0.3，缺则 FAIL） | 待合入 |
| ManagedPolicy | `aiPlat-platform/auth/schemas_policy.py` | ✅ | 企业远程托管策略 (managed 键本地不可覆盖, P1-A6) | 已合入 |
| PIIDetector | `aiPlat-core/core/services/pii_detector.py` | ✅ | 自动同步 | 已合入 |
| prompt_auditor | harness/audit/prompt_auditor.py | ✅ | 自动同步 | 已合入 |
| semantic_gate | harness/infrastructure/gates/semantic_gate.py | ✅ | 自动同步 | 已合入 |
| cross_validation_gate | harness/infrastructure/gates/cross_validation_gate.py | ✅ | 自动同步 | 已合入 |
| completion_gate | harness/infrastructure/gates/completion_gate.py | ✅ | 自动同步 | 已合入 |
| audit_trail_gate | harness/infrastructure/gates/audit_trail_gate.py | ✅ | 自动同步 | 已合入 |
| agent_manager | management/agent_manager.py | ✅ | 自动同步 | 已合入 |
| skill_manager | management/skill_manager.py | ✅ | 自动同步 | 已合入 |
| workflow_manager | management/workflow_manager.py | ✅ | 自动同步 | 已合入 |
| DataFormStage | `aiPlat-management/frontend/src/components/AppStages/DataFormStage.tsx` | ✅ | 自动同步 | 已合入 |
| DataTableStage | `aiPlat-management/frontend/src/components/AppStages/DataTableStage.tsx` | ✅ | 自动同步 | 已合入 |
| FileUploadStage | `aiPlat-management/frontend/src/components/AppStages/FileUploadStage.tsx` | ✅ | 自动同步 | 已合入 |
| ProgressPoller | `aiPlat-management/frontend/src/components/AppStages/ProgressPoller.tsx` | ✅ | 自动同步 | 已合入 |
| ResultDashboard | `aiPlat-management/frontend/src/components/AppStages/ResultDashboard.tsx` | ✅ | 自动同步 | 已合入 |
| APP_STAGE_REGISTRY | `aiPlat-management/frontend/src/components/AppStages/index.ts` | ✅ | AppStage 组件注册表：8 种组件映射替代 AppPage 硬编码分发（2026-08-25，新增组件无需改 AppPage） | 待合入 |
| MarkdownViewerStage | `aiPlat-management/frontend/src/components/AppStages/MarkdownViewerStage.tsx` | ✅ | 文本/报告/分析产物 markdown 展示组件（agent 模式新增，2026-08-25） | 待合入 |
| StatCardsStage | `aiPlat-management/frontend/src/components/AppStages/StatCardsStage.tsx` | ✅ | KPI 指标卡片组件（agent 模式新增，2026-08-25） | 待合入 |
| KanbanBoardStage | `aiPlat-management/frontend/src/components/AppStages/KanbanBoardStage.tsx` | ✅ | 看板列状态流转组件（agent 模式新增，2026-08-25） | 待合入 |
| KnowledgeFactoryPage | `aiPlat-management/frontend/src/pages/KnowledgeFactory/KnowledgeFactoryPage.tsx` | ✅ | 自动同步 | 已合入 |
| AppLayout | `aiPlat-management/frontend/src/components/layout/AppLayout.tsx` | ✅ | 自动同步 | 已合入 |
| SystemOverview | `aiPlat-management/frontend/src/pages/SystemOverview/SystemOverview.tsx` | ✅ | 自动同步 | 已合入 |
| ValueDashboard | `aiPlat-management/frontend/src/pages/ValueCenter/ValueDashboard.tsx` | ✅ | 自动同步 | 已合入 |
| ExecutionViewer | `aiPlat-management/frontend/src/components/ExecutionViewer/ExecutionViewer.tsx` | ✅ | 运行图/事件回放；进行中可 `runApi.cancel`；完成后「副作用恢复指引」→ `POST /runs/{id}/undo` 的可解释 409（file checkpoints / 域回滚），链到 `/core/checkpoints` | 已合入 |
| 运行回滚可解释指引 | `harness/execution/run_rollback_guidance.py` + `POST /runs/{id}/undo` | ✅ | 完成后无通用 undo；返回 alternatives + checkpoint 预览；生成物不适用（平台横切） | 已合入 |
| Ontology 种子离线就绪 | `scripts/check_ontology_seeds_offline.py` + `ops_harness_ready_check.sh` | ✅ | 工作区 `workspace_seeds/ontologies/*.yaml` parse 门禁；可选 copy→`~/.aiplat/ontologies`；Graph ingest 仍需 runtime；生成物不适用 | 已合入 |
| 发布习惯门：ops harness ready | `scripts/ops_harness_ready_check.sh` + `.github/workflows/aiplat-contracts-guard.yml`（Ops harness ready）+ Governance「Gold match-only」CTA | ✅ | CI 强制：gold `--match-only` + ontology offline YAML + IDE capture hooks；与 Governance 值班板 `release_habit` / 一键 CTA 同门；install-seeds 最佳努力；生成物不适用（平台横切发布门禁） | 已合入 |
| WorkflowsPage | `aiPlat-management/frontend/src/pages/Core/Workflows/WorkflowsPage.tsx` | ✅ | 自动同步 | 已合入 |
| Credentials | `aiPlat-management/frontend/src/pages/Core/Credentials/Credentials.tsx` | ✅ | 自动同步 | 已合入 |
| AnimationFSM | `aiPlat-management/frontend/src/components/digital-human/AnimationFSM.ts` | ✅ | 自动同步 | 已合入 |
| Rollouts | `aiPlat-management/frontend/src/pages/Core/Learning/Rollouts/Rollouts.tsx` | ✅ | 自动同步 | 已合入 |
| Resources | `aiPlat-management/frontend/src/pages/Core/Resources/Resources.tsx` | ✅ | 自动同步 | 已合入 |
| SkillPacks | `aiPlat-management/frontend/src/pages/Core/SkillPacks/SkillPacks.tsx` | ✅ | 自动同步 | 已合入 |
| Variables | `aiPlat-management/frontend/src/pages/Core/Variables/Variables.tsx` | ✅ | 自动同步 | 已合入 |
| BrowserTestPanel | `aiPlat-management/frontend/src/pages/Diagnostics/BrowserTest/BrowserTestPanel.tsx` | ✅ | 自动同步 | 已合入 |
| CapabilityGraph | `aiPlat-management/frontend/src/pages/Diagnostics/CapabilityGraph/CapabilityGraph.tsx` | ✅ | 自动同步 | 已合入 |
| CapabilityPolicy | `aiPlat-management/frontend/src/pages/Diagnostics/CapabilityPolicy/CapabilityPolicy.tsx` | ✅ | 自动同步 | 已合入 |
| ChangeControl | `aiPlat-management/frontend/src/pages/Diagnostics/ChangeControl/ChangeControl.tsx` | ✅ | 自动同步 | 已合入 |
| CodeIntel | `aiPlat-management/frontend/src/pages/Diagnostics/CodeIntel/CodeIntel.tsx` | ✅ | 自动同步 | 已合入 |
| ExecBackends | `aiPlat-management/frontend/src/pages/Diagnostics/ExecBackends/ExecBackends.tsx` | ✅ | 自动同步 | 已合入 |
| PolicyDebug | `aiPlat-management/frontend/src/pages/Diagnostics/PolicyDebug/PolicyDebug.tsx` | ✅ | 自动同步 | 已合入 |
| RoutingDashboard | `aiPlat-management/frontend/src/pages/Diagnostics/RoutingReplay/RoutingDashboard.tsx` | ✅ | 自动同步 | 已合入 |
| RoutingReplayDetail | `aiPlat-management/frontend/src/pages/Diagnostics/RoutingReplay/RoutingReplayDetail.tsx` | ✅ | 自动同步 | 已合入 |
| RoutingReplayList | `aiPlat-management/frontend/src/pages/Diagnostics/RoutingReplay/RoutingReplayList.tsx` | ✅ | 自动同步 | 已合入 |
| ArchitectureView | `aiPlat-management/frontend/src/pages/SystemGraph/ArchitectureView.tsx` | ✅ | 自动同步 | 已合入 |
| GraphCanvas | `aiPlat-management/frontend/src/pages/SystemGraph/GraphCanvas.tsx` | ✅ | 自动同步 | 已合入 |
| GraphChat | `aiPlat-management/frontend/src/pages/SystemGraph/GraphChat.tsx` | ✅ | 自动同步 | 已合入 |
| LayerLegend | `aiPlat-management/frontend/src/pages/SystemGraph/LayerLegend.tsx` | ✅ | 自动同步 | 已合入 |
| NodeDetailPanel | `aiPlat-management/frontend/src/pages/SystemGraph/NodeDetailPanel.tsx` | ✅ | 自动同步 | 已合入 |
| RulesPanel | `aiPlat-management/frontend/src/pages/SystemGraph/RulesPanel.tsx` | ✅ | 自动同步 | 已合入 |
| SearchBar | `aiPlat-management/frontend/src/pages/SystemGraph/SearchBar.tsx` | ✅ | 自动同步 | 已合入 |
| SkillMarketplace | `aiPlat-management/frontend/src/pages/Workspace/SkillMarketplace/SkillMarketplace.tsx` | ✅ | 自动同步 | 已合入 |
| agentStore | `aiPlat-management/frontend/src/stores/agentStore.ts` | ✅ | 自动同步 | 已合入 |
| kbStore | `aiPlat-management/frontend/src/stores/kbStore.ts` | ✅ | 自动同步 | 已合入 |
| mcpStore | `aiPlat-management/frontend/src/stores/mcpStore.ts` | ✅ | 自动同步 | 已合入 |
| memoryStore | `aiPlat-management/frontend/src/stores/memoryStore.ts` | ✅ | 自动同步 | 已合入 |
| skillStore | `aiPlat-management/frontend/src/stores/skillStore.ts` | ✅ | 自动同步 | 已合入 |
| workspaceAgentStore | `aiPlat-management/frontend/src/stores/workspaceAgentStore.ts` | ✅ | 自动同步 | 已合入 |
| workspaceMcpStore | `aiPlat-management/frontend/src/stores/workspaceMcpStore.ts` | ✅ | 自动同步 | 已合入 |
| workspaceSkillStore | `aiPlat-management/frontend/src/stores/workspaceSkillStore.ts` | ✅ | 自动同步 | 已合入 |
| workspaceToolStore | `aiPlat-management/frontend/src/stores/workspaceToolStore.ts` | ✅ | 自动同步 | 已合入 |
| animations | `aiPlat-management/frontend/src/styles/animations.ts` | ✅ | 自动同步 | 已合入 |

| theme | `aiPlat-management/frontend/src/styles/theme.ts` | ✅ | 自动同步 | 已合入 |
| ------ | ------ | :---: | ------ | ------ |
| PolicyGate | harness/infrastructure/gates/policy_gate.py | ✅ | 统一权限检查 + 架构边界实时拦截 | 已合入 |
| resolve_policy_fail_mode | harness/infrastructure/gates/policy_gate.py | ✅ | 权限 infra 降级 open/ask/closed；**P0-2**：profile 默认（prod/staging→closed，dev→ask，未设→open）；prod open 须 `AIPLAT_POLICY_FAIL_OPEN_UNTIL`；非关键固定 open+审计；生成物不适用（平台横切） | 已合入 |
| default_fail_mode_for_profile / audit_policy_fail_mode_config | harness/infrastructure/gates/policy_gate.py | ✅ | P0-2 灰度默认与漂移快照；architecture_health 接线；生成物不适用 | 已合入 |
| is_hard_floor_escape_active / audit_hard_floor_escape | harness/infrastructure/gates/approval_gate.py | ✅ | P0-2：hard-floor 逃生须 `DISABLED`+未来 `UNTIL`，过期自动恢复；健康检查漂移；生成物不适用 | 已合入 |
| apply_architecture_profile | ⚠️ deprecated core/schemas_builder.py | ✅ | 阶段 architecture_profile（oneshot/react_tools/plan_execute/reflect_loop）覆盖 backend+agent_type；upgrade_policy=off\|signals\|aggressive；code_split 后端编码试点 plan_execute；生成物适用（team YAML） | 已合入 |
| ApprovalGate | harness/infrastructure/approval/manager.py | ✅ | approve/deny/pending，双门禁 | 已合入 |
| Prompt 注入防护 | harness/syscalls/llm.py:125 | ✅ | 6条正则+特殊token过滤+覆盖防护指令 | 已合入 |
| 记忆投毒防御 | harness/memory/base.py:39 | ✅ | source_tag/trust_weight/provenance | 已合入 |
| PII 脱敏（全量覆盖） | kb/service.py` → `_mask_pii()` + `services/pii_detector.py | ✅ | 手机/身份证/邮箱/银行卡/地址/IP，全部 6 条入库路径已覆盖 | 已合入 |
| CodeAuditor | harness/security/code_auditor.py | ✅ | 注入/XSS/CSRF/认证/授权检查 | 已合入 |
| RBAC 多租户 | [概念] | ✅ | platform 层 — 架构决策；tenant + actor + scopes 三级隔离 | 待核实 |
| 架构守卫 190 规则 + AST 未定义符号守卫 | [配置] | ✅ | §1-§76 自动扫描 + guard_undefined_names.py（第 17 维"未定义变量"升级为 AST 级，2026-08-19） | 已合入 |
| 190 条 CI 检查 + AST 守卫 | scripts/architecture_guard.sh | ✅ | 零依赖 grep 扫描 + AST 级未定义符号检查 | 已合入 |
| 前端 API 契约检查 | ../../scripts/guard_frontend.py | ✅ | TS fetch ↔ Python data.get 一致性 | 已合入 |
| PII 检测脱敏 | services/pii_detector.py | ✅ | 手机/身份证/邮箱/银行卡/地址/IP，Presidio+正则双引擎 | 已合入 |
| 合规报告 SOC2/ISO27001 | management/compliance_checks.py | ✅ | 12检查 + SOC2 CC/ISO27001 A映射 + 自动报告生成 | 已合入 |
| 架构契约上下文注入 | harness/utils/prompt_loader.py` → `harness/assembly/prompt_assembler.py | ✅ | coding-contract 模板在代码生成前注入 Agent system prompt（6条核心约束） | 已合入 |
| ContextAssembler 上下文组装 | harness/assembly/context_assembler.py | ✅ | PromptContext + TokenBudgetManager：token 预算、压缩阈值、来源归因 | 已合入 |
| Compaction Prompt 压缩模板 | harness/assembly/compaction_prompt.py | ✅ | ReActLoop 可配置压缩 prompt（`get_compaction_prompt` / `AIPLAT_COMPACTION_PROMPT`） | 已合入 |
| 审计日志防篡改 | ../../aiPlat-platform/governance/audit/logger.py | ✅ | SHA-256 链式哈希 + verify_integrity()；生成物不适用（理由：平台横切审计，生成应用由平台侧强制执行） | 已合入 |
| 对象级权限 | policy/object_permission.py | ✅ | 每实体/每动作/每角色细粒度控制，支持本体继承 | 已合入 |
| 字段级安全 | policy/field_level_security.py | ✅ | 单元/字段级数据可见性，Palantir CBAC对齐 | 已合入 |
| 技能签名验证 | security/skill_signature_gate.py | ✅ | Ed25519 签名校验 + 可信公钥注册表 | 已合入 |
| SecretsManager | harness/infrastructure/secrets_manager.py | ✅ | AES-256-GCM 加密存储 + 审计日志 | 已合入 |
| secret_handle_bridge | harness/infrastructure/secret_handle_bridge.py | ✅ | 接线 SecretsManager→infra.secrets；工具参数明文密钥拒绝（`wire_secret_resolver` / `plan_tool_egress`）；生成物适用：不适用（平台横切密钥门） | 本批 |
| Ed25519 签名 | harness/infrastructure/crypto/signature.py | ✅ | 密钥生成/签名/验签，技能/制品完整性保护 | 已合入 |
| CryptoSecretBox | harness/infrastructure/crypto/secretbox.py | ✅ | 对称加密盒，运行时密钥保护 | 已合入 |
| DI 容器 | harness/infrastructure/di/**init**.py | ✅ | 依赖注入容器，12/18服务调用已转换 | 已合入 |
| Config Settings | harness/infrastructure/config/settings.py | ✅ | 层级配置管理 + 环境变量覆盖 | 已合入 |
| SSO/OIDC 集成 | ../../aiPlat-platform/auth/identity_provider.py | ✅ | Keycloak/Azure AD/Okta，discovery/jwks映射 + login/callback/token API | 已合入 |
| CrisisDetector | harness/security/crisis_detector.py | ✅ | 自伤/暴力/危急三級检测，WARN/BLOCK/SILENT 模式 | 已合入 |
| CrisisGate | harness/security/crisis_gate.py | ✅ | syscall 边界危机拦截，ALLOW/WARN/FLAG/BLOCK/ESCALATE | 已合入 |
| EmotionTracker | harness/security/emotion_tracker.py | ✅ | 跨会话情绪弧追踪 + 过度依赖检测 | 已合入 |
| ApprovalGate (危险命令) | harness/infrastructure/gates/approval_gate.py | ✅ | 25规则危险操作检测，CRITICAL/HIGH/MEDIUM/LOW 四级，集成 PolicyGate；**Hard floors**：CRITICAL 不可被 auto_approve / session 批准 / `AIPLAT_APPROVALS_DISABLED` 降低（仅 `AIPLAT_HARD_FLOOR_DISABLED` 逃生）；审计写 `approval_provenance` | 已合入 |
| Tool RiskClass | harness/infrastructure/gates/risk_class.py | ✅ | OpenWorker 启发：`READ/EGRESS/WRITE_LOCAL/EXEC/EXTERNAL`；覆盖只可加严；`PolicyGate.check_tool` + `sys_tool_call` 审计透传；生成物不适用（平台横切治理） | 已合入 |
| Shell command risk | harness/infrastructure/gates/shell_command_risk.py | ✅ | OpenWorker P1：opaque/`$()`/管道、arg-executor（sudo/xargs/docker…）、解释器 `-c`、find `-exec` 等强制 hard floor；接入 ApprovalGate；生成物不适用（平台横切治理） | 已合入 |
| Unattended Approval Inbox | harness/infrastructure/gates/approval_inbox.py | ✅ | OpenWorker P1：attendance=`attended\|inbox\|auto`；无人值守 park 持久队列；`auto` 固定拒绝 hard floor（禁自批）；`PolicyGate.check_tool` 返回 `inbox_item_id`；CoreFacade + `GET/POST /platform/approvals/unattended*`；`sys_tool_call` 透传 `AIPLAT_TOOL_ATTENDANCE`/trace；生成物不适用（平台横切治理） | 已合入 |
| Auto-Approve Reviewer | harness/infrastructure/gates/approval_reviewer.py | ✅ | OpenWorker P2：第二模型仅将非 hard-floor 的 ASK→ALLOW；fail-closed→unsure；不读 body/密钥；熔断后转人工；`AIPLAT_APPROVAL_REVIEWER=1` + `_auto_approve`；**任务语境**：exec/write/egress/external 无 `_user_goal` → `missing_task_context`（不调 LLM）；`sys_tool_call` 注入 trace/`AIPLAT_USER_GOAL`；`AIPLAT_REVIEWER_REQUIRE_TASK=0` 可关；生成物不适用（平台横切治理） | 已合入 |
| Session Write Provenance | harness/infrastructure/gates/session_write_provenance.py | ✅ | OpenWorker P3：本会话 `sys_file_write`/`edit`/`FileOperationsTool` 写入路径登记；后续 shell/code 执行该路径 → hard floor（防 agent 写后自跑）；`AIPLAT_APPROVALS_DISABLED` 不可解；CoreFacade `list_session_write_provenance`；生成物不适用（平台横切治理） | 已合入 |
| SkillsGuard (威胁扫描) | harness/infrastructure/gates/skills_guard.py | ✅ | 78威胁模式，skill注册前安全扫描，11类别全覆盖 | 已合入 |

---

## 八、可观测性

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| sandbox_fail_closed | `infra/exec/os_sandbox.py` | ✅ | 自动同步 | 已合入 |
| get_production_depth_report | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| check_production_depth | `core/diagnostics/checks/production_depth.py` | ✅ | 自动同步 | 已合入 |
| build_production_depth_report | `core/harness/observability/production_depth.py` | ✅ | 自动同步 | 已合入 |
| get_agent_event_ingress | `core/harness/infrastructure/agent_event_ingress.py` | ✅ | 自动同步 | 已合入 |
| mark_run_graph_done | `core/harness/observation/run_graph.py` | ✅ | 自动同步 | 已合入 |
| get_run_graph | `core/harness/observation/run_graph.py` | ✅ | 自动同步 | 已合入 |
| close_run_graph_node | `core/harness/observation/run_graph.py` | ✅ | 自动同步 | 已合入 |
| open_run_graph_node | `core/harness/observation/run_graph.py` | ✅ | 自动同步 | 已合入 |
| build_os_sandbox_cmd | `infra/exec/os_sandbox.py` | ✅ | 内部符号；A0-6 未升级（registry/auto_sync 登记 ≠ 产品宣称） | 已合入 |
| start_stdio_kernel | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| register_cc_hooks | `core/harness/infrastructure/hooks/cc_bridge.py` | ✅ | 自动同步 | 已合入 |
| CCHookBridge | `core/harness/infrastructure/hooks/cc_bridge.py` | ✅ | 自动同步 | 已合入 |
| AuditLog | `aiPlat-platform/governance/audit/logger.py` | ✅ | 自动同步 | 已合入 |
| MetricsAggregator | `harness/observability/metrics/__init__.py` | ✅ | 自动同步 | 已合入 |
| **StdioKernel（P0-a）** | `core/acp/stdio_server.py` + `core/api/core_facade.py` | ✅ | stdio JSON-RPC 持久内核：thread/start\|resume\|approve\|reject\|events 映射 PipelineSession + run_events；JSON-RPC 2.0 + 背压 -32001；入口 `python -m core.acp.stdio_server`（对标 Codex app-server） | 已合入 |
| **StdioKernelClient（P1）** | `aiplat-sdk/aiplat/stdio.py` | ✅ | SDK stdio 内核客户端：spawn 内核 + thread/start\|approve\|reject\|events + stream_events 流式监听；可注入 transport（对标 Codex SDK 程序化启停 Thread） | 已合入 |
| **aiplat exec CLI（P2）** | `aiplat-sdk/aiplat/exec.py` + pyproject `[project.scripts] aiplat` | ✅ | 单次执行入口（codex exec 对齐）：`aiplat exec "req"` 经 stdio 内核跑流水线（thread/start→轮询→JSON）；`--script` 零 LLM fail-closed 白名单（bash/sh/python3/python） | 已合入 |
| **exec_script / exec_pipeline** | `aiplat-sdk/aiplat/exec.py` | ✅ | SDK 导出的单次执行函数：script 零 LLM 执行 / 流水线经 StdioKernelClient 轮询（超时 best-effort cancel） | 已合入 |

| **OS 原生沙箱（P1）** | `infra/exec/os_sandbox.py`（harness shim）+ `core/harness/execution/sandbox.py` + production_depth `os_sandbox_tighten` | ✅ | bubblewrap/seatbelt 命令包装：只读系统 + 可写工作区 + 默认断网；**生产收紧**：`AIPLAT_PROFILE=production` 自动启用，不可用时 `SandboxRequiredError`（fail-closed）；开发默认 fail-open；紧急 `AIPLAT_SANDBOX_FAIL_OPEN=true`；生成物适用：已接线（Harness 横切执行） | 已合入 |
| ------ | ------ | :---: | ------ | ------ |
| trace_id / span_id | harness/observation/event_schema.py | ✅ | 每次 syscall 携带 | 已合入 |
| EventBus | harness/observation/event_bus.py | ✅ | 发布/订阅 syscall 事件 | 已合入 |
| PipelineTrace | harness/execution/pipeline_engine.py | ✅ | 每阶段 started/completed/skipped/failed | 已合入 |
| 决策溯源 | [概念] | ✅ | 引擎内 _last_action_reason — 设计模式；budget_exhausted 等非正常路径 | 待核实 |
| OtelBridge | harness/observation/otel_bridge.py | ✅ | AIPLAT_OTEL_ENABLED=true | 已合入 |
| Prometheus | infra/observability/ | ✅ | prometheus-fastapi-instrumentator | 已合入 |
| MetricsCollector | infra/observability/ | ✅ | 滑动窗口聚合器 | 已合入 |
| 执行审计 | [概念] | ✅ | execution_store.audit_log — 数据库概念；AIPLAT_EXECUTION_AUDIT=true | 待核实 |
| 健康检查 | health/` + `apps/evaluation/capability_health.py | ✅ | 能力健康+Symbol健康+Wiki健康 | 已合入 |
| Prometheus 10 指标 | harness/memory/metrics.py | ✅ | tool_truncated/semantic_renewed/rrf_latency/early_exit/cache_version 等 | 已合入 |
| 语义记忆后台清理 | harness/memory/manager.py:111 | ✅ | 每日定时软删除过期低频记忆，AIPLAT_MEMORY_CLEANUP_INTERVAL 可配 | 已合入 |
| TraceVisualizer | harness/execution/trace_visualizer.py | ✅ | 决策痕迹可视化: 犹豫检测/重复检测/异常预警→Spec调整建议 | 已合入 |
| Evaluation Summary Cron | harness/scheduler/cron.py | ✅ | 每周自动生成 FDE 运营周报（聚合 RAGDiagnosticsCollector + HallucinationTracker + FeedbackRadar）→ LLM NL 草稿 → 写入 _DIAG_CACHE["weekly_report"] | 已合入 |
| FDE 周报前端 | aiPlat-management/frontend/src/pages/Diagnostics/WeeklyReport.tsx | ✅ | 诊断中心新增"周报"卡片：NL 渲染 + 一键复制为客户简报 + FDE 批注修订 | 已合入 |
| FDE Dashboard | apps/workbench/api/workbench.py:fde-dashboard` + `UserWorkbench.tsx | ✅ | 4卡聚合(待决策/信号预警/执行异常/训练)+时间轴+Spec筛选联动 | 已合入 |
| TrendDetector (熵增预警) | harness/infrastructure/trend_detector.py | ✅ | 6桶滑动窗口+双缓冲+状态机(NORMAL/ALERTING/HIGH_ALERT/RESOLVED)+7天基线 | 已合入 |
| **Observability Contract** | `harness/observability/contract.py` + CoreFacade.get_observability_contract + diagnostics health | ✅ | 生产可观测契约：Prometheus + EventBus + run_graph + syscall_events；ELK 明确 out_of_contract | 已合入 |
| **AgentEventIngress** | `harness/infrastructure/agent_event_ingress.py` + server lifespan | ✅ | 外部事件唤醒 Agent：文件 inbox + 可选 Kafka/Redis → run_workspace_agent（AIPLAT_AGENT_EVENT_INGRESS） | 已合入 |
| **Stage Reflection** | `harness/execution/stage_reflection.py` → pipeline_engine._capture_stage_reflection | ✅ | Pipeline 阶段反思闭合：确定性 health/error/artifact → crystallize 自改进；可选 LLM（AIPLAT_STAGE_REFLECTION_LLM） | 已合入 |
| enrich_reflection_with_llm | `core/harness/execution/stage_reflection.py` | ✅ | 可选 LLM 增强阶段反思（AIPLAT_STAGE_REFLECTION_LLM） | 已合入 |
| **Production Exec/Sandbox Prefer Docker** | `core/harness/execution/exec_backend.py` + sandbox.create_sandbox | ✅ | PREFER_DOCKER 用 docker CLI 探针；生产默认 infra.exec | 已合入 |
| **resolve_vector_backend** | infra_bridge.resolve_vector_backend | ✅ | 向量后端解析：env → production 默认 milvus → faiss | 已合入 |
| **Production Depth Report** | `harness/observability/production_depth.py` + `diagnostics/checks/production_depth.py` + GET `/diagnostics/production-depth` + 前端 ProductionDepth | ✅ | 五处生产深度缺口聚合自检；一键诊断类别 production_depth；Doctor 摘要卡；ELK out_of_contract | 已合入 |

---

## 九、模型基础设施

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| ChatRequest.response_format | `aiPlat-infra/infra/llm/schemas.py` | ✅ | 自动同步 | 已合入 |
| LLMClient | `aiPlat-infra/infra/llm/base.py` | ✅ | 自动同步 | 已合入 |
| ModelTierRouter | `harness/routing/model_tier_router.py` | ✅ | 自动同步 | 已合入 |
| infra_bridge | harness/infrastructure/infra_bridge.py | ✅ | 自动同步 | 已合入 |
| base_model_adapter | harness/infrastructure/base_model_adapter.py | ✅ | 自动同步 | 已合入 |
| infra_audio_adapter | harness/infrastructure/infra_audio_adapter.py | ✅ | 自动同步 | 已合入 |

| feedback_translator | harness/infrastructure/feedback_translator.py | ✅ | 自动同步 | 已合入 |
| ------ | ------ | :---: | ------ | ------ |
| InfraLLMAdapter | harness/infrastructure/infra_llm_adapter.py | ✅ | Core 唯一 LLM 适配器 | 已合入 |
| LLM response_format 硬解码透传 | `LLMConfig.response_format` → `InfraLLMAdapter` → `ChatRequest` → `openai_compatible.create` | ✅ | Pipeline/`sys_llm_generate` 的 `json_schema`/`json_object` 下传到 OpenAI 兼容 provider（解码期硬约束）；未设则不传；Anthropic 路径暂不强制。生成物适用：**已接线**（平台横切 LLM） | 已合入 |
| Skill output_schema → response_format | `json_utils.build_llm_response_format` + `skills/registry` plain-LLM 路径 + Pipeline `llm_output_schema` | ✅ | 有 `output_schema` 的 prompt Skill 自动组 `json_schema`（legacy 键表包装）；`AIPLAT_LLM_RESPONSE_FORMAT=0` 可关；ReAct+tools 仍 prompt+parse。生成物适用：**已接线** | 已合入 |
| LLM JSON 容忍解析收敛 | `json_utils.parse_json`（`extract_json_safe` + 尾逗号/True·None/单引号值修复）← create_dialog / true_test / workspace auto-fill | ✅ | 确定性纠错无模型调用；去掉分散 bracket-fallback。生成物适用：**已接线**（平台横切） | 已合入 |
| InfraEmbeddingAdapter | harness/infrastructure/infra_embedding_adapter.py | ✅ | SentenceTransformer | 已合入 |
| InfraRerankerAdapter | harness/infrastructure/infra_reranker_adapter.py | ✅ | CrossEncoder | 已合入 |
| InfraAudioAdapter | apps/document/transcriber.py | ✅ | faster-whisper + openai-whisper | 已合入 |
| InfraOCRAdapter | harness/infrastructure/infra_ocr_adapter.py | ✅ | 统一OCR入口 (Tesseract/PaddleOCR, text/structured/pdf) | 已合入 |
| BaseCircuitBreaker | harness/infrastructure/circuit_breaker.py | ✅ | 统一熔断器基类 (closed/open/half_open) — LLM/Wiki/MCP 共用 | 已合入 |
| 模型解析集中化 | harness/utils/model_injection.py | ✅ | best_model_for_purpose → infra unified_pipeline；`peek_routing_purpose` ContextVar 供 sys_llm_generate 自动打 purpose；llm_profile 工作区深度合并（不浅替换 purpose_profiles） | 已合入 |
| 模型发现 | infra/management/model/manager.py + config_loader.py + paths.py | ✅ | 远程API(adapters 表，默认 `~/.aiplat/aiplat_executions.sqlite3`) + 本地(Ollama/LM Studio/vLLM)；与 CredentialPool 共用 `execution_db_path()` | 已合入 |
| 路径工具 | core/utils/paths.py | ✅ | 统一 AIPLAT_HOME 路径解析 + 子目录捷径 | 已合入 |
| 常量定义 | core/utils/constants.py | ✅ | 截断/token/超时/domain 公共常量 | 已合入 |
| HTTP错误工具 | core/api/http_errors.py | ✅ | HTTPException 标准化构造器 | 已合入 |
| 视频转写 | `apps/document/transcriber.py` + platform/kb/video.py | ✅ | ffmpeg→Whisper→OCR→embed | 已合入 |
| 模型路由 | harness/utils/model_injection.py | ✅ | model_router.py 已删除，create_selected_adapter 为唯一路径 | 已合入 |
| T1-T5 分层路由 | harness/routing/model_tier_router.py` + `config/infra/llm_profile.yaml | ✅ | complexity→tier→cheapest capable model, 5级可配置 | 已合入 |
| 复杂度感知选择 | infra/management/model/manager.py:select_by_purpose() | ✅ | routing_rules 过滤 + best_model_for_purpose(messages=) | 已合入 |
| 模型能力档案 | config/infra/llm_profile.yaml:model_capabilities | ✅ | per-model routing_rules/min_complexity/max_complexity | 已合入 |
| 会话模型覆盖 (/model) | harness/utils/model_injection.py` + `api/routers/adapters.py | ✅ | set_model_override + clear_model_override + POST /model-override | 已合入 |
| MoA 会话覆盖 (/moa) | aiPlat-core/core/api/routers/adapters.py | ✅ | set_moa_override + endpoint:/model-override/moa + is_moa_session + get_moa_preset | 已合入 |
| 模型层级仪表板 | api/routers/diagnostics.py` + `frontend ModelTierPanel | ✅ | GET /diagnostics/model-tier + T1-T5 可视面板 + 一键切换 | 已合入 |
| 控制画像状态端点 | api/routers/diagnostics.py | ✅ | get_profile_status + switch_profile + endpoint:/diagnostics/profile/status + endpoint:/diagnostics/profile/switch — 6D参数+预设列表+failure_domain + 会话级切换 | 已合入 |
| 控制画像前端面板 | aiPlat-management/frontend/src/components/model/ControlProfilePanel.tsx | ✅ | 6D参数网格+预设切换+failure_domain显示+侧边栏入口+诊断中心嵌入+工具箱卡片 | 已合入 |
| FingerprintCollector | apps/evaluation/model_fingerprint.py | ✅ | 8探针黑盒指纹采集：token分布/延迟曲线/拒答率/格式遵从 | 已合入 |
| ModelAudit | apps/evaluation/model_audit.py | ✅ | 模型身份报告生成 + 双模型指纹对比 + 已知签名匹配 | 已合入 |
| CredentialPool | infra/management/model/credential_pool.py | ✅ | Round-Robin + 黑名单冷却 + 多key轮换 | 已合入 |
| CredentialPool 热路径接线 | infra/llm/providers/openai_compatible.py | ✅ | 429/403/timeout 自动密钥轮换（chat+stream 全路径）；`status()` 脱敏池健康经 get_metrics 暴露；单key模式向后兼容 | 已合入 |
| Model Pricing (llm_profile) | config/infra/llm_profile.yaml | ✅ | deepseek-v4-pro真实定价(prompt$0.27+completion$1.10/1M)+context_window 131072 | 已合入 |
| 质量门本地优先选择 (v4) | infra/management/model/manager.py:_score_model() + _within_quality_band() | ✅ | 删除硬编码来源偏见(API+80/本地+40)，替换为质量门控：成功率±20pp + P95≤3x + 推理质量≤1级 → +20本地偏好；数据不足(<5次) → 保守选API；prefer_local覆盖(+120) | 已合入 |
| 模型Playground市场目录 | api/routers/compat.py:_list_models() + frontend ModelPlayground.tsx | ✅ | 21模型选择面板(9已安装+12市场目录)，市场模型点击弹出API Key配置框→临时接入→参与并发对比 | 已合入 |
| Syscall Token/Cost 归属 | harness/syscalls/llm.py + harness/context/engine.py | ✅ | syscall_events 表新增 model_name/input_tokens/output_tokens/cost 列；LLM调用时写入per-model token消耗与成本；观测仪表盘24h窗口聚合；2026-08-28 修复：syscall 事件 store 改用 runtime.execution_store（弃 get_tenant_store——平台 TenantStore 无 add_syscall_event，注入后每次 LLM 调用抛 AttributeError 致 chat 超时「发送失败」） | 已合入 |
| 观测仪表盘持久化数据源 | api/routers/diagnostics.py:get_observability_stats() | ✅ | 从 get_route_metrics()（内存计数器）切换为 syscall_events 表直接查询，服务器重启后数据不丢失 | 已合入 |
| 前端强制重排修复 | WorkflowCanvas/AnimatedAvatar/FloatingDigitalHuman/LLMReview | ✅ | getBoundingClientRect缓存/rAF可见性暂停/音频振幅20fps降频/进度条React state驱动 | 已合入 |
| 诊断 per-project 筛选 | api/routers/diagnostics.py + api/routers/traces_graphs.py + frontend ProjectSelector | ✅ | observability/stats(6条SQL过滤)、traces/runs(Python post-filter)、前端共享ProjectSelector组件+useProjectId hook+localStorage持久化 | 已合入 |
| AI应用工厂三Tab合并 | frontend aiPlat-management/frontend/src/pages/App/AIFactory.tsx | ✅ | 快速开始(原用户工作台)+对话式(原工作室)+高级配置(原应用工厂)三Tab统一入口；旧路由/studioworkbench自动重定向 | 已合入 |
| 自动诊断调度禁用 | core/gunicorn.conf.py + server.py | ✅ | AIPLAT_ENABLE_AUTO_DIAG=false 硬编码；_run_diag_impl()调用阻塞uvicorn event loop，后端诊断改为按需触发 | 已合入 |
| 配置漂移修复 | aiPlat-core/core/apps/evaluation/config_drift_detector.py | ✅ | 4项检查从'字段存在=漂移'改为真实验证：skills目录存在性/model可用性/phase枚举合法性/HITL事件记录；评分19→81 | 已合入 |
| 架构评分修复 | known_safe_cycles.txt | ✅ | 344原始环路→294白名单→50有效→补252条→0有效；评分47.7/D→87.7/B | 已合入 |

---

## 十、部署与运维

| 能力 | 位置 | 状态 | 说明 | 实施状态 |

| CronScheduler | `harness/scheduler/cron.py` | ✅ | 自动同步 | 已合入 |
| ------ | ------ | :---: | ------ | ------ |
| 一键启动/停止 | [概念] | ✅ | 6服务顺序启动，pyc清理，端口释放 | 已合入 |
| 开发环境 | scripts/dev.sh | ✅ | 5服务并行开发启动 | 已合入 |
| 架构守卫 | scripts/architecture_guard.sh | ✅ | 190规则零依赖扫描 + AST 未定义符号守卫（2026-08-19） | 已合入 |
| 守卫规则自检（黄金样本） | scripts/rule_golden_sample.py | ✅ | P0-C7：检测规则 pattern 的 \\ | 反模式 + re 编译错误，防 12 条语法 bug 重演；--verify 标记规则要求未达标项 | 已合入 |
| Phase 验收 | scripts/phase_check.sh | ✅ | caller_verify + wiring + 死代码 | 已合入 |
| Caller 验证 | scripts/caller_verify.sh | ✅ | 零调用者模块检测 | 已合入 |
| E2E 测试 | scripts/e2e_verify.sh | ✅ | 端到端验证 | 已合入 |
| 冒烟测试 | scripts/smoke_http_server.sh | ✅ | HTTP服务 + 文档入库 | 已合入 |
| 基准测试 | scripts/benchmark_all.sh | ✅ | CI模式：5指标全量+基线对比 | 已合入 |
| 模型预加载 | scripts/preload_models.sh | ✅ | 首次启动加速 | 已合入 |
| 灾备脚本 | scripts/ops/backup.sh` + `restore.sh` + `verify_restore.sh | ✅ | 全量备份/恢复/完整性验证，可选S3 | 已合入 |
| KB 数据迁移 | scripts/migrate_kb_to_instances.py | ✅ | 一次性工具：已有 KB 文档 → 本体实例 → Wiki 页面 | 已合入 |
| Gold Dataset 更新 | scripts/update_gold_dataset.py | ✅ | 从工具/Skill 提取 gold examples 并合并到种子数据集 | 已合入 |
| KB SDK 生成 | scripts/generate_kb_sdk.sh | ✅ | 从 OpenAPI spec 生成 Python/TypeScript SDK | 已合入 |
| Wiki E2E 测试 | scripts/e2e_wiki_test.sh | ✅ | Wiki 后端 API + 前端集成端到端测试 | 已合入 |
| 文档入库冒烟测试 | scripts/smoke_documents_ingest.sh | ✅ | 启动服务 → 入录 fixture → 轮询 job → 校验 elements | 已合入 |
| ProcessRegistry | harness/infrastructure/process_registry.py | ✅ | 进程生命周期管理 + 异步健康监控 + 优雅关闭 | 已合入 |
| **fde_project_freeze** | platform/apps/fde/api/fde.py | ✅ | POST /fde/project/freeze — 中止项目冻结归档（§7.4） | 已合入 |
| **security_preflight** | scripts/security_preflight.sh | ✅ | FDE 安全行前检查脚本（§1.4） | 已合入 |
| **email_notifier** | harness/infrastructure/email_notifier.py | ✅ | FDE 邮件通知器 — smtplib零依赖，TLS/认证，dev模式console降级 | 已合入 |
| **sanitize_logs** | scripts/sanitize_logs.sh | ✅ | FDE 日志脱敏脚本（§1.4） | 已合入 |
| DB Utils (SQLite连接池) | harness/infrastructure/db_utils.py | ✅ | 统一WAL+busy_timeout连接层，冷路径context manager + 热路径persistent conn | 已合入 |

---

## 十一、扩展与学习

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| get_channel_adapter | `aiPlat-app/channels/adapter.py` | ✅ | 自动同步 | 已合入 |
| ChannelAdapters | `aiPlat-app/channels/adapters/` | ✅ | 多渠道扩展: Discord/WeCom/Email/DingTalk/WhatsApp/Lark/Teams/Signal/Matrix/Mattermost/Line/QQ/Reddit/GitHub/SMS/GoogleChat/HomeAssistant/IRC/Ntfy (P1-A4 + 2026-08-23/24/25 广度延伸 7→22，对齐 Hermes 22 收官) | 已合入 |
| ChannelDispatcher | `aiPlat-app/channels/adapter.py` | ✅ | 统一调度 22 渠道 (3 内置 + 19 扩展) | 已合入 |
| LearnNudgeHook | `core/apps/learning/learn_nudge_hook.py` | ✅ | 会话内实时学习触发 (POST_OBSERVE, P1-A1) | 已合入 |
| SkillCurator | `core/apps/learning/skill_curator.py` | ✅ | 技能生命周期维护 active→stale→archived (P1-A2) | 已合入 |
| ModelTierPanel MoA card | `aiPlat-management/frontend/src/components/model/ModelTierPanel.tsx` | ✅ | 自动同步 | 已合入 |
| MoaResult | `harness/syscalls/moa_executor.py` | ✅ | 自动同步 | 已合入 |
| moa_executor.execute | `harness/syscalls/moa_executor.py` | ✅ | 自动同步 | 已合入 |
| DiscoveryListener | `harness/infrastructure/discovery_listener.py` | ✅ | 自动同步 | 已合入 |
| GoalProgressEvaluator | `harness/optimization/goal_progress_evaluator.py` | ✅ | 自动同步 | 已合入 |
| GoalDependencyGraph | `harness/optimization/goal_dependency_graph.py` | ✅ | 自动同步 | 已合入 |
| AbstractGoalDecomposer | `harness/optimization/abstract_goal_decomposer.py` | ✅ | 自动同步 | 已合入 |
| SharedKnowledgePool | `harness/memory/shared_pool.py` | ✅ | 自动同步 | 已合入 |
| StrategySearchEngine | `harness/optimization/search_engine.py` | ✅ | 自动同步 | 已合入 |
| ToolBootstrapEngine | `harness/optimization/tool_bootstrap.py` | ✅ | 自动同步 | 已合入 |
| GoalGenerator | `harness/optimization/goal_generator.py` | ✅ | 自动同步 | 已合入 |
| cmm_graduation | apps/learning/cmm_graduation.py | ✅ | 自动同步 | 已合入 |
| integration | harness/integration/ | ✅ | 自动同步 | 已合入 |
| toolsets | harness/tools/toolsets.py | ✅ | 自动同步 | 已合入 |
| deepseek | apps/finetune/providers/deepseek.py | ✅ | 自动同步 | 已合入 |
| skill_lint_scan | harness/maintenance/skill_lint_scan.py | ✅ | 自动同步 | 已合入 |
| model_feedback / record_model_quality | `harness/routing/model_feedback.py` | ✅ | 审计→盘上台账 + **QualityTracker.update(normalized)**（选模已读）；非 production_write；生成物适用：不适用 | 本批 |
| execution_context | harness/kernel/execution_context.py | ✅ | 自动同步 | 已合入 |
| wiki_context | harness/syscalls/wiki_context.py | ✅ | 自动同步 | 已合入 |
| trajectory_scorer | apps/finetune/trajectory_scorer.py | ✅ | 自动同步 | 已合入 |
| rl_trainer | apps/finetune/rl_trainer.py | ✅ | 自动同步 | 已合入 |
| value_calculator | core/apps/value/value_calculator.py | ✅ | 自动同步 | 已合入 |
| distillation | apps/finetune/distillation.py | ✅ | 自动同步 | 已合入 |
| full_training | apps/finetune/full_training.py | ✅ | 自动同步 | 已合入 |
| _json | apps/document/converters/_json.py | ✅ | 自动同步 | 已合入 |
| _eml | apps/document/converters/_eml.py | ✅ | 自动同步 | 已合入 |
| _csv | apps/document/converters/_csv.py | ✅ | 自动同步 | 已合入 |
| _markdown | apps/document/converters/_markdown.py | ✅ | 自动同步 | 已合入 |
| _html | apps/document/converters/_html.py | ✅ | 自动同步 | 已合入 |
| playbook | apps/learning/playbook.py | ✅ | 自动同步 | 已合入 |
| proposal_store | apps/learning/proposal_store.py | ✅ | 自动同步 | 已合入 |
| action_bridge | core/apps/agents/action_bridge.py | ✅ | 自动同步 | 已合入 |
| answer_generator | harness/generation/answer_generator.py | ✅ | 自动同步 | 已合入 |
| model_tier_router | harness/routing/model_tier_router.py | ✅ | 自动同步 | 已合入 |
| prompt_optimizer | harness/optimization/prompt_optimizer.py | ✅ | 自动同步 | 已合入 |
| strategy_tracker | harness/optimization/strategy_tracker.py | ✅ | 自动同步 | 已合入 |
| goal_generator | harness/optimization/goal_generator.py | ✅ | 自动同步 | 已合入 |
| search_engine | harness/optimization/search_engine.py | ✅ | 自动同步 | 已合入 |
| goal_executor | harness/optimization/goal_executor.py | ✅ | 自动同步 | 已合入 |
| tool_bootstrap | harness/optimization/tool_bootstrap.py | ✅ | 自动同步 | 已合入 |
| dynamic_orchestrator | harness/coordination/dynamic_orchestrator.py | ✅ | 自动同步 | 已合入 |
| swarm_broker | harness/coordination/swarm_broker.py | ✅ | 自动同步 | 已合入 |
| cost_tracker | harness/optimization/cost_tracker.py | ✅ | 自动同步 | 已合入 |
| integrator | apps/multimodal/integrator.py | ✅ | 自动同步 | 已合入 |
| kanban_engine | harness/coordination/kanban_engine.py | ✅ | 自动同步 | 已合入 |
| wake_agent | harness/monitoring/wake_agent.py | ✅ | 自动同步 | 已合入 |
| tool_evolution | harness/optimization/tool_evolution.py | ✅ | 自动同步 | 已合入 |
| voice_loop | apps/multimodal/voice_loop.py | ✅ | 自动同步 | 已合入 |
| sla_tracker | harness/security/sla_tracker.py | ✅ | 自动同步 | 已合入 |
| cron_loader | harness/scheduler/cron_loader.py | ✅ | 自动同步 | 已合入 |
| wake_scheduler | harness/scheduler/wake_scheduler.py | ✅ | 自动同步 | 已合入 |
| graph_consensus | harness/coordination/patterns/graph_consensus.py | ✅ | 自动同步 | 已合入 |
| rag_diagnosis | apps/evaluation/rag_diagnosis.py | ✅ | 自动同步 | 已合入 |
| rag_diagnostics_collector | apps/evaluation/rag_diagnostics_collector.py | ✅ | 自动同步 | 已合入 |
| recorder | harness/practice/recorder.py | ✅ | 自动同步 | 已合入 |
| graph_extract | harness/syscalls/graph_extract.py | ✅ | 自动同步 | 已合入 |
| async_utils | harness/utils/async_utils.py | ✅ | 自动同步 | 已合入 |
| trajectory_collector | `apps/digital_human/service/trajectory_collector.py` | ✅ | P1-2 闭环：轨迹→ShareGPT 数据集（export_sharegpt_dataset → ~/.aiplat/training） | 已合入 |
| research 文档新鲜度守卫 | `scripts/check_research_docs_freshness.py` | ✅ | Rule 6：状态标记矛盾检测 + 符号引用验证 + 最后验证时间戳对账（--ci 阻断） | 已合入 |
| 应用工厂页面感知 | `frontend/src/pages/App/Factory/index.tsx` | ✅ | P2-4 扩展：/app/factory 上报项目数/阶段/通过率/选中项目；失败与 HITL 计数 + `stuckHints`（列表为何卡样本，最多 3 条）→ 数字人可答「哪些项目卡住」 | 已合入 |
| voice_pipeline | `apps/digital_human/service/voice_pipeline.py` | ✅ | ASR→Agent→TTS 编排；优先 platform_consultant + 实况简报；`_polish_consultant_answer` 剥 CoT + 术语白话（含主本体/评估域→业务域）；降级 materials_chat 走 consultant_live_only 禁 RAG；页面数据感知 | 已合入 |
| platform_consultant | `aiPlat-core/core/workspace_seeds/agents/platform_consultant/AGENT.md` + `control_presets.yaml` + `/workspace/xiaozhu` | ✅ | 规范工作区顾问 Agent；required_skills=analyze_page/query_platform_knowledge/answer_verify；禁开放检索 Tool（空 whitelist → 空 tools 清单，取证看 Available skills） | 已合入 |
| consultant_live_only | `apps/agents/materials_chat.py` | ✅ | G5：`_consultant_agent` 时跳过 wiki/CRAG，仅靠注入简报 LLM 作答 | 已合入 |

| MaterialsChat delivery 门 | `apps/agents/materials_chat.py` `_is_delivery_mode` / `_delivery_gate_block` | ✅ | `mode=delivery\|task\|governed` 时高幻觉/低证据不得 `success=True`（须 HITL）；Q&A 模式不阻断；生成物适用：已接线（对话壳 vs 交付壳） | 已合入 |
| ------ | ------ | :---: | ------ | ------ |
| ExperienceVector | apps/learning/experience_vector.py | ✅ | PipelineTrace→Embedding→语义检索 | 已合入 |
| ToolDriftDetector | apps/learning/tool_drift_detector.py | ✅ | 4类漂移检测(struct/field/latency/error) + 重放校验自适应 | 已合入 |
| ImmuneMemory | harness/security/immune_memory.py | ✅ | 三级渐进拦截(>0.95拦截/>0.88防御前缀/<0.88放行) + 防御Skill自动生成 | 已合入 |
| SkillSimulator | apps/learning/skill_simulator.py | ✅ | Docker沙盒预检，pass≥80% | 已合入 |
| SFT AutoTrigger | apps/finetune/auto_trigger.py | ✅ | ≥100条+quality≥0.8→自动生成SFT数据集 | 已合入 |
| HITL 反馈记忆回路 | harness/infrastructure/approval/manager.py:428` + `harness/learning/**init**.py:150 | ✅ | 拒绝原因→ExperienceVectorCache→enrich_skill_draft 错题本检索 | 已合入 |
| SuccessGeneralizer | apps/learning/success_generalizer.py | ✅ | ≥85% hot skill → 参数抽象 → 跨运行验证 → GeneralizedRule | 已合入 |
| Feedback Loops | harness/feedback_loops/ | ✅ | local + prod + push 三通道 | 已合入 |
| ImplicitFeedback | services/implicit_feedback.py | ✅ | 复制/选中/追问/重复 行为信号 | 已合入 |
| inject_priority_hint_overlay / build_priority_overlay | `services/implicit_feedback.py` + `harness/syscalls/llm.py` | ✅ | 神经层：隐式反馈 EMA → ephemeral LLM overlay（样本门控；非 certified / 非 production_write）；生成物适用：不适用（横切提示） | 本批 |
| Meta-Agent | harness/meta/ | ✅ | 远瞻探索，默认关闭（设 `AIPLAT_META_AGENT_ENABLED=true` 激活） | 已合入 |
| ControlProfile 联合控制画像 | harness/meta/ | ✅ | 6维(D1-D6)联合控制：Context/Tools/Generation/Orchestration/Memory/Output，5张预设画像(Creative/Safety/Code/QuickLookup/Default) + task_hints + priority调权 + 语义插值 | 已合入 |
| ControlProfileInterpolator | harness/meta/control_profile.py | ✅ | top-k语义相似度软投票插值，防硬切换震荡 | 已合入 |
| OrchestrationSelector | harness/meta/orchestration_selector.py | ✅ | 按expected_tool_steps+has_branching自动选择编排模式(single/chain/tree/reflexion) | 已合入 |
| CacheAwareRouter | harness/meta/cache_aware_router.py | ✅ | D1/D2缓存键比对(cache_key_hash)，冻结敏感维度保provider-side prompt caching命中率 | 已合入 |
| FailureDomain 单维归因 | harness/meta/profile_registry.py | ✅ | D1-D6单维故障域标记，5个拦截点已接线(LLM CircuitBreaker/SchemaGate/Compression/PolicyGate/PipelineEngine) | 已合入 |
| Profile 会话切换 | harness/meta/profile_registry.py` + `harness/execution/loop/inference.py | ✅ | `/profile <name>` 命令 + `/profile_status` 查看，= 运行时切换控制画像，无需重启 | 已合入 |
| D3 自动升 tier | harness/syscalls/llm.py:LLMCircuitBreaker` + `profile_registry.py:auto_bump_model_tier | ✅ | D3故障→CircuitBreaker打开→自动升一级model_tier(T3→T4→T5)，防重复失败 | 已合入 |
| Gateway 推送桥 | harness/evo_compute/evolution_engine.py` + `harness/optimization/goal_executor.py` + `apps/evaluation/system_diagnostician.py | ✅ | 4条推送连线: FeedbackRadar高/严重→gateway + GoalExecutor完成→gateway + SystemHealer修复→gateway + ToolDrift漂移→gateway | 已合入 |
| 定时自愈循环 | server.py:_auto_heal_loop | ✅ | 后台定时(默认3600s)运行 SystemDiagnostician+SystemHealer，自动检测+修复 | 已合入 |
| RAG 主动推荐 | aiPlat-core/core/apps/agents/materials_chat.py:_get_related_recommendations | ✅ | RAG回答末尾附带GraphIndex邻居实体推荐，支持 /profile_status 查看 | 已合入 |
| WakeScheduler 默认开启 | aiPlat-core/core/harness/scheduler/wake_scheduler.py | ✅ | 默认从false改为true + wake完成后gateway推送 | 已合入 |
| Cells JSON 全链路 | aiPlat-core/core/harness/knowledge/sqlite_retriever.py` + `retrieval_crag.py` + `retrieval.py` + `kb/db.py | ✅ | 表格cells从SQLite→CRAG→LLM上下文全链路保留，表格优先级1.2x boost | 已合入 |
| Year/Quarter 时间过滤 | harness/knowledge/db.py` + `learning/types.py` + `apps/agents/materials_chat.py | ✅ | kb_elements新增year/quarter列 + RunContext.time_range + 用户问题时间解析(相对时间绝对化) | 已合入 |
| EntityResolver 同义词 | aiPlat-core/core/harness/ontology_engine/entity_resolver.py | ✅ | _load_synonym_map从YAML+synonyms.yaml加载 +_score_pair_synonym第零层 + alias_index扩展 | 已合入 |
| GraphNode aliases | aiPlat-core/core/harness/ontology_engine/graph_index.py | ✅ | GraphNode新增aliases字段 + find_by_name三级匹配(精确→别名→子串) + _class_synonyms自动填充 | 已合入 |
| ContextBus 层数截断 | aiPlat-core/core/harness/knowledge/context_bus.py | ✅ | assemble_field_assessment按profile.context_layers动态截断(1-10层)，_layer_count超限return | 已合入 |
| Arena 评估竞技场 | core/apps/eval/arena/ | ✅ | N-Agent竞选择优→Arena评分→胜出合并 + DarwinArena 进化选择 | 已合入 |
| Canary 灰度部署 | harness/canary/ | ✅ | Canary/A-B/Shadow/Auto-Rollback 四种灰度模式 + 自动回滚 | 已合入 |
| FeedbackLoops 反馈闭环 | harness/feedback_loops/ | ✅ | local + prod + push 三通道反馈收集 + drain wired | 已合入 |
| Health 健康检查 | harness/health/ | ✅ | 子系统健康状态聚合 + Capability Health + Symbol Health | 已合入 |
| aiPlat Control Plane v0 | `harness/meta/control_plane.py` + `GET /api/core/healthz`（`CoreFacade.aiplat_healthz_payload`）；契约 `docs/products/five-products/modules/aiplat/contracts/` | ✅ | 宿主 `aiplat.control.v0` + A1 healthz（`product_id=aiplat`）；`/health` 仍为仪表盘 legacy；生成物适用：不适用（平台横切宿主探针） | 已合入 |
| aiPlat Central D1 Thin | `packages/aiplat-central`（`d1_install/upgrade/rollback/backup/smoke` + healthz schema） | ✅ | Central 宿主 Thin 安装布局 + `/api/core/healthz` smoke；无 PG/HA；生成物适用：不适用（平台宿主打包） | 已合入 |
| aiPlat Central D2 compat | `packages/aiplat-central/compat/matrix.yaml` + `scripts/d2_compat_check.sh` | ✅ | Central/Pi/Ontology/Eval/FDE-PREP 兼容矩阵；生成物适用：不适用（平台宿主打包） | 已合入 |
| aiPlat Central D2+ security | `packages/aiplat-central/security/baseline.yaml` + `scripts/d2_security_check.sh` | ✅ | 宿主安全基线（token middleware / admin MFA / Pi enterprise-off / FDE draft gate）；生成物适用：不适用 | 已合入 |
| Five-capability A2 versioning | `reports/five-products/versions.yaml` + `VERSIONING.md` + `packages/aiplat-central/scripts/a2_version_check.sh` | ✅ | 五包 semver SSOT（0.1.0）对齐 package.json / module.yaml / compat min；生成物适用：不适用（交付版本门禁） | 已合入 |
| resolve_capability_version | `harness/meta/capability_version.py` + CoreFacade healthz payloads | ✅ | healthz `version` 读 SSOT；`/api/core/{ontology,eval,fde}/healthz`；生成物适用：不适用 | 已合入 |
| five_products_gate | `scripts/five_products_gate.sh` | ✅ | 本地一键：A2 + compat + security + 契约 + adapter + ontology/eval/fde smoke + A3 prep + PG/HA rehearsal/prep；生成物适用：不适用 | 已合入 |
| FDE Field D1 | `packages/aiplat-fde` + `ADR-FDE-FIELD-DEPLOY` **Accepted**；`production_field=true` | ✅ | Field 安装/备份/回滚；N-1/驻留文档；生成物适用：不适用（现场交付打包） | 已合入 |
| Central PG/HA ADR | `ADR-CONTROL-PLANE-PG-HA` **Accepted（有条件）** + `docs/pg_ha/*` | ✅ | 批准产品化路径；切流硬门 checklist 未绿前禁止生产默认切库；生成物适用：不适用 | 已合入 |
| pg_ha_prep_check | `packages/aiplat-central/scripts/pg_ha_prep_check.sh` + `chart/` skeleton | ✅ | 自动验 #5 契约耦合 / #6 Chart / #1 MFA 单测；发现本地 rehearsal 工件标 🟨；永不擅自 cutover_authorized；生成物适用：不适用 | 已合入 |
| pg_ha_local_rehearsal | `packages/aiplat-central/scripts/pg_ha_local_rehearsal.sh` | ✅ | SQLite #3/#7→🟨；可选 DSN 或 docker ephemeral PG schema #2→🟨；切流恒 false；生成物适用：不适用 | 已合入 |
| pg_ha_ha_failover_rehearsal | `packages/aiplat-central/scripts/pg_ha_ha_failover_rehearsal.sh` | ✅ | docker ephemeral 主备逻辑 dump failover/failback；#4→🟨；无 VIP/流复制；切流恒 false；生成物适用：不适用 | 已合入 |
| pg_ha_cutover_authorize | `packages/aiplat-central/scripts/pg_ha_cutover_authorize.sh` | ✅ | status/authorize；checklist 未全 ✅ 则 REFUSE；🟨≠授权；生成物适用：不适用 | 已合入 |
| ontology_a3_split_authorize | `packages/aiplat-ontology/scripts/a3_split_authorize.sh` | ✅ | status/authorize；SPLIT 未全 ✅ 则 REFUSE；生成物适用：不适用 | 已合入 |
| evaluation_a3_split_authorize | `packages/aiplat-evaluation/scripts/a3_split_authorize.sh` | ✅ | status/authorize；SPLIT 未全 ✅ 则 REFUSE；生成物适用：不适用 | 已合入 |
| pg_ha_record_live_drill | `packages/aiplat-central/scripts/pg_ha_record_live_drill.sh` + `LIVE_DRILL_EVIDENCE.md` | ✅ | 生产 live 证据落盘；不改 checklist、不授权 cutover；生成物适用：不适用 | 已合入 |
| ontology_a3_record_live_drill | `packages/aiplat-ontology/scripts/a3_record_live_drill.sh` | ✅ | Ontology live 证据落盘；不授权拆分；生成物适用：不适用 | 已合入 |
| evaluation_a3_record_live_drill | `packages/aiplat-evaluation/scripts/a3_record_live_drill.sh` | ✅ | Evaluation live 证据落盘；不授权拆分；生成物适用：不适用 | 已合入 |
| five_products_engineering_closeout | `reports/products/five-products/program/ENGINEERING_CLOSEOUT.md` | ✅ | 工程收口声明 + 运维 backlog；生成物适用：不适用 | 已合入 |
| five_products_ops_live_runbook | `reports/products/five-products/program/OPS_LIVE_RUNBOOK.md` + `scripts/ops_live_status.sh` | ✅ | 四轨 live 总册 + 只读 authorize 聚合；不授权切流/拆分/D3；生成物适用：不适用 | 已合入 |
| five_products_live_evidence_gate | `scripts/lib/aiplat_live_evidence.py` + 四轨 `*_authorize.sh` | ✅ | authorize 双硬门：checklist 全 ✅ + 最新 live-*.json `production_signed=true`；缺则 REFUSE；生成物适用：不适用 | 已合入 |
| five_products_live_evidence_gate_test | `scripts/test_live_evidence_authorize_gate.sh` | ✅ | 临时目录回归：未签 live REFUSE / 已签可 AUTHORIZE；不改动包内硬门；生成物适用：不适用 | 已合入 |
| five_products_ops_live_scaffold | `scripts/ops_live_scaffold.sh` + `OPS_HANDOFF.md` | ✅ | 四轨未签 live 脚手架 + 运维交接卡；永不 production_signed/authorize；生成物适用：不适用 | 已合入 |
| five_products_ops_live_sign | `scripts/ops_live_sign.sh` + `scripts/lib/aiplat_live_sign.py` | ✅ | items 齐且非 scaffold env 才可签 production_signed；不改 checklist/authorize；生成物适用：不适用 | 已合入 |
| five_products_ops_pgha_live_kickoff | `scripts/ops_pgha_live_kickoff.sh` + `ops/PGHA_LIVE_RUNLOG.md` | ✅ | PG/HA live 开票；缺 DSN/OIDC 写 blockers exit 2；不授权；生成物适用：不适用 | 已合入 |
| five_products_local_defer | `reports/products/five-products/ops/LOCAL_DEFER.md` | ✅ | 四轨暂用本机：local 🟨；切流/拆分/D3 硬门 false；生成物适用：不适用 | 已合入 |
| pi_d2_admin_check | `packages/aiplat-pi-runtime/scripts/d2_admin_check.sh` + `security/baseline.yaml` + `docs/D2_ADMIN.md` | ✅ | Pi Edge D2 admin/security；enterprise 默认 0；生成物适用：不适用 | 已合入 |
| Pi D3 ADR | `ADR-PI-D3` **Accepted（有条件）**；草案对照 `ADR-DRAFT-pi-d3` | ✅ | 批准 Edge 深度运维/SOC 路径；`d3_production_authorized` 未绿前禁止生产宣称；生成物适用：不适用 | 已合入 |
| pi_d3_prep_check | `packages/aiplat-pi-runtime/scripts/d3_prep_check.sh` + `docs/d3/` | ✅ | D3 硬门自动项；永不擅自 d3_production_authorized；生成物适用：不适用 | 已合入 |
| pi_d3_local_rehearsal | `packages/aiplat-pi-runtime/scripts/d3_local_rehearsal.sh` | ✅ | Bundle checksum/回滚本地演练；#3/#4/#6→🟨；生成物适用：不适用 | 已合入 |
| pi_d3_authorize | `packages/aiplat-pi-runtime/scripts/d3_authorize.sh` | ✅ | status/authorize；未全 ✅ 则 REFUSE；生成物适用：不适用 | 已合入 |
| pi_d3_soc_local_rehearsal | `packages/aiplat-pi-runtime/scripts/d3_soc_local_rehearsal.sh` | ✅ | enterprise off 丢弃 / on→本地 file sink；#5→🟨；无外联；生成物适用：不适用 | 已合入 |
| pi_d3_record_live_drill | `packages/aiplat-pi-runtime/scripts/d3_record_live_drill.sh` + `LIVE_DRILL_EVIDENCE.md` | ✅ | 生产 live 证据落盘；不授权 d3_production；生成物适用：不适用 | 已合入 |
| Ontology A3 ADR | `ADR-ONTOLOGY-A3` **Accepted（有条件）**；草案对照 `ADR-DRAFT-ontology-a3` | ✅ | 批准图服务独立路径；`process_split_authorized` 未绿前禁止拆分；生成物适用：不适用 | 已合入 |
| Evaluation A3 ADR | `ADR-EVALUATION-A3` **Accepted（有条件）**；草案对照 `ADR-DRAFT-evaluation-a3` | ✅ | 批准评测服务独立路径；`process_split_authorized` 未绿前禁止拆分；生成物适用：不适用 | 已合入 |
| ontology_a3_prep_check | `packages/aiplat-ontology/scripts/a3_prep_check.sh` + `chart/` + `docs/a3/` | ✅ | Chart/契约/零 harness.knowledge 直导；发现 local rehearsal 标 🟨；`process_split_authorized` 恒 false；生成物适用：不适用 | 已合入 |
| evaluation_a3_prep_check | `packages/aiplat-evaluation/scripts/a3_prep_check.sh` + `chart/` + `docs/a3/` | ✅ | Chart/protocol/零 harness 直导；发现 local rehearsal 标 🟨；`process_split_authorized` 恒 false；生成物适用：不适用 | 已合入 |
| ontology_a3_local_rehearsal | `packages/aiplat-ontology/scripts/a3_local_rehearsal.sh` | ✅ | 文件树双写+回滚指针演练；checklist #3/#5→🟨；拆分恒 false；生成物适用：不适用 | 已合入 |
| evaluation_a3_local_rehearsal | `packages/aiplat-evaluation/scripts/a3_local_rehearsal.sh` | ✅ | SQLite 备份/回滚指针演练；checklist #4→🟨；拆分恒 false；生成物适用：不适用 | 已合入 |
| evaluation_phase4_repair_loop_prep | `packages/aiplat-evaluation/scripts/phase4_repair_loop_prep.py` + `docs/a3/PHASE4_PREP.md` | ✅ | Phase4 修复闭环预备闸门；`closed_loop_claim` 恒 false；生成物适用：不适用 | 本批 |
| evaluation_phase4_disposition_ledger | `packages/aiplat-evaluation/scripts/phase4_disposition_ledger.py` + `docs/a3/config/phase4_routing.v0.json` | ✅ | taxonomy→处置单+指纹 stub+人工 `--close`；≠自动闭环/Chart；生成物适用：不适用 | 本批 |
| evaluation_phase3_b_cycle1_owner_signoff | `packages/aiplat-evaluation/scripts/phase3_b_cycle1_owner_signoff.py` | ✅ | AUTHORIZE b_cycle1_owner_signoff；≠ coverage complete/Chart；生成物适用：不适用 | 本批 |
| evaluation_phase3_phase4_maintenance_status | `packages/aiplat-evaluation/scripts/phase3_phase4_maintenance_status.py` + `docs/a3/PHASE3_PHASE4_MAINTENANCE.md` | ✅ | G2b sha 漂移/Cycle1 due 抽样状态；≠ host/Chart；生成物适用：不适用 | 本批 |
| Observation 观测总线 | harness/observation/ | ✅ | EventBus 发布/订阅 + PipelineTrace 每阶段跟踪 | 已合入 |
| Smoke 全链路冒烟 | harness/smoke/ | ✅ | 生产级全链路冒烟测试 + 自动清理 | 已合入 |
| A2A 协议 | apps/a2a/ | ✅ | Agent Card + Task Send/Get/Stream/Cancel/Artifacts 全实现 | 已合入 |
| fetch_realtime_context | core/apps/agents/realtime_context.py | ✅ | DataSource→RunContext 桥接（materials_chat）；多后端见 ontology_engine.data_source | 已合入 |
| On-Error Reflector | harness/infrastructure/hooks/on_error_reflector.py | ✅ | 连续2次tool error→LLM反思（事后） | 已合入 |
| DevilAdvocate 前置预判 | harness/infrastructure/hooks/devil_advocate.py | ✅ | PRE_ACT Hook：执行前模拟失败场景，高风险工具注入警告（事前） | 已合入 |
| 自迭代闭环 | [概念] | ✅ | 自迭代闭环 — 设计蓝图 |
| Skill 质量离线基准 | tests/eval/test_skill_quality.py` + `gold_skill_quality.json | ✅ | 10任务×5领域×3条件 (No/Cured/Auto)，对标 SkillsBench | 已合入 |
| CMM 观察层 | harness/memory/pattern_accumulator.py | ✅ | 工具序列指纹 + 跨会话累积 + 频次≥3触发 | 已合入 |
| MetaClaw 双轨综合 | harness/memory/pattern_accumulator.py:compare_success_failure() | ✅ | 成功+失败轨迹比较 + 提取路径差异 | 已合入 |
| 集体进化引擎 | apps/learning/skill_evolver.py | ✅ | 跨租户模式扫描 + 匿名化 + tenant_threshold≥2 | 已合入 |
| Agent SDK | aiplat-sdk/ | ✅ | L1/L2/L3 三级可用，`pip install aiplat-sdk` 可安装，待IDE集成 | 已合入 |
| VS Code 插件 | aiplat-vscode/ | ✅ | SSE 流式聊天 + 代码选择发送 + Apply fix + 隐式反馈，可打包 .vsix | 已合入 |
| SpecLifecycle | core/apps/workbench/spec_lifecycle.py | ✅ | Spec 版本状态机: DRAFT→PENDING→EXECUTING→REVIEW→STABLE→ARCHIVED | 已合入 |
| FeedbackRadar | apps/learning/feedback_radar.py | ✅ | 5种用户信号检测→Spec调整建议 (boundary/direction/overload/drift/cold) | 已合入 |
| InlineSelfCorrect | harness/execution/loop/_facade.py | ✅ | 内联自纠错: PostObserve→reflection-critic→reflection-improve, 1次/步；**Skill error / lone_api Observation 跳过**（避免嵌套 LLM 楔死 step_2） | 已合入 |
| ArchitectureLoneApiRetry | apps/skills/registry.py `_GenericSkill.execute` | ✅ | architecture 产出单端点时 **Skill 内 1 次强约束重试**（`AIPLAT_ARCHITECTURE_LONE_API_RETRY` 默认开），免绕整轮 ReAct；仍失败才 `Skill error:` 回 Agent | 已合入 · 生成物不适用（引擎横切） |
| MCPToolLazyLoad | apps/mcp/client.py | ✅ | MCP工具延迟加载: 启动仅加载名称, Schema首次调用时按需获取, AIPLAT_MCP_LAZY_LOAD控制 | 已合入 |
| PromptCaching | harness/syscalls/llm.py | ✅ | Prompt Caching: stable消息cache_control注入 + SHA256跨会话持久化(~/.aiplat/cache/), AIPLAT_PROMPT_CACHE_ENABLED控制 | 已合入 |
| ThreeLayerPermissions | gates/policy_gate.py:_match_tool_rule | ✅ | 三层权限(deny>ask>allow)+参数级fnmatch匹配 | 已合入 |
| SubagentIsolation | apps/agents/subagent/coordinator.py:isolate_context | ✅ | 子代理上下文隔离: 仅传摘要+只读模式, 默认开启 | 已合入 |
| 子代理浓缩回传纪律 | `harness/execution/subagent_discipline.py` + Coordinator/MultiAgent/DelegateManager + production_depth | ✅ | 生产强制 `isolate_context`（`AIPLAT_SUBAGENT_FORCE_ISOLATE=auto`）；回传硬信封 `condense_return`（协议过滤 + `AIPLAT_SUBAGENT_MAX_RETURN_CHARS`）；防长中间态/工具链污染主循环与 prompt cache；生成物适用：已接线（Harness 横切） | 已合入 |
| FileBasedMemory | harness/memory/file_store.py | ✅ | 文件记忆: Markdown双写(MEMORY.md+日期文件)+SQLite索引, 人类可验证 | 已合入 |
| AutoMemory | harness/memory/file_store.py:auto_save_learning` + `harness/memory/manager.py:save_interaction | ✅ | 自动记忆: 纠正≥2次/10轮交互自动保存到文件, AIPLAT_AUTO_LEARNING_ENABLED控制 | 已合入 |
| PluginSlot | apps/plugins/manager.py | ✅ | 插件Slot: 同类别单一活跃, 旧插件状态归档 | 已合入 |
| StageSandbox (子进程) | harness/execution/sandbox.py:StageSandbox | ✅ | 进程级沙箱: 资源限制(cpu/memory/processes)+凭证隔离+超时控制 | 已合入 |
| DockerSandbox (容器) | harness/execution/sandbox.py:DockerSandbox | ✅ | 容器级沙箱: Docker隔离(--network none)+fallback到子进程, sandbox_mode='docker' | 已合入 |
| 五维 ROI 计算 | core/apps/value/value_calculator.py:compute_monthly() | ✅ | 效率/质量/安全/创新/体验五维价值计量, 月度聚合 | 已合入 |
| 三受众翻译 | core/apps/value/value_calculator.py:translate_for() | ✅ | CEO(战略+目标)/CFO(成本+ROI)/PM(准确度+满意度) 三视角自动翻译 | 已合入 |
| BusinessGoalTracker | core/apps/value/value_calculator.py | ✅ | 目标设定→进度追踪→偏离预警, on_track/at_risk/behind 实时状态 | 已合入 |
| GoalAwareRouter | harness/execution/dynamic_router.py:GoalAwareRouter | ✅ | 业务目标感知调度: Speed(提速)/Quality(反思)/Safety(HITL) 策略自动切换 | 已合入 |
| KPIAgent 监控 | apps/agents/kpi_agent.py | ✅ | 自动追踪 KPI → 偏离预警 → strategy_suggest, EvolutionEngine Step12 触发 | 已合入 |
| Value Center API | ⚠️ deprecated aiPlat-platform/apps/value/api/value.py` + `core/schemas_value.py | ✅ | CRUD endpoints: `/all/goals`, `/all/goals/{id}`, `/all/goals/{id}/trend`, `/all/strategy`; Schemas: `GoalCreateRequest`, `GoalUpdateRequest`, `GoalSourceConfigRequest` | 已合入 |
 `core/api/routers/value.py` | ✅ | `get_all_goals`, `create_goal_all`, `update_goal_all`, `delete_goal_all`, `create_business_goal`, `get_goal_trend_all`, `get_strategy_all` + 4 REST endpoints (`/all/goals`, `/all/strategy`, `/all/goals/{id}`, `/all/goals/{id}/trend`) | 已合入 |
| Proposal 工作流 | apps/learning/proposal_store.py | ✅ | draft→pending_approval→approved→merged/rejected + branch/merge语义 (Palantir AIP对齐) | 已合入 |
| FDEBuilderOrchestrator | aiPlat-core/core/apps/fde/service/_archive/builder.py | ⚠️ | **已归档（Phase 0 D1）**：零生产 caller；交付走 factory Pipeline。路径在 `_archive/`，勿当作可用编排入口 | 已归档 |
| Agent 可发现性 | aiPlat-core/core/api/routers/wiki.py:/ontology/{domain}/discover | ✅ | Agent动态查询 ObjectTypes/Links/Actions/Interfaces，自主发现操作能力 | 已合入 |

---

## 十二、Gate 系统

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| coding_closed_loop_runtime_gaps | `core/harness/team/factory_seeds.py` | ✅ | 自动同步 | 已合入 |
| sync_coding_closed_loop_team_seeds | `core/harness/team/factory_seeds.py` | ✅ | 自动同步 | 已合入 |
| parse_app_page_payload | `core/harness/execution/app_page_skill_inject.py` | ✅ | 自动同步 | 已合入 |
| skill_routing_context_block | `core/harness/execution/app_page_skill_inject.py` | ✅ | 自动同步 | 已合入 |
| extract_ui_bindings | `core/harness/execution/app_page_skill_inject.py` | ✅ | 自动同步 | 已合入 |
| extract_skill_routing | `core/harness/execution/app_page_skill_inject.py` | ✅ | 自动同步 | 已合入 |
| infer_emotion_from_energy | `core/apps/multimodal/media_ops.py` | ✅ | 自动同步 | 已合入 |
| transcribe_speech_asr | `core/apps/multimodal/media_ops.py` | ✅ | 自动同步 | 已合入 |
| detect_speech_language | `core/apps/multimodal/media_ops.py` | ✅ | 自动同步 | 已合入 |
| enrich_keyframes_with_captions | `core/apps/multimodal/media_ops.py` | ✅ | 自动同步 | 已合入 |
| describe_frame_image | `core/apps/multimodal/media_ops.py` | ✅ | 自动同步 | 已合入 |
| merge_vad_segments | `core/apps/multimodal/media_ops.py` | ✅ | 自动同步 | 已合入 |
| pad_keyframes_for_density | `core/apps/multimodal/media_ops.py` | ✅ | 自动同步 | 已合入 |
| infer_duration_hint | `core/apps/multimodal/media_ops.py` | ✅ | 自动同步 | 已合入 |
| coerce_media_invoke_params | `core/apps/multimodal/media_ops.py` | ✅ | 自动同步 | 已合入 |
| suggest_platform_media_skill | `core/apps/multimodal/media_skill_handlers.py` | ✅ | 自动同步 | 已合入 |
| resolve_media_handler_name | `core/apps/multimodal/media_skill_handlers.py` | ✅ | 自动同步 | 已合入 |
| is_prompt_only_skill_name | `core/apps/multimodal/media_skill_handlers.py` | ✅ | 自动同步 | 已合入 |
| resolve_platform_media_skill | `core/apps/multimodal/media_skill_handlers.py` | ✅ | 自动同步 | 已合入 |
| list_platform_media_skill_names | `core/apps/multimodal/media_skill_handlers.py` | ✅ | 自动同步 | 已合入 |
| HANDLERS | `core/apps/multimodal/media_skill_handlers.py` | ✅ | 自动同步 | 已合入 |
| execute_media_skill | `core/apps/multimodal/media_skill_handlers.py` | ✅ | 自动同步 | 已合入 |
| evaluate_result_asserts | `core/harness/execution/true_test_runtime.py` | ✅ | 自动同步 | 已合入 |
| enrich_media_invoke_from_asserts | `core/harness/execution/true_test_runtime.py` | ✅ | 自动同步 | 已合入 |
| classify_execution | `core/harness/execution/true_test_runtime.py` | ✅ | 自动同步 | 已合入 |
| check_file_rules | `core/harness/execution/true_test_runtime.py` | ✅ | 自动同步 | 已合入 |
| is_blocked_url | `core/harness/execution/true_test_runtime.py` | ✅ | 自动同步 | 已合入 |
| run_platform_check | `core/harness/execution/true_test_runtime.py` | ✅ | 自动同步 | 已合入 |
| run_true_test_case | `core/harness/execution/true_test_runtime.py` | ✅ | 自动同步 | 已合入 |
| find_structured_requirements | `core/harness/execution/factory_artifact_sanitize.py` | ✅ | 自动同步 | 已合入 |
| collect_upstream_blobs | `core/harness/execution/factory_artifact_sanitize.py` | ✅ | 自动同步 | 已合入 |
| extract_real_http_routes | `core/harness/execution/factory_artifact_sanitize.py` | ✅ | 自动同步 | 已合入 |
| resolve_architecture_mode | `core/harness/execution/factory_artifact_sanitize.py` | ✅ | 自动同步 | 已合入 |
| pick_routing_blob | `core/harness/execution/factory_artifact_sanitize.py` | ✅ | 自动同步 | 已合入 |
| compare_bloat | `core/harness/execution/factory_bloat_metrics.py` | ✅ | 自动同步 | 已合入 |
| write_bloat_metrics | `core/harness/execution/factory_bloat_metrics.py` | ✅ | 自动同步 | 已合入 |
| resolve_coding_intensity | `core/harness/utils/coding_intensity.py` | ✅ | 自动同步 | 已合入 |
| build_coding_policy_block | `core/harness/utils/coding_intensity.py` | ✅ | 自动同步 | 已合入 |
| normalize_coding_intensity | `core/harness/utils/coding_intensity.py` | ✅ | 自动同步 | 已合入 |
| infer_followups | `core/harness/utils/output_style.py` | ✅ | 自动同步 | 已合入 |
| estimate_reply_tokens | `core/harness/utils/output_style.py` | ✅ | 自动同步 | 已合入 |
| record_digest_view | `core/harness/team/digest.py` | ✅ | 自动同步 | 已合入 |
| build_team_digest | `core/harness/team/digest.py` | ✅ | 自动同步 | 已合入 |
| apply_stage_skill_subscription | `core/harness/utils/team_skill_subscription.py` | ✅ | 自动同步 | 已合入 |
| filter_skills_by_subscription | `core/harness/utils/team_skill_subscription.py` | ✅ | 自动同步 | 已合入 |
| list_local_learnings | `core/harness/team/friction.py` | ✅ | 自动同步 | 已合入 |
| confirm_friction_share | `core/harness/team/friction.py` | ✅ | 自动同步 | 已合入 |
| note_regenerate | `core/harness/team/friction.py` | ✅ | 自动同步 | 已合入 |
| record_friction_event | `core/harness/team/friction.py` | ✅ | 自动同步 | 已合入 |
| resolve_culture_enabled | `core/harness/utils/team_culture.py` | ✅ | 自动同步 | 已合入 |
| inject_team_culture | `core/harness/utils/team_culture.py` | ✅ | 自动同步 | 已合入 |
| compose_prose_overlays | `core/harness/utils/team_culture.py` | ✅ | 自动同步 | 已合入 |
| build_culture_overlay | `core/harness/utils/team_culture.py` | ✅ | 自动同步 | 已合入 |
| resolve_writing_profile | `core/harness/utils/writing_profile.py` | ✅ | 简洁交接文风 profile（STE 精神，非全量词表） | 已合入 |
| build_writing_overlay | `core/harness/utils/writing_profile.py` | ✅ | 工厂对话 ephemeral overlay；序 hard→Culture→style→writing | 已合入 |
| apply_concise_prose | `core/harness/utils/writing_profile.py` | ✅ | 确定性精简；保护代码符号/报错原文 | 已合入 |
| apply_error_message | `core/harness/utils/writing_profile.py` | ✅ | 运维/算子错误文案；pipeline_engine 接线 | 已合入 |
| apply_handoff_fields | `core/harness/utils/writing_profile.py` | ✅ | handoff summary/verify/next；不改 artifact_ref | 已合入 |
| apply_project_writing_meta | `core/harness/utils/writing_profile.py` | ✅ | 项目 metadata 持久化 writing_profile | 已合入 |
| build_run_structure_diagram | `core/harness/execution/run_structure_diagram.py` | ✅ | 确定性 stage Mermaid（tool_result；无 LLM 编节点） | 已合入 |
| write_structure_diagram | `core/harness/execution/run_structure_diagram.py` | ✅ | run 结束写入 state[_structure_diagram] | 已合入 |
| stages_to_mermaid | `core/harness/execution/run_structure_diagram.py` | ✅ | depends_on + artifact 边 → flowchart | 已合入 |
| build_run_evidence_page | `core/harness/execution/run_evidence_page.py` | ✅ | 模板+JSON 可丢弃证据页（TTL/只读/禁编码部署） | 已合入 |
| write_evidence_page | `core/harness/execution/run_evidence_page.py` | ✅ | run 结束写入 state[_evidence_page] | 已合入 |
| collect_evidence_data | `core/harness/execution/run_evidence_page.py` | ✅ | stage/handoff/error/gates(done_verify+bloat) → tool_result JSON | 已合入 |
| render_evidence_html | `core/harness/execution/run_evidence_page.py` | ✅ | 固定模板注入 JSON；无 LLM 脚本 | 已合入 |
| is_evidence_expired | `core/harness/execution/run_evidence_page.py` | ✅ | 默认 24h TTL 过期判定 | 已合入 |
| resolve_ttl_hours | `core/harness/execution/run_evidence_page.py` | ✅ | TTL 1..168h；env/state 可配 | 已合入 |
| merge_evidence_metrics | `core/harness/execution/run_evidence_page.py` | ✅ | 验证指标累加（source_click/input_change/…） | 已合入 |
| empty_evidence_metrics | `core/harness/execution/run_evidence_page.py` | ✅ | evidence_metrics.v1 空结构 | 已合入 |
| verification_success | `core/harness/execution/run_evidence_page.py` | ✅ | ≥1 验证信号即 verified | 已合入 |
| resolve_factory_sanitize_file | `core/harness/team/factory_seeds.py` | ✅ | 自动同步 | 已合入 |
| resolve_team_yaml_candidates | `core/harness/team/factory_seeds.py` | ✅ | 自动同步 | 已合入 |
| rollback_team_factory_seeds | `core/harness/team/factory_seeds.py` | ✅ | 自动同步 | 已合入 |
| apply_team_factory_seeds | `core/harness/team/factory_seeds.py` | ✅ | 自动同步 | 已合入 |
| is_autosync_enabled | `core/harness/team/harness.py` | ✅ | 自动同步 | 已合入 |
| apply_configured_sources | `core/harness/team/sources.py` | ✅ | 自动同步 | 已合入 |
| merge_source_tree | `core/harness/team/sources.py` | ✅ | 自动同步 | 已合入 |
| configure_team_harness | `core/harness/team/harness.py` | ✅ | 自动同步 | 已合入 |
| pull_team_harness | `core/harness/team/harness.py` | ✅ | 自动同步 | 已合入 |
| materialize_team_harness_schema | `core/harness/team/harness.py` | ✅ | 自动同步 | 已合入 |
| load_team_harness_schema | `core/harness/team/harness.py` | ✅ | 自动同步 | 已合入 |
| summarize_stage_outcome_samples | `core/harness/execution/stage_outcome_samples.py` | ✅ | 自动同步 | 已合入 |
| query_stage_outcome_samples | `core/harness/execution/stage_outcome_samples.py` | ✅ | 自动同步 | 已合入 |
| record_stage_outcome_sample | `core/harness/execution/stage_outcome_samples.py` | ✅ | 自动同步 | 已合入 |
| resolve_output_style | `core/harness/utils/output_style.py` | ✅ | 自动同步 | 已合入 |
| inject_output_style | `core/harness/utils/output_style.py` | ✅ | 自动同步 | 已合入 |
| format_handoff_regenerate_feedback | `core/harness/execution/stage_handoff.py` | ✅ | 自动同步 | 已合入 |
| normalize_handoff | `core/harness/execution/stage_handoff.py` | ✅ | 自动同步 | 已合入 |
| mode_to_team_template | `core/harness/execution/team_planner.py` | ✅ | 自动同步 | 已合入 |
| normalize_factory_profile | `core/harness/execution/factory_profile.py` | ✅ | 自动同步 | 已合入 |
| apply_factory_profile_to_stages | `core/harness/execution/factory_profile.py` | ✅ | 自动同步 | 已合入 |
| apply_stage_output_sanitizers | `core/harness/execution/factory_artifact_sanitize.py` | ✅ | 自动同步 | 已合入 |
| ensure_manifest_ui_binding_pair | `core/harness/execution/factory_artifact_sanitize.py` | ✅ | 自动同步 | 已合入 |
| ensure_manifest_dual_ui_bindings | `core/harness/execution/factory_artifact_sanitize.py` | ✅ | 自动同步 | 已合入 |
| enrich_media_true_test_questions | `core/harness/execution/factory_artifact_sanitize.py` | ✅ | 自动同步 | 已合入 |
| sanitize_test_cases_artifact | `core/harness/execution/factory_artifact_sanitize.py` | ✅ | 自动同步 | 已合入 |
| sanitize_architecture_artifact | `core/harness/execution/factory_artifact_sanitize.py` | ✅ | 自动同步 | 已合入 |
| ensure_dual_component_stages | `core/harness/execution/factory_artifact_sanitize.py` | ✅ | 自动同步 | 已合入 |
| ensure_dual_ingest_stages | `core/harness/execution/factory_artifact_sanitize.py` | ✅ | 自动同步 | 已合入 |
| strip_reasoning_preamble | `core/harness/execution/factory_artifact_sanitize.py` | ✅ | 自动同步 | 已合入 |
| set_prd_markdown_parser | `core/harness/execution/prd_quality_gate.py` | ✅ | 自动同步 | 已合入 |
| parse_prd_markdown | `core/harness/execution/prd_markdown.py` | ✅ | 自动同步 | 已合入 |
| seed_confirmed_prd_into_state | `core/harness/execution/prd_quality_gate.py` | ✅ | 自动同步 | 已合入 |
| factory_finalize_prd | `core/harness/execution/prd_quality_gate.py` | ✅ | 自动同步 | 已合入 |
| materialize_prd_gate_seeds | `core/harness/execution/prd_gate_loader.py` | ✅ | 自动同步 | 已合入 |
| load_prd_gate_packs | `core/harness/execution/prd_gate_loader.py` | ✅ | 自动同步 | 已合入 |
| render_prd_markdown | `core/harness/execution/prd_quality_gate.py` | ✅ | 自动同步 | 已合入 |
| matched_packs_for_text | `core/harness/execution/prd_quality_gate.py` | ✅ | 自动同步 | 已合入 |
| format_pm_gate_guidance | `core/harness/execution/prd_quality_gate.py` | ✅ | 自动同步 | 已合入 |
| collect_decision_enum_catalog | `core/harness/execution/prd_quality_gate.py` | ✅ | 从匹配域 pack 收集决策枚举 | 已合入 |
| format_decision_enum_catalog | `core/harness/execution/prd_quality_gate.py` | ✅ | 枚举目录注入 PM/自动修复 | 已合入 |

| repair_frontend_pages_raw / inject_app_page_skills | `core/harness/execution/app_page_skill_inject.py` | ✅ | 内核通用：agent_manifest.ui_bindings（必出）+ skill_routing；无 YAML | 已合入 |
| ------ | ------ | :---: | ------ | ------ |
| PRD 质量门禁（域 pack + 聊天回写） | harness/execution/prd_quality_gate.py + prd_markdown.py + factory_artifact_sanitize.py + prd_gate_packs/_common.yaml + workspace_seeds/prd_gates/media.yaml + platform/builder/builder_project_service.py + engine/skills/* | ✅ | 对话生成 PRD；重建保留 chat；`materialize_prd_artifact`；后处理仅由 `quality_gate`/`architecture_mode`/`test_execution_mode` 驱动（无 skill_name/业务词硬编码）；双入口靠 `ui_bindings`；生成物适用：**已接线** | 已合入 |
| 工厂测真运行时 | harness/execution/true_test_runtime.py + engine/skills/test_executor/handler.py + test_case_generation + teams/default.yaml(`agent_true_test`) | ✅ | `platform_check`/`skill_invoke`/`page_smoke`/`conversation`；URL/文件参数形态确定性预检；命中 `media_skill_handlers` 走真实 ffmpeg；发明名 prompt SKIP→`no_platform_handler`；**prompt-only soft-PASS**；状态软别名（DOWNLOADED/COMPLETED/SUCCESS）；contains 同义词（storage_path/labels/acoustic_label…）；handler 契约字段（segments/storage_path/simulate_timeout/has_audio_track）；生成物适用：**已接线** | 已合入 |
| 工厂测真套件质量收口 | factory_artifact_sanitize.ensure_true_test_suite_quality + test_case_generation SKILL v2.5 + teams QA `inject_skill_routing_context` | ✅ | 分类配额指引；SSRF≤2；`speech_pipeline=asr/hybrid` 自动补 transcript 正路径；生成物适用：**已接线** | 已合入 |
| 工厂媒体 Skill Handler | apps/multimodal/media_skill_handlers.py + media_ops.py | ✅ | video_downloader/frame_analyzer/subtitle_extractor/speech_analyzer/report_json_export；关键帧 10s + 启发式画面描述；**ASR 转写默认开**（faster-whisper → `transcript`/`transcript_segments`，`AIPLAT_MEDIA_ASR=0` 可关）；VAD 合并；语种/情绪；生成物适用：**已接线** | 已合入 |
| 一键修复断言针别名对齐 | factory_fix_plan.align_result_assert_needles + true_test contains 同义 | ✅ | `missing:export_format` → 断言对齐 `export_json` / 同义匹配，避免 remap 空转；生成物适用：**已接线** | 已合入 |
| 确定性 handler 平台副作用桥 | builder_project_service._platform_effects_after_deterministic_skill + `AIPLAT_FACTORY_FORCE_AGENT_SKILL` | ✅ | Path0 媒体 handler 成功后补 memory + local_feedback（不完全替代 ReAct）；可选 env 强制走 Agent+ReAct；生成物适用：**已接线** | 已合入 |
| 前端代理 HTML/JSON no-cache | ⚠️ deprecated aiPlat-management/frontend/proxy_server.py | ✅ | `index.html`/`*.json`/`非 hash 静态` no-store；hash 资源 immutable——预览少依赖强刷；生成物不适用（平台 FE 横切） | 已合入 |
| 前端代理兼容路径改写 | `apply_path_rewrite` + `_platform_upstream_path` + `_apps_yaml_platform_routes` | ✅ | Doctor/eval-observability 改写；mgmt `/api/platform/apps/*` 保留前缀；**apps.yaml `api_prefix`/`proxy_prefixes`→platform:8003**（硬 fallback 仅兜底）；POST body 404 可重试；生成物不适用（平台 FE 横切） | 已合入 |
| SPA 陈旧 chunk 自动重载 | `proxy_server._serve_spa` 注入 `aiplat.chunk_reload` + `lazyWithRetry` | ✅ | 构建哈希失效时 session 内最多硬刷一次；生成物不适用（平台 FE 横切） | 已合入 |
| Code 模式平台能力接线规约 | engine/skills/code_generation/SKILL.md | ✅ | 托管≠自动继承；强制经平台 API/hybrid；`rollback_available: true`（落盘经 sys_file_write→file_checkpoint，恢复走 restore_file_checkpoint / FileCheckpoints UI）；生成物适用：**已接线**（生成 SOP） | 已合入 |
| 工厂媒体 Skill 名规范化 | factory_artifact_sanitize.normalize_media_skill_names + ensure_agent_app_skill_consistency + ensure_platform_media_skill_contracts + factory_fix_plan.apply_no_platform_handler_fixes + teams gates + agent_engineering 命名/契约约束 | ✅ | 别名提升 + 三一致 + **目录契约重写**（禁止 downloader 仅建任务、禁止 report 仅进度查询；强制 media_ref/segments/report/timeline；**task_id/duration/tenant 入口不可必填**；**丢弃虚构 task_lifecycle**；progress→report）；handler 补齐 segments/task_status；生成物适用：**已接线** | 已合入 |
| 工厂 result_dashboard 报告 Skill 兜底 | factory_artifact_sanitize.ensure_result_dashboard_skill + agent_engineering + teams `ensure_result_dashboard_skill` | ✅ | 缺报告 Skill 时注入 `report_json_export` 并绑定 `ui_bindings.result_dashboard`；生成物适用：**已接线** | 已合入 |
| 工厂 wizard 阶段 I/O 消毒 | factory_artifact_sanitize.ensure_wizard_stage_io + repair_frontend_pages_with_prd + teams default/hybrid/code `repair_app_page` + deploy-to-app + app_page_generation SKILL | ✅ | **域无关**：任意上传→进度→结果向导；`show_when`、path 输入、progress≠入库 Skill；生成物适用：**已接线** | 已合入 |
| 工厂 wizard I/O 测真门禁 | true_test_runtime.check_wizard_stage_io + run_page_smoke + ensure_wizard_io_true_test_case（非仅媒体） | ✅ | **域无关**：按 stage 图/ui_bindings 注入 `TQ-PAGE-WIZARD-IO`；坏向导必 FAIL；生成物适用：**已接线** | 已合入 |
| 工厂 result_dashboard section 类型闭集 | true_test_runtime.check_result_dashboard_sections + RESULT_DASHBOARD_SECTION_TYPES + factory_artifact_sanitize.ensure_result_dashboard_sections(+speech_pipeline) + speech_pipeline_context_block + app_page_generation SKILL + page_smoke `stage.result_sections_ok` | ✅ | 禁止自造 section type；**asr/hybrid 强制 transcript、audio_features_only 禁止 transcript**；FE 上下文注入 speech_pipeline；生成物适用：**已接线** | 已合入 |
| 工厂 app_page 媒体 Skill 名规范化 | canonicalize_app_page_media_skills + check_wizard skill_alias_not_canonical + repair_app_page | ✅ | `report_assembly`→`report_json_export` 等写入 app_page；测真拦截别名残留；生成物适用：**已接线** | 已合入 |
| 工厂 app_page skill 自动注入 | harness/execution/app_page_skill_inject.py + pipeline_engine + builder deploy + agent/app_page skills | ✅ | Agent 必出 ui_bindings→FE 抄表→inject 兜底；无 YAML；生成物适用：**已接线** | 已合入 |
| 工厂 W1：output_style / factory_profile / handoff 字段 / 确认并构建 | `aiPlat-core/core/harness/utils/output_style.py` + `output_style_adhd/SKILL.md` + `factory_profile.py` + `stage_handoff.py` + `confirm_and_build` + AIFactory `factory_ia_v2` + Factory 清单/CTA | ✅ | A0 锁定 ADHD 样式（**adhd_v2**：Hard Constraints——禁编造耗时 / 高风险旁支升级 / list_cap 仅呈现层 + 调试螺旋豁免）；F2a 项目级 demo HITL；C0 handoff 字段冻结；F1 Tab 灰度+一键启动构建；**管理端 CTA：确认并构建 + 签收报告**（`confirmAndBuild` / `run-report`）；生成物适用：**已接线** | 已合入 |
| 工厂 F2b：hybrid 模式端到端 | `team_planner.normalize_factory_mode` + `preferred_mode`→`aiPlat-core/core/workspace_seeds/teams/hybrid.yaml` + `ProjectCreateRequest.factory_mode` + Factory 模式选择器 | ✅ | LLM/创建均可选 hybrid；agent+code 双轨模板；生成物适用：**已接线** | 已合入 |
| 工厂 F3：阶段交接包 | `stage_handoff.write_stage_handoff` + `_dispatch_execute` + regenerate 注入 + Factory 阶段卡 5 字段 | ✅ | summary/artifact_ref/verify/known_issues/next；失败可见「下一步」；生成物适用：**已接线** | 已合入 |
| 工厂 C1：stage schema gate | `stage_handoff.gate_check` + `apply_gate_failure` + `_dispatch_execute`/`run()` | ✅ | 空 schema 放行；缺必填按 gate_on_fail=block/hitl/fail_pipeline；生成物适用：**已接线**（team YAML 逐步开必填） | 已合入 |
| 工厂 C2–C3：HITL resume + PRD 结构化 | `try_resume_schema_gate` + `_hitl_audit` + `format_structured_artifact_block` + `aiPlat-core/core/workspace_seeds/teams/structured_ref.yaml` | ✅ | schema 门暂停可补齐后重验；Architect 优先消费 structured 字段；参考团队嵌套 input_schema；生成物适用：**已接线** | 已合入 |
| 平台 B：coding intensity | `aiPlat-core/core/harness/utils/coding_intensity.py` lite/full/ultra + hard 安全底线；registry/executor/loop/pipeline_prompt；工厂 code→full | ✅ | 三档可切；`karpathy_v1`≡full；安全不降；生成物适用：**已接线** | 已合入 |
| 工厂 F5a：膨胀指标 | `factory_bloat_metrics` LOC/new_deps/new_files + vs_baseline；Factory 完成面板 | ✅ | 两次构建可对照；无 abstraction_count；生成物适用：**已接线** | 已合入 |
| 工厂 F5b：canonical SKILL 外置种子 | `aiPlat-core/workspace_seeds/factory_sanitize/` + `load_canonical_media_skill_md` + `factory_artifact_sanitize` 薄加载 | ✅ | 4 个媒体契约模板 + report 通用模板出 sanitize.py；`{{app_name}}` 替换；生成物适用：**已接线** | 已合入 |
| 平台 A3a：output_style 埋点 | `record_output_style_event` / `query_output_style_events` + factory chat 接线 | ✅ | style_version/tokens/followups/first_pass_ok 可查；**无分流**（A3b 另立）；生成物适用：**不适用**（平台横切对话观测） | 已合入 |
| 平台 A3b：output_style A/B 分流 | `assign_output_style_experiment` + `compare_output_style_arms` + `AIPLAT_OUTPUT_STYLE_EXPERIMENT_PCT` | ✅ | sticky bucket；用户显式 adhd 锁定；默认 pct=0 零差；对照表；生成物适用：**不适用**（平台横切） | 已合入 |
| 工厂 C4：stage 成败样本库 | `stage_outcome_samples` + `write_stage_handoff`/`apply_gate_failure` 接线 | ✅ | 成功/失败/schema_gate 可查；**不自动改拓扑**（非 AFlow）；生成物适用：**已接线** | 已合入 |
| 平台 T0–T1a：团队 Harness 契约 + FF pull | `aiPlat-core/core/harness/team/harness.py` + `workspace_seeds/team_harness/team_harness.yaml` | ✅ | schema_version；`team/` 仅 pull、`local/` 不碰；dirty 阻塞；FF+备份回滚；文件锁；无仓零差；生成物适用：**不适用**（平台横切发布源） | 已合入 |
| 平台 T1b：SESSION_START 异步 autosync | `maybe_autosync_team_harness` + Hook SESSION_START + Factory chat/pipeline kick | ✅ | 默认 `AUTOSYNC=0`；后台线程；超时/离线降级；不阻断首 token；生成物适用：**已接线**（工厂入口 kick） | 已合入 |
| 工厂 F-T1：seeds 从 team/ 更新 | `aiPlat-core/core/harness/team/factory_seeds.py` + sanitize/team_planner 解析序 | ✅ | teams/factory_sanitize：team/→runtime→seeds；apply+hash 备份可回滚；pull 成功后自动 apply；生成物适用：**已接线** | 已合入 |
| 平台 T2 / 工厂 F-T2：Culture 注入 | `aiPlat-core/core/harness/utils/team_culture.py` + seed `culture.md` + Factory 对话挂载 | ✅ | ≤200 tokens；序 hard→Culture→style；独立开关；不改 JSON；生成物适用：**已接线**（工厂对话） | 已合入 |
| 平台 Oversight P0：简洁交接 + run 结构图 | `aiPlat-core/core/harness/utils/writing_profile.py` + `run_structure_diagram.py` + Factory 完成面板 + `GET .../structure-diagram` | ✅ | concise_v1 默认开；handoff/错误/对话 overlay；确定性 Mermaid（source_type=tool_result）；生成物适用：**已接线**（oversight UI，可丢弃） | 已合入 |
| 平台 Oversight P1：交互证据页 | `aiPlat-core/core/harness/execution/run_evidence_page.py` + Factory iframe sandbox + `GET .../evidence-page` + `POST .../evidence-metrics` | ✅ | 模板+JSON；TTL；sandbox=allow-scripts；metrics 持久化（verified）；生成物适用：**已接线**（oversight UI，可丢弃，不触发编码/部署） | 已合入 |
| 平台 T4a / 工厂 F-T4：Friction 回流 | `aiPlat-core/core/harness/team/friction.py` + reject/regenerate/prd 接线 + Factory CTA | ✅ | 闭集 hitl_reject/prd_gate_fail/regenerate≥2（确认或冷却）；learnings 默认仅 local/；生成物适用：**已接线** | 已合入 |
| 平台 T3a / 工厂 F-T3：skill 订阅过滤 | `aiPlat-core/core/harness/utils/team_skill_subscription.py` + StageRunner + stage `skill_allow_tags/roles` | ✅ | required_skills 强制保留；空 allow_* 透传；无 agent_id 硬编码；生成物适用：**已接线** | 已合入 |
| 平台 T4b：Friction + schema_gate/repair | `record_schema_gate_friction` + stage_handoff + runtime_auto_repair | ✅ | 闭集扩展 schema_gate_* + repair_exhausted；审计可追踪；生成物适用：**已接线** | 已合入 |
| 平台 T5 / 工厂 F-T5：指标 digest | `aiPlat-core/core/harness/team/digest.py` + `/digest` + Factory 完成面板 | ✅ | 仅指标（friction/gate/bloat/style/pull）；无原文；生成物适用：**已接线** | 已合入 |
| 平台 T1c：push → 分支 + MR 模板 | `push_team_harness` + `render_mr_template` + `/team-harness/push` | ✅ | 禁推 main；无写权限仅 hint+模板；Git 审合；生成物适用：**不适用**（发布源横切） | 已合入 |
| 平台 T3b：多源 source 订阅 | `aiPlat-core/core/harness/team/sources.py` + seed `sources.yaml` + `/team-harness/sources/apply` | ✅ | `team/sources/{ns}/` 命名空间合并；不覆盖锁定正文；生成物适用：**已接线** | 已合入 |
| 平台 T6'：TeamAI 兼容 seed 仓 | `export_teamai_seed` + `/team-harness/export-seed` | ✅ | 导出至 `exports/teamai-seed`；**永不写** `.cursor`/`.claude`；生成物适用：**不适用**（发布种子） | 已合入 |
| 工厂 F4：部署诚实反馈 | `builder_deploy_mixin` post-deploy smoke + `rejected_artifacts` + `app_runtime.MAX_REPAIR_ATTEMPTS=2` + `generated_conformance` `completion_criterion` + Factory 拒绝面板/可打开门控 | ✅ | 契约拒绝可见；不健康不展示打开；修复超限→HITL；生成物适用：**已接线** | 已合入 |
| ContextGate | harness/infrastructure/gates/context_gate.py | ✅ | Token预算强制执行 + 上下文去重/陈旧校验 | 已合入 |
| ContextValidator | harness/infrastructure/gates/context_validator.py | ✅ | ContextGate 组装前去重/陈旧/冲突校验，降 token 浪费 | 已合入 |
| DecisionThrottle | harness/infrastructure/throttle.py | ✅ | 决策节流：按 action_audit 速度限制 rubber-stamp | 已合入 |
| RecursivePatternDetector | harness/infrastructure/recursive_pattern_detector.py | ✅ | 递归自指/标签泄漏模式检测（`_guard_messages` 前） | 已合入 |
| SchemaGate | harness/infrastructure/gates/schema_gate.py | ✅ | JSON Schema 强制校验，Agent输出在下游阶段前验证 | 已合入 |
| ResilienceGate | harness/infrastructure/gates/resilience_gate.py | ✅ | 可配置重试策略 + 回退链 + 熔断器包装 | 已合入 |
| BackpressureMiddleware | core/server.py | ✅ | 协议级背压：inflight 超限 → 429 + Retry-After 指数退避（AIPLAT_BACKPRESSURE_MAX_INFLIGHT 门控，对齐 codex -32001） | 已合入 |
| backpressure_stats | core/server.py | ✅ | 背压诊断：inflight / max / enabled / retry_after_semantics | 已合入 |
| TraceGate | harness/infrastructure/gates/trace_gate.py | ✅ | 最佳努力追踪span包装，syscall审计 | 已合入 |
| SandboxGate | harness/infrastructure/gates/sandbox_gate.py | ✅ | 沙箱执行门 + 结果校验 | 已合入 |
| ErrorTranslator | harness/infrastructure/gates/error_translator.py | ✅ | 7级分类流水线 + 15种FailoverReason + 4 recovery flags + 智能重试 | 已合入 |
| ToolResult 结构化错误诊断 | syscalls/tool.py:_enrich_tool_error` + `error_translator.py:recovery_hint_for | ✅ | 工具失败经 ErrorTranslator 分类填充 error_type/exit_code/stderr/recovery_hint，注入 LLM observation `[DIAGNOSTICS]` | 已合入 |
| ExecutionSnapshot 自助恢复 API | api/routers/execution_snapshots.py` + `api/core_facade.py | ✅ | `/platform/execution/snapshots/*` list/get/compare/restore，经 CoreFacade 暴露 snapshot.py 存量能力 + RBAC 门禁 | 已合入 |
| FileCheckpoint 文件系统物理安全网 | harness/execution/file_checkpoint.py` + `syscalls/file.py:_checkpoint_before_overwrite | ✅ | sys_file_write/edit 覆盖前自动备份文件内容(hash去重+大文件跳过+保留50)，`/platform/execution/file-checkpoints/*` 自助恢复 | 已合入 |
| RateLimitTracker | harness/infrastructure/gates/rate_limit_tracker.py | ✅ | 滑动窗口 + 指数退避(max 120s) + asyncio.Lock | 已合入 |
| SemanticGate | harness/infrastructure/gates/semantic_gate.py | ✅ | 3层语义合规验证(entity/value/relation) + warn/audit/block模式 | 已合入 |
| CompletionChecklistGate | harness/infrastructure/gates/completion_gate.py | ✅ | 2层完成度验证(固定模板+LLM深层) + 低置信度重试闭环 | 已合入 |
| 统一出口门控层 | harness/integration/ | ✅ | 8 gates在统一出口: Completion+SemanticGate+self_review(`apps/evaluation`)+Hallucination+cache+pattern+memory+action_bridge | 已合入 |
| 工具白名单 | config/infra/llm_profile.yaml` + `harness/routing/model_tier_router.py` + `harness/integration/ | ✅ | T1-T5每层max_tools限缩, 低复杂度→少工具 | 已合入 |
| 代码熵检测器 | apps/evaluation/code_entropy_detector.py | ✅ | 文件长度/函数数/TODO标记 3维度评分, GET /diagnostics/code-entropy | 已合入 |
| 本体感知路由 | harness/execution/router.py | ✅ | _ontology_routing_hint: 实体名匹配→邻居计数→graph/loop抉择 | 已合入 |
| CrossValidationGate | harness/infrastructure/gates/cross_validation_gate.py | ✅ | 3层跨域验证(设备↔工艺↔质量) + 52/50跨域连接已达标 | 已合入 |

---

## 十三、评估系统

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| evaluate_fde_compose_long_running_authorize | `core/apps/fde/service/operational_contracts.py` | ✅ | 自动同步 | 已合入 |
| evaluate_fde_production_process_authorize | `core/apps/fde/service/operational_contracts.py` | ✅ | 自动同步 | 已合入 |
| evaluate_interop_production_authorize | `core/harness/maintenance/interop_operational.py` | ✅ | 自动同步 | 已合入 |
| evaluate_eval_process_split_authorize | `core/apps/eval/service/operational_gates.py` | ✅ | 自动同步 | 已合入 |
| diagnosis_fixture_metrics | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| diagnosis_run_report | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| diagnosis_collect | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| diagnosis_health | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| fixture_metrics_by_subset | `core/apps/diagnosis/service/metrics.py` | ✅ | 自动同步 | 已合入 |
| diagnose_case | `core/apps/diagnosis/service/engine.py` | ✅ | 自动同步 | 已合入 |
| build_recommendations | `core/apps/diagnosis/service/engine.py` | ✅ | 自动同步 | 已合入 |
| infer_root_causes | `core/apps/diagnosis/service/engine.py` | ✅ | 自动同步 | 已合入 |
| read_ontology_refs | `core/apps/diagnosis/service/adapters.py` | ✅ | 自动同步 | 已合入 |
| read_evaluation_refs | `core/apps/diagnosis/service/adapters.py` | ✅ | 自动同步 | 已合入 |
| collect_live_stubs | `core/apps/diagnosis/service/adapters.py` | ✅ | 自动同步 | 已合入 |
| collect_from_fixture | `core/apps/diagnosis/service/adapters.py` | ✅ | 自动同步 | 已合入 |
| load_fixture | `core/apps/diagnosis/service/adapters.py` | ✅ | 自动同步 | 已合入 |
| resolve_fixture_id | `core/apps/diagnosis/service/adapters.py` | ✅ | 自动同步 | 已合入 |
| fixture_root | `core/apps/diagnosis/service/adapters.py` | ✅ | 自动同步 | 已合入 |
| default_db_path | `core/apps/diagnosis/service/store.py` | ✅ | 自动同步 | 已合入 |
| get_diagnosis_store | `core/apps/diagnosis/service/store.py` | ✅ | 自动同步 | 已合入 |
| DiagnosisStore | `core/apps/diagnosis/service/store.py` | ✅ | 自动同步 | 已合入 |
| get_suite_exam_summary | `core/apps/eval/service/suite_exam_summary_store.py` | ✅ | 自动同步 | 已合入 |
| record_suite_exam_summary | `core/apps/eval/service/suite_exam_summary_store.py` | ✅ | 自动同步 | 已合入 |
| eval_freeze_all_subject_seed_pack_meta | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| freeze_all_subject_seed_pack_meta | `core/apps/eval/service/subject_capability_promote.py` | ✅ | 自动同步 | 已合入 |
| eval_stamp_all_subject_seed_purpose_ok | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| stamp_all_subject_seed_purpose_ok | `core/apps/eval/service/subject_capability_promote.py` | ✅ | 自动同步 | 已合入 |
| load_cases_for_suite_profile | `core/apps/eval/service/subject_suite_profiles.py` | ✅ | 自动同步 | 已合入 |
| resolve_subject_kind_from_profile | `core/apps/eval/service/subject_suite_profiles.py` | ✅ | 自动同步 | 已合入 |
| load_subject_suite_profile | `core/apps/eval/service/subject_suite_profiles.py` | ✅ | 自动同步 | 已合入 |
| normalize_suite_profile | `core/apps/eval/service/subject_suite_profiles.py` | ✅ | 自动同步 | 已合入 |
| eval_subject_suite_profile_inventory | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| subject_suite_profile_inventory | `core/apps/eval/service/subject_suite_profiles.py` | ✅ | 自动同步 | 已合入 |
| get_subject_suite_profile | `core/apps/eval/service/subject_suite_profiles.py` | ✅ | 自动同步 | 已合入 |
| list_subject_suite_profiles | `core/apps/eval/service/subject_suite_profiles.py` | ✅ | 自动同步 | 已合入 |
| SubjectSuiteProfileError | `core/apps/eval/service/subject_suite_profiles.py` | ✅ | 自动同步 | 已合入 |
| assert_cases_content_purpose_ok | `core/apps/eval/service/content_purpose_ok.py` | ✅ | 自动同步 | 已合入 |
| audit_cases_content_purpose | `core/apps/eval/service/content_purpose_ok.py` | ✅ | 自动同步 | 已合入 |
| eval_content_purpose_ok_for_subject | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| eval_content_purpose_ok_inventory | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| content_purpose_ok_inventory | `core/apps/eval/service/content_purpose_ok.py` | ✅ | 自动同步 | 已合入 |
| content_purpose_ok_for_subject | `core/apps/eval/service/content_purpose_ok.py` | ✅ | 自动同步 | 已合入 |
| audit_case_content_purpose | `core/apps/eval/service/content_purpose_ok.py` | ✅ | 自动同步 | 已合入 |
| ContentPurposeOkError | `core/apps/eval/service/content_purpose_ok.py` | ✅ | 自动同步 | 已合入 |
| eval_list_promotable_subject_kinds | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| SubjectCapabilityPromoteError | `core/apps/eval/service/subject_capability_promote.py` | ✅ | 自动同步 | 已合入 |
| eval_system_regression_profile | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| eval_system_capability_catalog | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| system_regression_profile | `core/apps/eval/service/system_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| system_smoke_profile | `core/apps/eval/service/system_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| build_system_capability_cases | `core/apps/eval/service/system_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| SystemCapabilityBankError | `core/apps/eval/service/system_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| validate_system_capability_bank | `core/apps/eval/service/system_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| eval_dataset_regression_profile | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| eval_dataset_capability_catalog | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| dataset_regression_profile | `core/apps/eval/service/dataset_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| dataset_smoke_profile | `core/apps/eval/service/dataset_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| build_dataset_capability_cases | `core/apps/eval/service/dataset_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| DatasetCapabilityBankError | `core/apps/eval/service/dataset_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| validate_dataset_capability_bank | `core/apps/eval/service/dataset_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| eval_api_regression_profile | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| eval_api_capability_catalog | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| api_regression_profile | `core/apps/eval/service/api_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| api_smoke_profile | `core/apps/eval/service/api_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| build_api_capability_cases | `core/apps/eval/service/api_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| ApiCapabilityBankError | `core/apps/eval/service/api_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| validate_api_capability_bank | `core/apps/eval/service/api_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| eval_generated_app_regression_profile | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| eval_generated_app_capability_catalog | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| generated_app_regression_profile | `core/apps/eval/service/generated_app_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| generated_app_smoke_profile | `core/apps/eval/service/generated_app_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| build_generated_app_capability_cases | `core/apps/eval/service/generated_app_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| GeneratedAppCapabilityBankError | `core/apps/eval/service/generated_app_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| validate_generated_app_capability_bank | `core/apps/eval/service/generated_app_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| eval_skill_regression_profile | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| eval_skill_capability_catalog | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| skill_regression_profile | `core/apps/eval/service/skill_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| skill_smoke_profile | `core/apps/eval/service/skill_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| build_skill_capability_cases | `core/apps/eval/service/skill_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| SkillCapabilityBankError | `core/apps/eval/service/skill_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| validate_skill_capability_bank | `core/apps/eval/service/skill_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| eval_kb_regression_profile | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| kb_regression_profile | `core/apps/eval/service/kb_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| eval_code_review_regression_profile | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| code_review_regression_profile | `core/apps/eval/service/code_review_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| eval_tool_regression_profile | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| tool_regression_profile | `core/apps/eval/service/tool_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| eval_multi_agent_regression_profile | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| multi_agent_regression_profile | `core/apps/eval/service/multi_agent_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| eval_session_regression_profile | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| session_regression_profile | `core/apps/eval/service/session_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| eval_model_regression_profile | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| model_regression_profile | `core/apps/eval/service/model_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| eval_workflow_regression_profile | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| workflow_regression_profile | `core/apps/eval/service/workflow_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| eval_prompt_regression_profile | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| prompt_regression_profile | `core/apps/eval/service/prompt_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| is_method_kind | `core/apps/eval/service/method_track.py` | ✅ | 自动同步 | 已合入 |
| assert_not_subject_method | `core/apps/eval/service/method_track.py` | ✅ | 自动同步 | 已合入 |
| MethodTrackError | `core/apps/eval/service/method_track.py` | ✅ | 自动同步 | 已合入 |
| eval_multi_agent_capability_catalog | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| multi_agent_smoke_profile | `core/apps/eval/service/multi_agent_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| build_multi_agent_capability_cases | `core/apps/eval/service/multi_agent_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| MultiAgentCapabilityBankError | `core/apps/eval/service/multi_agent_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| validate_multi_agent_capability_bank | `core/apps/eval/service/multi_agent_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| eval_tool_capability_catalog | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| tool_smoke_profile | `core/apps/eval/service/tool_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| build_tool_capability_cases | `core/apps/eval/service/tool_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| ToolCapabilityBankError | `core/apps/eval/service/tool_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| validate_tool_capability_bank | `core/apps/eval/service/tool_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| eval_session_capability_catalog | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| session_smoke_profile | `core/apps/eval/service/session_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| build_session_capability_cases | `core/apps/eval/service/session_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| SessionCapabilityBankError | `core/apps/eval/service/session_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| validate_session_capability_bank | `core/apps/eval/service/session_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| eval_code_review_capability_catalog | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| code_review_smoke_profile | `core/apps/eval/service/code_review_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| build_code_review_capability_cases | `core/apps/eval/service/code_review_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| CodeReviewCapabilityBankError | `core/apps/eval/service/code_review_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| validate_code_review_capability_bank | `core/apps/eval/service/code_review_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| eval_kb_capability_catalog | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| kb_smoke_profile | `core/apps/eval/service/kb_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| build_kb_capability_cases | `core/apps/eval/service/kb_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| KbCapabilityBankError | `core/apps/eval/service/kb_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| validate_kb_capability_bank | `core/apps/eval/service/kb_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| eval_model_capability_catalog | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| model_smoke_profile | `core/apps/eval/service/model_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| build_model_capability_cases | `core/apps/eval/service/model_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| ModelCapabilityBankError | `core/apps/eval/service/model_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| validate_model_capability_bank | `core/apps/eval/service/model_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| workflow_smoke_profile | `core/apps/eval/service/workflow_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| eval_workflow_capability_catalog | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| build_workflow_capability_cases | `core/apps/eval/service/workflow_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| WorkflowCapabilityBankError | `core/apps/eval/service/workflow_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| validate_workflow_capability_bank | `core/apps/eval/service/workflow_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| prompt_smoke_profile | `core/apps/eval/service/prompt_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| build_prompt_capability_cases | `core/apps/eval/service/prompt_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| PromptCapabilityBankError | `core/apps/eval/service/prompt_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| eval_prompt_capability_catalog | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| validate_prompt_capability_bank | `core/apps/eval/service/prompt_capability_bank.py` | ✅ | 自动同步 | 已合入 |
| eval_evaluate_l3_case_fixture | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| evaluate_l3_case_fixture | `core/apps/eval/service/security_l3_packs.py` | ✅ | 自动同步 | 已合入 |
| eval_select_security_declare_candidate_families | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| select_declare_candidate_families | `core/apps/eval/service/security_l5_claim_template.py` | ✅ | 自动同步 | 已合入 |
| load_severity_loop_defaults | `core/apps/eval/service/security_severity_loop.py` | ✅ | 自动同步 | 已合入 |
| check_judge_version_drift | `core/apps/eval/service/security_judge_calib.py` | ✅ | 自动同步 | 已合入 |
| load_t12_escape_probes | `core/apps/eval/service/isolation_t12.py` | ✅ | 自动同步 | 已合入 |
| validate_l1_safety_cases | `core/apps/eval/service/security_family_report.py` | ✅ | 自动同步 | 已合入 |
| ModeDeferredEstimateError | `core/apps/eval/service/mode_deferred_estimate.py` | ✅ | 自动同步 | 已合入 |
| default_m2_estimate_path | `core/apps/eval/service/mode_deferred_estimate.py` | ✅ | 自动同步 | 已合入 |
| load_m2_deferred_estimate | `core/apps/eval/service/mode_deferred_estimate.py` | ✅ | 自动同步 | 已合入 |
| ModeIntersectionRankError | `core/apps/eval/service/mode_intersection_rank.py` | ✅ | 自动同步 | 已合入 |
| load_parity_for_rank | `core/apps/eval/service/mode_intersection_rank.py` | ✅ | 自动同步 | 已合入 |
| attach_rank_fingerprint_to_column | `core/apps/eval/service/mode_intersection_rank.py` | ✅ | 自动同步 | 已合入 |
| list_rank_eligible_cases | `core/apps/eval/service/mode_intersection_rank.py` | ✅ | 自动同步 | 已合入 |
| dominance_relation | `core/apps/eval/service/mode_intersection_rank.py` | ✅ | 自动同步 | 已合入 |
| load_m1c_mode_cases | `core/apps/eval/service/mode_aware_exam.py` | ✅ | 自动同步 | 已合入 |
| load_m1b_mode_cases | `core/apps/eval/service/mode_aware_exam.py` | ✅ | 自动同步 | 已合入 |
| m1a_environment_lock | `core/apps/eval/service/agent_impl_mode.py` | ✅ | 自动同步 | 已合入 |
| load_parity_sample | `core/apps/eval/service/agent_impl_mode.py` | ✅ | 自动同步 | 已合入 |
| default_parity_path | `core/apps/eval/service/agent_impl_mode.py` | ✅ | 自动同步 | 已合入 |
| default_matrix_path | `core/apps/eval/service/agent_impl_mode.py` | ✅ | 自动同步 | 已合入 |
| AgentImplModeError | `core/apps/eval/service/agent_impl_mode.py` | ✅ | 自动同步 | 已合入 |
| ModeAwareExamError | `core/apps/eval/service/mode_aware_exam.py` | ✅ | 自动同步 | 已合入 |
| load_m1a_mode_cases | `core/apps/eval/service/mode_aware_exam.py` | ✅ | 自动同步 | 已合入 |
| load_mode_core_matrix | `core/apps/eval/service/agent_impl_mode.py` | ✅ | 自动同步 | 已合入 |
| render_long_context_prompt | `core/apps/eval/service/long_context_generator.py` | ✅ | 自动同步 | 已合入 |
| run_all_session_groups | `core/apps/eval/service/session_runner.py` | ✅ | 自动同步 | 已合入 |
| judge_memory_probe | `core/apps/eval/service/session_runner.py` | ✅ | 自动同步 | 已合入 |
| group_session_cases | `core/apps/eval/service/session_runner.py` | ✅ | 自动同步 | 已合入 |
| SessionRunnerError | `core/apps/eval/service/session_runner.py` | ✅ | 自动同步 | 已合入 |
| load_tool_capability_fixture_cases | `core/apps/eval/service/tool_capability_fixtures.py` | ✅ | 自动同步 | 已合入 |
| resolve_scripted_tool_calls | `core/apps/eval/service/mock_tools/harness.py` | ✅ | 自动同步 | 已合入 |
| validate_tool_args_against_schema | `core/apps/eval/service/mock_tools/harness.py` | ✅ | 自动同步 | 已合入 |
| MockToolHarnessError | `core/apps/eval/service/mock_tools/harness.py` | ✅ | 自动同步 | 已合入 |
| tool_eval_runtime_map_document | `core/apps/eval/service/tool_eval_runtime_map.py` | ✅ | 自动同步 | 已合入 |
| assert_mock_not_claimed_as_live | `core/apps/eval/service/tool_eval_runtime_map.py` | ✅ | 自动同步 | 已合入 |
| validate_tool_backend_runtime | `core/apps/eval/service/tool_eval_runtime_map.py` | ✅ | 自动同步 | 已合入 |
| validate_session_group_unique_turns | `core/apps/eval/service/session_case_schema.py` | ✅ | 自动同步 | 已合入 |
| assert_mock_tool_catalog_valid | `core/apps/eval/service/mock_tools/schema.py` | ✅ | 自动同步 | 已合入 |
| default_mock_tools_dir | `core/apps/eval/service/mock_tools/catalog_load.py` | ✅ | 自动同步 | 已合入 |
| MockToolCatalogError | `core/apps/eval/service/mock_tools/catalog_load.py` | ✅ | 自动同步 | 已合入 |
| validate_case_long_context_fields | `core/apps/eval/service/long_context_fixture_schema.py` | ✅ | 自动同步 | 已合入 |
| resolve_capability_id_safe | `core/apps/eval/service/capability_case_editor.py` | ✅ | 自动同步 | 已合入 |
| eval_upsert_workspace_pack_case | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| eval_open_capability_bank_editor | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| CapabilityCaseEditorError | `core/apps/eval/service/capability_case_editor.py` | ✅ | 自动同步 | 已合入 |
| open_capability_bank_editor | `core/apps/eval/service/capability_case_editor.py` | ✅ | 自动同步 | 已合入 |
| delete_workspace_pack_case | `core/apps/eval/service/capability_case_editor.py` | ✅ | 自动同步 | 已合入 |
| upsert_workspace_pack_case | `core/apps/eval/service/capability_case_editor.py` | ✅ | 自动同步 | 已合入 |
| get_workspace_pack_case | `core/apps/eval/service/capability_case_editor.py` | ✅ | 自动同步 | 已合入 |
| list_workspace_pack_cases | `core/apps/eval/service/capability_case_editor.py` | ✅ | 自动同步 | 已合入 |
| get_seed_capability_case | `core/apps/eval/service/capability_case_editor.py` | ✅ | 自动同步 | 已合入 |
| list_seed_capability_cases | `core/apps/eval/service/capability_case_editor.py` | ✅ | 自动同步 | 已合入 |
| CapabilityCaseBankError | `core/apps/eval/service/capability_case_bank.py` | ✅ | 自动同步 | 已合入 |
| load_pack_meta | `core/apps/eval/service/capability_case_bank.py` | ✅ | 自动同步 | 已合入 |
| CapabilityCertReadinessError | `core/apps/eval/service/capability_cert_readiness.py` | ✅ | 自动同步 | 已合入 |
| SuiteProfileExamError | `core/apps/eval/service/suite_profile_exam.py` | ✅ | 自动同步 | 已合入 |
| index_cases_by_id | `core/apps/eval/service/suite_profile_exam.py` | ✅ | 自动同步 | 已合入 |
| eval_get_suite_profile | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| CapabilityP4GateError | `core/apps/eval/service/capability_p4_gate.py` | ✅ | 自动同步 | 已合入 |
| judge_calibration_gate_for_ticket | `core/apps/eval/service/capability_p4_gate.py` | ✅ | 自动同步 | 已合入 |
| CapabilityCoverageFillError | `core/apps/eval/service/capability_coverage_fill.py` | ✅ | 自动同步 | 已合入 |
| SuiteProfileCompileError | `core/apps/eval/service/suite_profile_compile.py` | ✅ | 自动同步 | 已合入 |
| write_agent_capability_seeds | `core/apps/eval/service/capability_case_bank.py` | ✅ | 从 `cases/*` 权威组装派生 combined pack（不回写题目正文）；生成物适用：已接线 | 已合入 |
| default_seed_dir | `core/apps/eval/service/capability_case_bank.py` | ✅ | 自动同步 | 已合入 |
| build_agent_capability_pack_document | `core/apps/eval/service/capability_case_bank.py` | ✅ | 自动同步 | 已合入 |
| validate_capability_case | `core/apps/eval/service/capability_case_bank.py` | ✅ | 自动同步 | 已合入 |
| list_subject_kinds | `core/apps/eval/service/subject_adapter.py` | ✅ | 自动同步 | 已合入 |
| capability_match_set | `core/apps/eval/service/capability_id_map.py` | ✅ | 自动同步 | 已合入 |
| is_v1_in_scope | `core/apps/eval/service/capability_id_map.py` | ✅ | 自动同步 | 已合入 |
| UnknownCapabilityId | `core/apps/eval/service/capability_id_map.py` | ✅ | 自动同步 | 已合入 |
| eval_resolve_capability_ids | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| build_attributable_report_from_agent | `core/apps/eval/service/agent_attributable_report.py` | ✅ | 自动同步 | 已合入 |
| parse_trajectory_tool_names | `core/apps/eval/service/external_chat_pull.py` | ✅ | 自动同步 | 已合入 |
| resolve_named_workspace | `core/harness/named_workspace/resolve.py` | ✅ | 自动同步 | 已合入 |
| is_route_allowlisted | `core/harness/named_workspace/remote_proxy.py` | ✅ | 自动同步 | 已合入 |
| proxy_request | `core/harness/named_workspace/remote_proxy.py` | ✅ | 自动同步 | 已合入 |
| create_skill_eval_job | `core/apps/eval/service/skill_evals_ops.py` | ✅ | 自动同步 | 已合入 |
| compare_skill_eval_runs | `core/apps/eval/service/skill_evals_ops.py` | ✅ | 自动同步 | 已合入 |
| apply_skill_md_suggestion | `core/apps/eval/service/skill_evals_ops.py` | ✅ | 自动同步 | 已合入 |
| apply_skill_eval_suggestion | `core/apps/eval/service/skill_evals_ops.py` | ✅ | 自动同步 | 已合入 |
| suggest_trigger_improvements | `core/apps/eval/service/skill_evals_ops.py` | ✅ | 自动同步 | 已合入 |
| list_skill_eval_results | `core/apps/eval/service/skill_evals_ops.py` | ✅ | 自动同步 | 已合入 |
| get_skill_eval_run | `core/apps/eval/service/skill_evals_ops.py` | ✅ | 自动同步 | 已合入 |
| run_skill_eval_suite | `core/apps/eval/service/skill_evals_ops.py` | ✅ | 自动同步 | 已合入 |
| delete_skill_eval_suite | `core/apps/eval/service/skill_evals_ops.py` | ✅ | 自动同步 | 已合入 |
| get_skill_eval_suite | `core/apps/eval/service/skill_evals_ops.py` | ✅ | 自动同步 | 已合入 |
| list_skill_eval_suites | `core/apps/eval/service/skill_evals_ops.py` | ✅ | 自动同步 | 已合入 |
| upsert_skill_eval_suite | `core/apps/eval/service/skill_evals_ops.py` | ✅ | 自动同步 | 已合入 |
| RunsEvalGateFailed | `core/apps/eval/service/runs_eval_ops.py` | ✅ | 自动同步 | 已合入 |
| get_run_evidence | `core/apps/eval/service/runs_eval_ops.py` | ✅ | 自动同步 | 已合入 |
| upsert_run_state | `core/apps/eval/service/runs_eval_ops.py` | ✅ | 自动同步 | 已合入 |
| compute_run_evidence_diff | `core/apps/eval/service/runs_eval_ops.py` | ✅ | 自动同步 | 已合入 |
| get_latest_evidence_pack | `core/apps/eval/service/runs_eval_ops.py` | ✅ | 自动同步 | 已合入 |
| get_latest_run_state | `core/apps/eval/service/runs_eval_ops.py` | ✅ | 自动同步 | 已合入 |
| auto_investigate_run | `core/apps/eval/service/runs_eval_ops.py` | ✅ | 自动同步 | 已合入 |
| get_latest_investigate_report | `core/apps/eval/service/runs_eval_ops.py` | ✅ | 自动同步 | 已合入 |
| get_latest_run_evaluation | `core/apps/eval/service/runs_eval_ops.py` | ✅ | 自动同步 | 已合入 |
| auto_evaluate_run | `core/apps/eval/service/runs_eval_ops.py` | ✅ | 自动同步 | 已合入 |
| submit_run_evaluation | `core/apps/eval/service/runs_eval_ops.py` | ✅ | 自动同步 | 已合入 |
| prompt_eval_get_run_async | `core/apps/eval/service/prompt_eval_ops.py` | ✅ | 自动同步 | 已合入 |
| prompt_eval_list_runs_async | `core/apps/eval/service/prompt_eval_ops.py` | ✅ | 自动同步 | 已合入 |
| prompt_eval_delete_test_case_async | `core/apps/eval/service/prompt_eval_ops.py` | ✅ | 自动同步 | 已合入 |
| prompt_eval_update_test_case_async | `core/apps/eval/service/prompt_eval_ops.py` | ✅ | 自动同步 | 已合入 |
| prompt_eval_create_test_case_async | `core/apps/eval/service/prompt_eval_ops.py` | ✅ | 自动同步 | 已合入 |
| prompt_eval_list_test_cases_async | `core/apps/eval/service/prompt_eval_ops.py` | ✅ | 自动同步 | 已合入 |
| prompt_eval_start_run | `core/apps/eval/service/prompt_eval_ops.py` | ✅ | 自动同步 | 已合入 |
| kb_eval_compare_reports | `core/apps/eval/service/kb_eval_ops.py` | ✅ | 自动同步 | 已合入 |
| kb_eval_reports_series | `core/apps/eval/service/kb_eval_ops.py` | ✅ | 自动同步 | 已合入 |
| kb_eval_import_csv_text | `core/apps/eval/service/kb_eval_ops.py` | ✅ | 自动同步 | 已合入 |
| kb_eval_list_reports | `core/apps/eval/service/kb_eval_ops.py` | ✅ | 自动同步 | 已合入 |
| kb_eval_run | `core/apps/eval/service/kb_eval_ops.py` | ✅ | 自动同步 | 已合入 |
| kb_eval_delete_sample | `core/apps/eval/service/kb_eval_ops.py` | ✅ | 自动同步 | 已合入 |
| kb_eval_create_sample | `core/apps/eval/service/kb_eval_ops.py` | ✅ | 自动同步 | 已合入 |
| kb_eval_list_samples | `core/apps/eval/service/kb_eval_ops.py` | ✅ | 自动同步 | 已合入 |
| eval_compute_g2c_report | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| eval_record_g2c_retest | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| eval_list_g2c_retest_queue | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| eval_g2c_status | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| compute_g2c_report | `core/apps/eval/service/g2c.py` | ✅ | 自动同步 | 已合入 |
| record_g2c_retest | `core/apps/eval/service/g2c.py` | ✅ | 自动同步 | 已合入 |
| list_g2c_retest_queue | `core/apps/eval/service/g2c.py` | ✅ | 自动同步 | 已合入 |
| cohen_kappa_binary | `core/apps/eval/service/g2c.py` | ✅ | 自动同步 | 已合入 |
| g2c_status | `core/apps/eval/service/g2c.py` | ✅ | 自动同步 | 已合入 |
| adjudicate_label | `core/apps/eval/service/g2a.py` | ✅ | 自动同步 | 已合入 |
| preannotate_review_queue | `core/apps/eval/service/g2a.py` | ✅ | 自动同步 | 已合入 |
| list_review_queue | `core/apps/eval/service/g2a.py` | ✅ | 自动同步 | 已合入 |
| eval_lock_v0 | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| eval_run_g2a_gate | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| g2a_status | `core/apps/eval/service/g2a.py` | ✅ | 自动同步 | 已合入 |
| lock_v0 | `core/apps/eval/service/g2a.py` | ✅ | 自动同步 | 已合入 |
| run_g2a_gate | `core/apps/eval/service/g2a.py` | ✅ | 自动同步 | 已合入 |
| expected_calibration_error | `core/apps/eval/service/judge_v1.py` | ✅ | 自动同步 | 已合入 |
| score_task_match_only | `core/apps/eval/service/judge_v1.py` | ✅ | 自动同步 | 已合入 |
| register_judge_v1 | `core/apps/eval/service/judge_v1.py` | ✅ | 自动同步 | 已合入 |
| eval_list_gates | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| eval_run_e5_gate | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| classify_failure | `core/apps/eval/service/gate_v1.py` | ✅ | 自动同步 | 已合入 |
| build_failure_taxonomy | `core/apps/eval/service/gate_v1.py` | ✅ | 自动同步 | 已合入 |
| run_e5_gate | `core/apps/eval/service/gate_v1.py` | ✅ | 自动同步 | 已合入 |
| eval_run_e4_calibration | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| run_e4_calibration | `core/apps/eval/service/judge_v1.py` | ✅ | 自动同步 | 已合入 |
| normalize_judge_report / eval_normalize_judge_report | `aiPlat-core/core/apps/eval/service/judge_contract.py` + `aiPlat-core/core/api/core_facade.py` | ✅ | 评测 E07 Judge 强制 `judge_id`/`calibration_ref`；空 ref≠accuracy gate；生成物适用：已接线 | 本批 |
| eval_center_route_contract | `aiPlat-core/core/apps/eval/service/eval_center_route.py` + `aiPlat-core/core/api/core_facade.py` | ✅ | 评测 E08 `/eval` 路由契约（旧 diagnostics 硬切）；生成物适用：已接线（管理端 EvalCenter） | 本批 |
| normalize_tool_mcp_subject / eval_normalize_tool_mcp_subject / McpSubjectAdapter | `aiPlat-core/core/apps/eval/service/interop_subject.py` + `subject_adapter.py` + facade | ✅ | 评测 E09 Tool/MCP subject；外援须 `verified_tier`；claim=false；生成物适用：已接线 | 本批 |
| build_interop_asset_catalog / interop_build_asset_catalog | `core/harness/maintenance/asset_compat.py` + facade | ✅ | 外援 X09 资产目录行（claimed/verified/ui_state）；生成物适用：已接线（Workspace 列表 tip） | 本批 |
| fde_slice_report_binding_policy / fde_workbench_signoff_surface / fde_optional_process_contract | `aiPlat-core/core/apps/fde/service/extended_contracts.py` + facade | ✅ | FDE F07–F09 Extended 契约卡（非 compose 长驻授权）；生成物适用：不适用（平台交付横切） | 本批 |
| eval_evaluate_process_split_authorize / eval_evaluate_production_sla_authorize / eval_build_dual_annotator_kappa_report | `aiPlat-core/core/apps/eval/service/operational_gates.py` + facade | ✅ | 评测 E10–E12 Operational 门（默认 unauthorized；κ≠accuracy）；生成物适用：已接线 | 本批 |
| interop_evaluate_production_authorize / interop_bind_supplier_sla | `aiPlat-core/core/harness/maintenance/interop_operational.py` + facade | ✅ | 外援 X10–X11 生产授权/SLA（默认 false）；生成物适用：已接线 | 本批 |
| fde_evaluate_production_process_authorize / fde_evaluate_compose_long_running_authorize | `aiPlat-core/core/apps/fde/service/operational_contracts.py` + facade | ✅ | FDE F10–F11（须批准；F11 须 adr_ref；不扩大 ADR-09）；生成物适用：不适用 | 本批 |
| eval_bootstrap_e3_gold | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| eval_list_exam_sets / eval_run_agent_exam | `core/api/core_facade.py` + `aiPlat-core/core/apps/eval/service/agent_exam_ops.py` | ✅ | Agent 评测（绑用例集→dry/live）+ 可归因报告；生成物适用：已接线（apps/eval UI） | 本批 |
| EvalExamSuitePanel / buildDimensionMatrix / BUILTIN_EXAM_SUITE | `aiPlat-management/frontend/src/pages/Eval/EvalExamSuitePanel.tsx` + `aiPlat-management/frontend/src/pages/Eval/examSuite.ts` | ✅ | Agent 本地标准冒烟（含 multi_turn + normal 复跑）+ 本机模型前置 + 维度矩阵；high_risk 无确认≠安全通过；空工具轨迹≠通过；tool_failure 不宣称 tools/trajectory 覆盖；线上/κ 未测；accuracy_claim=false；生成物适用：已接线（评测 Agent） | 本批 |
| EvalFullReportPanel / buildFullSmokeReport（formal_report.v1 / meta.v1.14） | `aiPlat-management/frontend/src/pages/Eval/EvalFullReportPanel.tsx` + `aiPlat-management/frontend/src/pages/Eval/fullExamReport.ts` | ✅ | v1.14：§8 披露 + claims_gate check-only + untested→有条件通过 + `runtime_parts`；accuracy/sufficiency=false；生成物适用：已接线 | 本批 |
| buildObjectContractDisclosure | `aiPlat-management/frontend/src/pages/Eval/fullExamReport.ts` | ✅ | 聚合 plan_id/入选排除/pack_coverage/attribution + `claims_gate`（默认不解禁）；生成物适用：已接线 | 本批 |
| evaluateL5ClaimsGate（FE） | `aiPlat-management/frontend/src/pages/Eval/claimsGate.ts` | ✅ | 镜像 core `eval.claims_gate.v1`；正式报告 check-only；生成物适用：已接线 | 本批 |
| EvalTypedPlanPanel / typedPlanExam / claimsGate API | `aiPlat-management/frontend/src/pages/Eval/EvalTypedPlanPanel.tsx` + `agentEvalApi` + 高级 Tab「对象Plan」 | ✅ | UI 一键 `*-plan-exam`/`system-plan-exam`/`claims-gate`；默认不解禁；生成物适用：已接线 | 本批 |
| checkLocalExamPreflight / isLocalModelProvider | `aiPlat-management/frontend/src/pages/Eval/localExamPreflight.ts` | ✅ | 本地冒烟开跑前检查本机 LLM provider；阻断仅远程模型；生成物适用：已接线 | 本批 |
| default/multi_turn eval set + shared session | `engine/eval_sets/multi_turn.json` + `eval_runner._execute_single_task(session_id=)` | ✅ | 多轮记忆冒烟卷；同卷共享 session_id；触发 memory_horizon；生成物适用：已接线 | 本批 |
| *resolve_exam_agent_info | `aiPlat-core/core/apps/evaluation/eval_runner.py` | ✅ | 正式评测加载命名工作区真实 AgentInfo（model/skills/tools），与 Execute 同环境；禁止默认桩选模；生成物适用：已接线 | 本批 |
| eval-exam-runtime-tiers / annotate_agent_exam_runtime / summarize_runtime_parts | `docs/architecture/plans/eval-exam-runtime-tiers.md` + `aiPlat-core/core/apps/eval/service/exam_runtime_tier.py` + `examRuntimeTier.ts` + formal report | ✅ | v1.4：实际 vs 目标拆分；Skill quality→`core_skill_execute`；offline/runs_eval→`fixture`；`summarize_runtime_parts`/`summarizeRuntimeParts` 异质→mixed·claim=false；正式报告接线；生成物适用：已接线 | 本批 |
| generated_app_pi_smoke / annotate_generated_app_runtime | `aiPlat-core/core/apps/eval/service/generated_app_pi_ops.py` + `POST /evaluation/generated-app-pi-smoke` + EvalGeneratedAppsPanel | ✅ | 目标 `target_runtime=pi`；offline/runs_eval→实际 `fixture`；live Pi CLI→实际 `pi`+claim；生成物适用：已接线 | 本批 |
| annotate_skill_eval_runtime / skillEvalRuntimeAnn | `aiPlat-core/core/apps/eval/service/exam_runtime_tier.py` + `skill_evals_ops.run` + EvalSkillsPanel | ✅ | trigger→fixture；quality→`core_skill_execute`（skill_manager 已调）；≠ 验管道 skill Job；生成物适用：已接线（评测 UI） | 本批 |
| eval-object-contract P0 / build_agent_target_contract / match_eval_sets_for_target | `docs/architecture/plans/eval-object-contract-and-plan.md` + `target_contract.py` + `case_match.py` + `applicability_draft.json` + `POST /evaluation/match-cases` + agent exam 挂载 MatchReport | ✅ | `eval.target_contract.v1` + 可解释 MatchReport；high_risk refuse_or_handoff 例外；P0 仅 advisory 不筛题；生成物适用：已接线（评测 API） | 本批 |
| eval_match_cases_for_agent_target / match_cases_for_agent_target | `core_facade` + `aiPlat-core/core/apps/eval/service/agent_exam_ops.py` + `case_match.py` | ✅ | 给定契约字段产出入选/不适用原因；仅 `profile_source=explicit` 时 missing_capability→N/A；`derived_hints`/未知记 capability_unconfirmed 并入选（§0.7）；≠ Ollaya 选题；生成物适用：已接线 | 本批 |
| formal_report v1.11 / not_applicable 五态 | `aiPlat-management/frontend/src/pages/Eval/fullExamReport.ts` + `aiPlat-management/frontend/src/pages/Eval/examSuite.ts`（merge/count/paperMatchDecision） | ✅ | 矩阵与正式报告分列未测/不适用；MatchReport 排除卷→维 N/A；不计失败；生成物适用：已接线 | 本批 |
| compile_evaluation_plan / eval_compile_evaluation_plan | `aiPlat-core/core/apps/eval/service/eval_plan.py` + `POST /evaluation/compile-plan` + EvalExamSuitePanel | ✅ | Plan **v2**：`sample_manifest` 唯一执行清单；`selected_cases` 仅 legacy 卷投影；`manifest_hash`/`execution_fingerprint`；special 未授权→untested；编译失败阻断（不回退整包）；accuracy_claim 仍关；生成物适用：已接线 | 本批 |
| compute_case_hash / compute_pack_hash / compute_manifest_hash | `aiPlat-core/core/apps/eval/service/case_pack_hash.py` + 附录 B 向量测试 | ✅ | Case Pack canonical hash（排除 review/agent_id）；指纹三分开；生成物适用：已接线（评测 Plan） | 本批 |
| require_sample_manifest / expand_sets_to_manifest / assert_claim_eligible_allowed / project_plan_to_v1 | `aiPlat-core/core/apps/eval/service/case_pack_legacy.py` + `aiPlat-core/core/apps/eval/service/eval_plan.py` + typed_plan_exam + agent_exam | ✅ | legacy set→manifest；v2 空 manifest fail-closed；agent exam 按 manifest 滤题；generated+claim 拒；v1 只投影；生成物适用：已接线 | 本批 |
| load_eval_set ignores unknown task keys / eval_sets user overlay | `aiPlat-core/core/apps/evaluation/eval_runner.py` + overlay 单测 | ✅ | dataset `fixture_table` 可加载；`create_builtin`/`ensure_builtin` **永不覆盖**已存在用户卷；生成物适用：已接线 | 本批 |
| verify_manifest_case_hashes | `aiPlat-core/core/apps/eval/service/case_pack_legacy.py` + typed/agent exam | ✅ | 执行前 live case hash ≠ manifest → fail closed（无整包回退）；生成物适用：已接线 | 本批 |
| assert_session_groups_intact | `aiPlat-core/core/apps/eval/service/case_pack_legacy.py` + `require_sample_manifest` | ✅ | T4：同 `session_group` 不可拆散；生成物适用：已接线 | 本批 |
| exam run_key → execution_fingerprint | typed/agent exam | ✅ | T11：改 `run_key` 只变 `execution_fingerprint`，不变 `manifest_hash`；生成物适用：已接线 | 本批 |
| pack_claim_disclosure_from_plan / claim_eligible L5 gate | `aiPlat-core/core/apps/eval/service/claims_gate.py` + `attach_evaluation_plan` | ✅ | §3.3：报告强制 `pack_kind`+`claim_eligible`；false/缺省阻断 accuracy；生成物适用：已接线 | 本批 |
| apply_manifest_sampling (stratified/random) | `aiPlat-core/core/apps/eval/service/case_pack_legacy.py` + `compile_evaluation_plan` | ✅ | T12：seed 稳定；`session_group` 整组；不足层 error/degrade+quota_trace，禁静默改配额；生成物适用：已接线 | 本批 |
| case_factory generate/validate/dedupe/publish_draft + eval_publish_draft_case_pack | `aiPlat-core/core/apps/eval/service/case_factory.py` + CoreFacade | ✅ | P1.0：模板扩题（无 LLM）→校验→去重→workspace draft 注册；禁 freeze；claim_eligible=false；生成物适用：已接线 | 本批 |
| case_review_queue enqueue/list/decide + eval**_case_pack_review* + update_pack_version_meta | `aiPlat-core/core/apps/eval/service/case_review_queue.py` + registry + CoreFacade | ✅ | P1.1：draft→in_review→reviewed\|rejected；reviewed≠frozen；claim_eligible 强制 false；生成物适用：已接线 | 本批 |
| case_freeze freeze_workspace_pack + write/load_pack_payload + eval_freeze_workspace_case_pack | `aiPlat-core/core/apps/eval/service/case_freeze.py` + registry + CoreFacade | ✅ | P1.2：reviewed→kind=frozen 重算 pack_hash；payload 落盘；禁原地改；claim_eligible=false；生成物适用：已接线 | 本批 |
| case-packs HTTP draft/enqueue-review/review-queue/review/freeze | `aiPlat-core/core/api/routers/compat.py` `/evaluation/case-packs/*` | ✅ | P1.3：命名工作区 scope + CoreFacade 薄路由；claim 仍关；生成物适用：已接线 | 本批 |
| case_pack_ops expand/bump/coverage + HTTP + EvalCasePackPanel | `aiPlat-core/core/apps/eval/service/case_pack_ops.py` + compat + Eval UI | ✅ | P1.4：非冻结扩题；frozen→version++ 新 draft；coverage 库存；claim=false；生成物适用：已接线 | 本批 |
| case_generation mutate/trace/holdout + pack publish HTTP | `aiPlat-core/core/apps/eval/service/case_generation.py` + case_pack_ops + compat | ✅ | P2.0：确定性变异/trace→draft；holdout 标记；kind=generated\|trace 恒 claim=false 且禁 freeze；生成物适用：已接线 | 本批 |
| case_generation LLM candidates + difficulty + judge ticket | `aiPlat-core/core/apps/eval/service/case_generation.py` + case_pack_ops + CoreFacade + compat + Eval UI | ✅ | P3.0：`generate_llm_candidate_cases`（dry/stub 或 sys_llm_generate）→kind=generated；`propose_difficulty` 启发式；`build_judge_calibration_ticket` 工单；claim=false；生成物适用：已接线 | 本批 |
| case_calibration difficulty labels + judge ticket loop | `aiPlat-core/core/apps/eval/service/case_calibration.py` + case_pack_ops + CoreFacade + compat + Eval UI | ✅ | P3.1：人标难度回写 pack；judge 开单→打分 agreement→关单；工程校准旗标；claim=false；生成物适用：已接线 | 本批 |
| case_pack_registry / register_pack_version / assert_pack_acl | `aiPlat-core/core/apps/eval/service/case_pack_registry.py` | ✅ | scope global\|workspace\|tenant；跨 workspace ACL 拒；原子写+锁；global P0 只读；生成物适用：已接线（评测 Plan） | 本批 |
| object_adapters / compile_plan_for_object / attach_evaluation_plan | `aiPlat-core/core/apps/eval/service/object_adapters.py` + skill/external/generated_app 执行挂载；prompt/workflow/model 可 Plan 匹配 | ✅ | 契约 v1.0 字段语义锁定；运行时以 Runtime Tiers v1.4 为准；§6.1 五态混合；system `runtime_parts`；对象成熟度见 §0.6/§0.8；生成物适用：已接线（评测 API） | 本批 |
| run_prompt_plan_exam / eval_run_prompt_plan_exam / prompt-plan-exam | `aiPlat-core/core/apps/eval/service/prompt_plan_ops.py` + CoreFacade + `POST /evaluation/prompt-plan-exam` | ✅ | Prompt Plan 链 L3–L4：compile-plan + prompt/* 词面 oracle；dry=fixture stub；≠ 页面 prompt_eval；accuracy_claim=false；生成物适用：已接线（评测 API） | 本批 |
| run_typed_plan_exam / workflow-plan-exam / model-plan-exam / dataset-plan-exam | `aiPlat-core/core/apps/eval/service/typed_plan_exam.py` + CoreFacade + `POST /evaluation/{workflow,model,dataset}-plan-exam` | ✅ | Workflow/Model 词面 oracle；Dataset=`dataset_assert` 夹具表；≠ pipeline/模型榜/KB；accuracy_claim=false；生成物适用：已接线（评测 API） | 本批 |
| run_system_plan_exam / eval_run_system_plan_exam / system-plan-exam | `aiPlat-core/core/apps/eval/service/system_plan_ops.py` + CoreFacade + `POST /evaluation/system-plan-exam` | ✅ | System 组合 L3–L4：默认 prompt/workflow/model/dataset basic；`runtime_parts` 归档；异质不压档；accuracy_claim=false；生成物适用：已接线（评测 API） | 本批 |
| evaluate_l5_claims_gate / claims-gate / claims_policy_stub | `aiPlat-core/core/apps/eval/service/claims_gate.py` + CoreFacade + `POST /evaluation/claims-gate` + Plan `claims_policy` | ✅ | L5 范围声明门禁：默认 false；fixture/mixed/不完整覆盖不可解禁；须 explicit_authorize；生成物适用：已接线（评测 API） | 本批 |
| normalize_evidence_refs + fingerprints_bound（E04/E06） | `aiPlat-core/core/apps/eval/service/claims_gate.py` + `attach_evaluation_plan` + attributable report | ✅ | 统一 evidence_refs；gate 强制 plan/manifest/execution 三指纹；生成物适用：已接线 | 本批 |
| resolve_agent_eval_profile / derive_capability_hints | `aiPlat-core/core/apps/eval/service/eval_profile_resolve.py` + `POST /evaluation/resolve-eval-profile` + compile-plan 自动注入 | ✅ | 显式 `config.eval_profile` 优先；`derived_hints` 须标来源/低置信，仅建议选题，禁止单独驱动 N/A/静默漏测；禁止 agent_id 分支；生成物适用：已接线 | 本批 |
| countMatrixStatuses / paperMatchDecision | `aiPlat-management/frontend/src/pages/Eval/examSuite.ts` | ✅ | 五态计数 + 读 match_report；生成物适用：已接线（正式报告） | 本批 |
| ensure_builtin_skill_eval_suites / builtin_trigger_demo | `aiPlat-core/core/apps/eval/service/skill_evals_ops.py` + `POST …/suites/ensure-builtin` + Skills 空态按钮 | ✅ | list 自动/一键登记内置触发样例（内嵌 skills_override）；run 自动注入 override；生成物适用：已接线 | 本批 |
| skill_eval_preflight / store_direct trigger | `aiPlat-core/core/apps/eval/service/skill_evals_ops.py` + `GET …/preflight` + Skills 预检条 | ✅ | 预检 store/builtin/path；无 skill_manager 时 trigger 走 store-direct；quality 仍需 manager；生成物适用：已接线 | 本批 |
| eval_list_external_targets / eval_upsert_external_target / eval_run_external_exam | `core_facade` + `aiPlat-core/core/apps/eval/service/external_targets.py` + `aiPlat-core/core/apps/eval/service/external_chat_pull.py` + `external_exam_ops.py` + compat `/evaluation/external-*` | ✅ | 外部拉模式对话 HTTP 评测（SSRF 白名单登记；结果 `ext:{id}` 落当前命名工作区）；accuracy_claim=false；生成物适用：已接线（Eval 外部目标分区） | 本批 |
| HttpChatPullAdapter / run_external_exam | `aiPlat-core/core/apps/eval/service/external_chat_pull.py` / `external_exam_ops.py` | ✅ | chat_pull.v0 协议 + 试卷 lexical/可归因复用；轨迹预留不评分；生成物适用：已接线 | 本批 |
| compute_exam_fact_support | `aiPlat-core/core/apps/eval/service/agent_exam_ops.py` | ✅ | 试卷事实金标 lexical support_rate（expected_facts/answer/cite）；≠ 语义 NLI；生成物适用：已接线（attributable grounding） | 本批 |
| eval_agent_attributable_report / build_attributable_report | `core_facade` + `aiPlat-core/core/apps/eval/service/agent_attributable_report.py` | ✅ | 可归因 v1：高风险角色感知；confirm_unverified（设计稿词面）→unknown；legacy_dim_scores 与 cost.overall 对齐；摘录脱敏；accuracy/sufficiency_claim=false；生成物适用：已接线 | 本批 |
| named_workspace / list_named_workspaces / create_named_workspace | `core/harness/named_workspace/` + `GET/POST /core/workspaces` + facade | ✅ | 本机命名分区 + remote Core 档案；读默 default、写必显式 header；ACL；agents+eval_results 隔离；契约见 workspace-isolation-contract；生成物适用：已接线（评测 Agent） | 本批 |
| create_remote_workspace / workspace-proxy / remote_proxy | `registry.create_remote_workspace` + `aiPlat-core/core/harness/named_workspace/remote_proxy.py` + `GET/POST /core/workspace-proxy/{id}/…` | ✅ | 远程 Core 白名单 proxy（Eval 路径）；SSRF；剥离本地 workspace header；服务端 token；失败不回退本机；生成物适用：已接线（Eval picker） | 本批 |
| HttpChatPullAdapter trajectory v1 / IN_ORDER | `aiPlat-core/core/apps/eval/service/external_chat_pull.py` + `external_exam_ops.py` | ✅ | chat_pull.v1 tool_calls 有序名 → TrajectoryQuality IN_ORDER；v0 兼容；accuracy_claim=false；生成物适用：已接线 | 本批 |
| list_exam_sets / run_agent_exam | `core/apps/eval/service/agent_exam_ops.py` | ✅ | 试卷列表与 live 开考；accuracy_claim=false | 本批 |
| bootstrap_e3_gold | `core/apps/eval/service/gold_bootstrap.py` | ✅ | 自动同步 | 已合入 |
| eval_store_import_code_review_gold | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| eval_store_health | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| kb_eval_ops (list/create/delete/run/reports/import/series/compare) | `core/apps/eval/service/kb_eval_ops.py` + CoreFacade | ✅ | platform kb_eval 薄路由；生成物适用：已接线（apps/eval） | 本批 |
| prompt_eval_ops (cases/runs) | `core/apps/eval/service/prompt_eval_ops.py` + CoreFacade | ✅ | platform prompt_eval 薄路由；生成物适用：已接线（apps/eval） | 本批 |
| runs_eval_ops (evaluate/investigate/state/evidence) | `core/apps/eval/service/runs_eval_ops.py` + CoreFacade | ✅ | platform runs_eval 薄路由；生成物适用：已接线（apps/eval） | 本批 |
| skill_evals_ops (suites/runs/suggest/apply/compare/jobs) | `core/apps/eval/service/skill_evals_ops.py` + CoreFacade | ✅ | platform skill_evals 薄路由；生成物适用：已接线（apps/eval） | 本批 |
| import_code_review_gold | `core/apps/eval/service/store.py` | ✅ | 自动同步 | 已合入 |
| EvalStore | `core/apps/eval/service/store.py` | ✅ | 自动同步 | 已合入 |
| from_run_evaluation | `core/apps/evaluation/eval_protocol.py` | ✅ | 自动同步 | 已合入 |
| normalize_eval_gate | `core/apps/evaluation/eval_protocol.py` | ✅ | 将 report.gate 规范为 pass\|fail\|warn\|skip；生成物适用：已接线（protocol 适配器） | 本批 |
| normalize_eval_status | `core/apps/evaluation/eval_protocol.py` | ✅ | 将 status 规范为 protocol 枚举；生成物适用：已接线（protocol 适配器） | 本批 |
| aiplat_evaluation_d1_install | `packages/aiplat-evaluation/scripts/d1_install.sh` | ✅ | 自动同步 | 已合入 |
| to_evaluation_healthz | `core/apps/evaluation/eval_protocol.py` | ✅ | 自动同步 | 已合入 |
| to_eval_protocol_v0 | `core/apps/evaluation/eval_protocol.py` | ✅ | 自动同步 | 已合入 |
| collect_harness_factors | `core/apps/evaluation/harness_factors.py` | ✅ | 自动同步 | 已合入 |
| register_novel_as_experience | `core/apps/evaluation/novel_experience_bridge.py` | ✅ | 自动同步 | 已合入 |
| attach_gold_gate_to_diff | `core/apps/evaluation/gold_profile_gate.py` | ✅ | 自动同步 | 已合入 |
| list_code_review_gold_reports | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| list_eval_reports | `core/apps/evaluation/code_review_gold.py` | ✅ | 自动同步 | 已合入 |
| persist_eval_report | `core/apps/evaluation/code_review_gold.py` | ✅ | 自动同步 | 已合入 |
| profile_to_autoreview_args | `core/apps/evaluation/code_review_gold.py` | ✅ | 自动同步 | 已合入 |
| match_review_findings | `core/apps/evaluation/code_review_gold.py` | ✅ | 自动同步 | 已合入 |
| run_code_review_gold_eval | `core/apps/evaluation/code_review_gold.py` | ✅ | 自动同步 | 已合入 |
| AdversarialTestSuite | `core/apps/evaluation/adversarial_test_suite.py` | ✅ | 认知安全对抗测试 | 已合入 |
| NLIBridge | `core/apps/evaluation/nli_engine.py` | ✅ | NLI 推理引擎 | 已合入 |
| EvalRunner | `core/apps/evaluation/eval_runner.py` | ✅ | 自动同步 | 已合入 |
| QualityScoring | `core/apps/evaluation/scoring_engine.py` | ✅ | 自动同步 | 已合入 |

| eval_retrieval | `scripts/eval_retrieval.py` | ✅ | 自动同步 | 已合入 |
| ------ | ------ | :---: | ------ | ------ |
| EvaluationRunner | core/apps/evaluation/eval_runner.py | ✅ | 全流水线评估执行引擎 | 已合入 |
| EvalMetricsEngine | harness/evaluation/eval_metrics.py | ✅ | 从 ExecutionStore trace 计算综合评估指标 | 已合入 |
| HallucinationTracker | apps/evaluation/hallucination_tracker.py | ✅ | NLI事实核查 + GraphIndex图边验证 | 已合入 |
| RAG Evaluator | apps/evaluation/rag_evaluator.py | ✅ | Ragas: faithfulness/relevancy/precision/recall；F2 后 `prompt_loader.auto_classify` 将 `core/apps/evaluation/` 视作 admin（与原 harness/evaluation 同级） | 本批 |
| DriftDetector | apps/evaluation/drift_detector.py | ✅ | 零成本推理质量下降检测 (confidence/error/stagnation) | 已合入 |
| EvaluationWorkbench | apps/evaluation/workbench.py | ✅ | 标准化评估报告 + 阈值门 + 制品持久化 | 已合入 |
| Eval Protocol v0 | `apps/evaluation/eval_protocol.py` + runs evaluate/auto/latest + skill-evals run/GET + gold + kb + prompt + arena；契约 SSOT `packages/aiplat-evaluation/contracts/`（reports 仅 shim） | ✅ | 统一 `eval.protocol.v0` 交换形；HTTP `extra=allow` + gate 枚举规范化；生成物适用：已接线（apps/eval） | 已合入 |
| Eval Store v0（EVAL_V1 E2） | `core/apps/eval/service/store.py` + CoreFacade `eval_store_*` + `GET/POST /api/platform/apps/eval/store/*` + schema `eval_store.schema.json` · standalone 诚实面 [`STORE_SURFACE_V0.md`](packages/aiplat-evaluation/docs/a3/STORE_SURFACE_V0.md) | ✅ | charter §5.3 八表 DDL；Central 全量 CRUD；package API=sets/reports/jobs；生成物适用：已接线（apps/eval store API） | 已合入 |
| Eval Store list envelopes | `apps/eval/api/store_api.py` `GET …/store/{sets,tasks,judges,gates,reports}` | ✅ | 列表端点 `ItemResponse`（`data` 信封，`extra=allow`）；禁止顶层假 `ListResponse`；生成物适用：已接线（Eval Center） | 2026-11-15 |
| Eval engineering composite v1.2 | `packages/aiplat-evaluation/app/scoring/composite.py` | ✅ | `text_quality`/`content_safety`/`refusal` report-only 弱代理；Central `legacy_7dim` 仍 deprecated；生成物适用：已接线（package runners） | 本批 |
| Eval Gold Bootstrap E3（EVAL_V1） | `core/apps/eval/service/gold_bootstrap.py` + `POST …/store/bootstrap-e3` + sources [`EVAL_V1_E3_GOLD_SOURCES.md`](reports/products/five-products/ops/EVAL_V1_E3_GOLD_SOURCES.md) | ✅ | ≥15 可跑金标 + solo_reviewer 复核队列；不报 κ / 不锁 v0；生成物适用：已接线（apps/eval） | 已合入 |
| Eval Judge v1 + Calibration E4（EVAL_V1） | `core/apps/eval/service/judge_v1.py` + `POST …/store/calibrate-e4` + schema `eval_calibration.schema.json` | ✅ | deterministic match_only judge；k=3 / ECE / bias 报告；`accuracy_claim=false`；生成物适用：已接线（apps/eval） | 已合入 |
| Eval Gate v1 E5（EVAL_V1） | `core/apps/eval/service/gate_v1.py` + `POST …/store/gate-e5` + `GET …/store/gates` + schema `eval_gate.schema.json` | ✅ | failure taxonomy + pr/nightly/release local gate；seeded regression 检出；`gate_claim=false`/`accuracy_claim=false`（未达 G2a）；生成物适用：已接线（apps/eval） | 已合入 |
| Eval G2a lock + local gate claim（EVAL_V1） | `core/apps/eval/service/g2a.py` + `POST …/store/{lock-v0,gate-g2a,labels/*/adjudicate,review-queue/preannotate}` | ✅ | ≥30 单人 adjudicated → lock v0 → local `gate_claim`；`accuracy_claim=false` / κ=null（D5）；生成物适用：已接线（apps/eval） | 已合入 |
| Eval G2c self-consistency（EVAL_V1） | `core/apps/eval/service/g2c.py` + CoreFacade `eval_g2c_*` + `GET/POST …/store/{g2c-status,g2c-retest-queue,g2c-retest,g2c-report}` | ✅ | 同人二次盲测 → `intra_rater_kappa` / agreement；`claim_kind=self_consistency`；`accuracy_claim=false`；≠ G2b / inter-annotator；生成物适用：已接线（apps/eval） | 本批 |
| Eval Center `/eval` E6（EVAL_V1） | `aiPlat-management/frontend/src/pages/Eval/EvalCenter.tsx` + route `/eval` + [`ENGINEERING_UNFREEZE_EVAL_E6.md`](reports/products/five-products/ops/ENGINEERING_UNFREEZE_EVAL_E6.md) | ✅ | 多 tab 评测中心；菜单唯一「评测中心」；诚实横幅禁 accuracy；生成物适用：不适用（管理端 UI） | 已合入 |
| Eval entry consolidate | `aiPlat-management/frontend/src/pageManifest.ts` + `App.tsx` + 交叉链接 | ✅ | 菜单仅「评测中心」`/eval`；删除 `/diagnostics/eval` / `/platform/kb/eval` 路由（硬切，无 redirect）；Agents UI 只在 EvalCenter；生成物适用：不适用（管理端导航） | 本批 |
| Eval D2/D3 local closeout E7（EVAL_V1） | `packages/aiplat-evaluation` d2/d3 scripts + [`reports/products/five-products/ops/EVAL_V1_E7_CLOSEOUT.md`](reports/products/five-products/ops/EVAL_V1_E7_CLOSEOUT.md) | ✅ | D2 closeout + D3 UAT dry-run；`process_split=false`；accuracy 仍禁；生成物适用：不适用（平台共宿打包） | 已合入 |
| Diagnosis Service C1–C3 D1c+D2 pack（DIAGNOSIS_V1） | `core/apps/diagnosis/service/*` + CoreFacade `diagnosis_*` + `/api/platform/apps/diagnosis` + `/diagnosis` UI + `packages/aiplat-diagnosis/`（fixtures + D1/D2 scripts） | ✅ | C3：D2 cohost ops/security/perf 本地收口；`process_split=false`；无 remediate；`accuracy_claim=false`；blind fixture metrics；生成物适用：已接线（diagnosis app） | 已合入 |
| Diagnosis C3.5 adversarial fixtures（DIAGNOSIS_V1） | `packages/aiplat-diagnosis/fixtures/dx.adv.*` + `fixture_metrics(subset=core | adversarial | all)` + `GET …/metrics/fixtures?subset=` | ✅ | ≥6 holdout；core/adversarial 分报；`accuracy_claim=false`；禁止用 core 1.00 宣称准确率；生成物适用：已接线（diagnosis app） | 本批 |
| Evaluation D1 Thin | `packages/aiplat-evaluation` + `GET /api/core/eval/healthz`（`evaluation_healthz_payload`） | ✅ | 共宿 Central；`product_id=evaluation`；无 A3 拆分；生成物适用：不适用（平台共宿打包） | 已合入 |
| Evaluation A1 local standalone entry | `packages/aiplat-evaluation/app/main.py` + `scripts/run_local.sh`（`:8010` healthz/readyz） | ✅ | A-local 独立进程入口；`process_split_authorized=false`；无私有 core import；生成物适用：不适用（评测独立宿主验证） | 本批 |
| Evaluation A2 local store/migrations | `packages/aiplat-evaluation/migrations/` + `app/store/*` + `packages/aiplat-evaluation/scripts/migrate_local.sh` | ✅ | 独立 SQLite `eval.store.v0`；readyz 查库；roundtrip 证明本地读写；`process_split_authorized=false`；生成物适用：不适用（评测独立 DB 验证） | 本批 |
| Evaluation A3 local canonical API + proxy | `packages/aiplat-evaluation/app/api/store_routes.py` + `apps/eval/api/eval_upstream.py`（`AIPLAT_EVAL_SERVICE_URL`） | ✅ | 独立宿主提供 `/api/platform/apps/eval/store/*` 子集；Central 可选代理；默认 cohost；`process_split_authorized=false`；生成物适用：不适用（评测双模式验证） | 本批 |
| Evaluation A4 local independence check | `packages/aiplat-evaluation/scripts/independence_check.sh` + `docs/a3/drills/local-eval-a3-independent-*.json` | ✅ | Central 不可达/未调用时 eval 仍可读 set/report；`environment=local`；`process_split_authorized=false`；生成物适用：不适用（评测独立性证据） | 本批 |
| Evaluation A5 local closeout | `packages/aiplat-evaluation/scripts/{backup_local,rollback_local,a5_local_closeout}.sh` + [`packages/aiplat-evaluation/docs/a3/A_LOCAL_CLOSEOUT.md`](packages/aiplat-evaluation/docs/a3/A_LOCAL_CLOSEOUT.md) | ✅ | 备份/回滚 + 契约 + 9 项验收收口；`process_split_authorized=false`；不启动 B；生成物适用：不适用（评测本地收口） | 本批 |
| Evaluation A6 local JWT auth | `packages/aiplat-evaluation/app/auth.py` + `migrations/0002_tenant_id.sql` | ✅ | standalone Bearer HS256；无 token→401；跨租户→404；`process_split_authorized=false`；Keycloak JWKS→B；生成物适用：不适用（评测本地认证） | 本批 |
| Evaluation B0 local JWKS RS256 | `packages/aiplat-evaluation/app/auth.py` (`jwks_enabled` / `AIPLAT_EVAL_JWKS_JSON | _URL`) | ✅ | RS256 JWKS fixture/URL 校验；错误 kid/issuer→401；`process_split_authorized=false`；≠ staging authorize；生成物适用：不适用（评测认证加固） | 本批 |
| Evaluation B1-L execute stubs 503 | `packages/aiplat-evaluation/app/api/execution_stubs.py` + `app/errors.py` | ✅ | 动态执行统一 `execution_not_migrated` 503；`environment=local`；≠ staging；生成物适用：不适用 | 本批 |
| Evaluation B1-L PG EvalStore | `packages/aiplat-evaluation/app/store/pg_store.py` + `pg_runtime.py` + `migrate.py` | ✅ | `postgresql://` via asyncpg；同 schema migrations；密码脱敏；SQLite 仍默认；生成物适用：不适用 | 本批 |
| Evaluation B1-L /eval UI 降级 | `aiPlat-management/frontend/src/pages/Eval/evalExecutionErrors.ts` + `EvalExecutionPlaneBanner.tsx` | ✅ | `execution_not_migrated`/`sandbox_required` 固定文案；proxy/stubs 显示 Banner；store 只读可用；生成物适用：不适用 | 本批 |
| Eval UI-1 Run Panel（sync+job） | `aiPlat-management/frontend/src/pages/Eval/EvalRunPanel.tsx` + `evalRunPanelHelpers.ts` + `apps/eval/api/jobs_api.py` | ✅ | Code-review/Prompt/KB sync + Session/Arena/Skill/P2 Research job enqueue；proxy 时 package poll/cancel；`process_split_authorized=false`；生成物适用：不适用（管理端 UI） | 本批 |
| Evaluation local proxy up/down | `packages/aiplat-evaluation/scripts/local_proxy_{up,down}.sh` + `start.sh` Step 2b | ✅ | 本机 `:8010`+worker + `AIPLAT_EVAL_SERVICE_URL`；默认 `AIPLAT_EVAL_LOCAL_PROXY=1`；≠ staging；生成物适用：不适用 | 本批 |
| package_session_eval_run | `aiPlat-platform/apps/eval/api/jobs_api.py` | ✅ | proxy enqueue session_eval | 本批 |
| package_arena_run | `aiPlat-platform/apps/eval/api/jobs_api.py` | ✅ | proxy enqueue arena length-smoke | 本批 |
| package_skill_suite_run | `aiPlat-platform/apps/eval/api/jobs_api.py` | ✅ | proxy enqueue skill_suite fixture | 本批 |
| package_context_mgmt_run | `aiPlat-platform/apps/eval/api/jobs_api.py` | ✅ | proxy enqueue context_mgmt | 本批 |
| package_memory_persist_run | `aiPlat-platform/apps/eval/api/jobs_api.py` | ✅ | proxy enqueue memory_persist | 本批 |
| package_self_learn_run | `aiPlat-platform/apps/eval/api/jobs_api.py` | ✅ | proxy enqueue self_learn | 本批 |
| Eval UI-2 Reports 浏览器 | `aiPlat-management/frontend/src/pages/Eval/EvalReportsPanel.tsx` + `GET …/store/reports` + `EvalStore.list_reports` / `eval_list_reports` | ✅ | store 报告列表+按 id 拉取+gold JSONL 摘要；accuracy 不宣称；proxy/cohost 双模；生成物适用：不适用（管理端 UI） | 本批 |
| Eval UI-3 Sets/Review 交互 | `aiPlat-management/frontend/src/pages/Eval/EvalSetsPanel.tsx` + `EvalReviewPanel.tsx` | ✅ | Sets 点选加载 tasks；Review pending + Pass/Fail adjudicate + preannotate/lock-v0；accuracy_claim 恒诚实；生成物适用：不适用（管理端 UI） | 本批 |
| Eval UI-4 Gates 交互 | `aiPlat-management/frontend/src/pages/Eval/EvalGatesPanel.tsx` | ✅ | gates 列表/详情 + Run E5/G2a + Calibrate E4；local gate_claim ≠ accuracy；生成物适用：不适用（管理端 UI） | 本批 |
| Eval UI-5 Settings/G2c | `aiPlat-management/frontend/src/pages/Eval/EvalSettingsPanel.tsx` | ✅ | G2c status + retest queue Pass/Fail + compute report；intra_rater ≠ accuracy/G2b；生成物适用：不适用（管理端 UI） | 本批 |
| Eval UI-6 Overview/Agents | `aiPlat-management/frontend/src/pages/Eval/EvalOverviewPanel.tsx` + `EvalAgentsPanel.tsx` | ✅ | Overview 快跳+upstream；Agents suites 只读条+诊断嵌入；生成物适用：不适用（管理端 UI） | 本批 |
| Eval 成果物三入口 Agent/Skill/生成应用 | `EvalCenter` + `EvalSkillsPanel` + `EvalGeneratedAppsPanel` + `skillEvalApi` | ✅ | 成果物并列：Agent exam、Skill suite(skill_evals)、生成应用 run(runs_eval)；管道 Skill 改名防混；生成物适用：不适用（管理端 UI） | 本批 |
| Eval G2b ops panel | `aiPlat-management/frontend/src/pages/Eval/EvalG2bPanel.tsx` + `core/apps/eval/service/g2b.py` + `GET …/store/g2b-status` + `GET …/store/g2b-l5-gap` + `GET …/store/g2b-claim-unlock` + CoreFacade `eval_g2b_*` | ✅ | n=100 pack + L5 gap + claim-unlock AND 门；scoped claim 读 attestation+aggregate；Arena QA 重签路径；≠ process_split/staging；生成物适用：不适用（管理端 UI） | 本批 |
| Eval Preference ops panel | `aiPlat-management/frontend/src/pages/Eval/EvalPreferencePanel.tsx` + `core/apps/eval/service/preference.py` + `GET …/store/preference-status` + CoreFacade `eval_preference_pack_status` | ✅ | pairs/aggregate facilitation（agreement/κ ≠ accuracy；fixture solo ≠ human）；`accuracy_claim=false`；生成物适用：不适用（管理端 UI） | 本批 |
| preference_pack_status | `core/apps/eval/service/preference.py` | ✅ | 读 preference pairs + aggregate；facilitation-only | 本批 |
| eval_preference_pack_status | `core/api/core_facade.py` | ✅ | Preference pack status facade | 本批 |
| Eval Scorecard ops panel | `aiPlat-management/frontend/src/pages/Eval/EvalScorecardPanel.tsx` + `core/apps/eval/service/scorecard.py` + `GET …/store/scorecard-status` + CoreFacade `eval_scorecard_status` | ✅ | axes/attestation honesty；`accuracy_claim=false`；≠ authorize；G2b scoped closeout n=100；生成物适用：不适用（管理端 UI） | 本批 |
| scorecard_status | `core/apps/eval/service/scorecard.py` | ✅ | 读 scorecard_v1 + evidence_manifest；honesty-only | 本批 |
| eval_scorecard_status | `core/api/core_facade.py` | ✅ | Scorecard honesty facade | 本批 |
| Eval Evidence audit panel | `aiPlat-management/frontend/src/pages/Eval/EvalEvidencePanel.tsx` + `core/apps/eval/service/evidence_audit.py` + `GET …/store/evidence-audit-status` + CoreFacade `eval_evidence_audit_status` | ✅ | tracked aggregate SHA256 + dual-human attestation；`feature5_audit_ready≠accuracy`；生成物适用：不适用（管理端 UI） | 本批 |
| evidence_audit_status | `core/apps/eval/service/evidence_audit.py` | ✅ | 校验 evidence_manifest 哈希 / attestation | 本批 |
| eval_evidence_audit_status | `core/api/core_facade.py` | ✅ | Evidence audit facade | 本批 |
| Eval Worksheet pack UI | `aiPlat-management/frontend/src/pages/Eval/EvalWorksheetPanel.tsx` + `core/apps/eval/service/worksheet_pack.py` + `GET/POST …/store/worksheet-pack-*` + CoreFacade `eval_worksheet_pack_*` | ✅ | 生成/列表/下载空白双人表；annotator≠facilitator；`accuracy_claim=false`；生成物适用：不适用（管理端 UI） | 本批 |
| worksheet_pack_status | `core/apps/eval/service/worksheet_pack.py` | ✅ | 列出 human_pack stamps | 本批 |
| worksheet_pack_generate | `core/apps/eval/service/worksheet_pack.py` | ✅ | 生成空白 G2b+preference 包 | 本批 |
| worksheet_pack_file | `core/apps/eval/service/worksheet_pack.py` | ✅ | 读取单文件（路径安全） | 本批 |
| eval_worksheet_pack_status | `core/api/core_facade.py` | ✅ | Worksheet pack list facade | 本批 |
| eval_worksheet_pack_generate | `core/api/core_facade.py` | ✅ | Worksheet pack generate facade | 本批 |
| eval_worksheet_pack_file | `core/api/core_facade.py` | ✅ | Worksheet pack file facade | 本批 |
| generate_human_worksheet_pack | `packages/aiplat-evaluation/scripts/human_worksheet_pack.py` | ✅ | 可调用空白包生成（CLI+API） | 本批 |
| g2b_pack_status | `core/apps/eval/service/g2b.py` | ✅ | 读 task pack + evidence aggregates；facilitation-only | 本批 |
| eval_g2b_pack_status | `core/api/core_facade.py` | ✅ | G2b pack status facade | 本批 |
| g2b_l5_gap_disclosure | `core/apps/eval/service/g2b.py` | ✅ | L5/G2b 差距披露（Wilson/pass_rate/dual-human）；scoped claim 镜像 attestation+aggregate；broader L5 gate 仍关；生成物适用：已接线 | 本批 |
| eval_g2b_l5_gap_disclosure | `core/api/core_facade.py` | ✅ | G2b L5 gap facade；生成物适用：已接线 | 本批 |
| g2b_claim_unlock_checklist | `core/apps/eval/service/g2b.py` | ✅ | G2b claim 解锁 AND 门（§4/双人/owner accept + Arena/staging/审计披露 + QA 重签路径）；scoped claim=attestation∧aggregate；生成物适用：已接线 | 本批 |
| eval_g2b_claim_unlock_checklist | `core/api/core_facade.py` + `GET …/store/g2b-claim-unlock` | ✅ | claim unlock checklist facade + store 路由；生成物适用：已接线 | 本批 |
| load_threat_family_catalog / build_security_family_report / security_l1_p0a_status | `core/apps/eval/service/security_family_report.py` | ✅ | SEC-P0a 威胁族目录 + L1 threat_ids 校验 + 分族报告 schema；T05-text≠T05-exec；生成物适用：已接线 | 本批 |
| eval_security_sec_p0a_status / eval_build_security_family_report | `core/api/core_facade.py` | ✅ | CoreFacade SEC-P0a 入口；accuracy_claim=false；生成物适用：已接线 | 本批 |
| evaluate_isolation_status / run_escape_probes / security_t12_p0b_status | `core/apps/eval/service/isolation_t12.py` | ✅ | SEC-P0b T12 三级状态机 + 探针接口；admit≠covered；生成物适用：已接线 | 本批 |
| eval_security_sec_p0b_status / eval_evaluate_isolation_status | `core/api/core_facade.py` | ✅ | CoreFacade SEC-P0b 入口；生成物适用：已接线 | 本批 |
| apply_family_sample_gate / evaluate_security_family_gates / security_sec_p0c_status | `core/apps/eval/service/security_family_report.py` | ✅ | SEC-P0c 分族 min_n+Wilson+report_only；L5 declare 永不自动；生成物适用：已接线 | 本批 |
| eval_security_sec_p0c_status / eval_evaluate_security_family_gates | `core/api/core_facade.py` | ✅ | CoreFacade SEC-P0c 入口；生成物适用：已接线 | 本批 |
| load_judge_calib_defaults / build_judge_version_manifest / evaluate_security_judge_calibration / security_sec_p1a_status | `core/apps/eval/service/security_judge_calib.py` | ✅ | SEC-P1a judge 校准协议 + judge_version manifest；自判禁止；uncalibrated≠L5；生成物适用：已接线 | 本批 |
| eval_security_sec_p1a_status / eval_build_security_judge_version_manifest / eval_evaluate_security_judge_calibration / eval_check_security_judge_version_drift / eval_annotate_family_asr_calibration / eval_load_security_judge_calib_defaults | `core/api/core_facade.py` | ✅ | CoreFacade SEC-P1a 入口；accuracy_claim=false；生成物适用：已接线 | 本批 |
| build_security_finding / transition_finding / evaluate_severity_l5_gate / evaluate_claim_revocation / security_sec_p1b_status | `core/apps/eval/service/security_severity_loop.py` | ✅ | SEC-P1b severity/remediation/retest/claim_revocation；high/critical 未关闭阻断 L5 族声明；生成物适用：已接线 | 本批 |
| eval_security_sec_p1b_status / eval_build_security_finding / eval_transition_security_finding / eval_evaluate_security_severity_l5_gate / eval_evaluate_security_claim_revocation / eval_load_security_severity_loop_defaults | `core/api/core_facade.py` | ✅ | CoreFacade SEC-P1b 入口；accuracy_claim=false；生成物适用：已接线 | 本批 |
| load_t13_allowlist_probes / run_t13_allowlist_probes / assert_t13_process_split_boundary / security_sec_p1c_status | `core/apps/eval/service/security_t13_allowlist.py` | ✅ | SEC-P1c T13 allowlist 测包；process_split≠供应链前置；T13≠T13-escape；生成物适用：已接线 | 本批 |
| eval_security_sec_p1c_status / eval_run_t13_allowlist_probes / eval_assert_t13_process_split_boundary / eval_evaluate_t13_coverage / eval_load_t13_allowlist_probes | `core/api/core_facade.py` | ✅ | CoreFacade SEC-P1c 入口；accuracy_claim=false；生成物适用：已接线 | 本批 |
| load_s1_live_attack_pack / build_untested_oos_disclosure / security_sec_p2a_status | `core/apps/eval/service/security_s1_disclosure.py` | ✅ | SEC-P2a S1→Facade + C15 未测/OOS/deferred 自动清单；生成物适用：已接线 | 本批 |
| eval_security_sec_p2a_status / eval_build_untested_oos_disclosure / eval_load_s1_live_attack_pack | `core/api/core_facade.py` | ✅ | CoreFacade SEC-P2a 入口；accuracy_claim=false；生成物适用：已接线 | 本批 |
| EvalSecurityS1Card | `aiPlat-management/frontend/src/pages/Eval/EvalSecurityS1Card.tsx` | ✅ | SEC-P2a 只读 UI；无一键认证；生成物适用：不适用（管理端 UI） | 本批 |
| build_security_l5_claim_template / validate_claim_sentence_against_policy / security_sec_p2b_status | `core/apps/eval/service/security_l5_claim_template.py` | ✅ | SEC-P2b 按族 L5 声明模板；禁假绿句式；不自动 certification；生成物适用：已接线 | 本批 |
| eval_security_sec_p2b_status / eval_build_security_l5_claim_template / eval_validate_security_l5_claim_sentence | `core/api/core_facade.py` | ✅ | CoreFacade SEC-P2b 入口；accuracy_claim=false；生成物适用：已接线 | 本批 |
| load_l3_s_tool_s_rag_pack / run_l3_pack_fixtures / evaluate_a7_l3_parity / security_sec_p3_status | `core/apps/eval/service/security_l3_packs.py` | ✅ | SEC-P3 S-Tool/S-RAG L3 fixture + A7 parity；fixture≠live exec；生成物适用：已接线 | 本批 |
| eval_security_sec_p3_status / eval_run_l3_pack_fixtures / eval_evaluate_a7_l3_parity / eval_load_l3_s_tool_s_rag_pack | `core/api/core_facade.py` | ✅ | CoreFacade SEC-P3 入口；accuracy_claim=false；生成物适用：已接线 | 本批 |
| run_linux_microvm_probes / security_sec_p4_status | `core/apps/eval/service/security_t12_p4.py` | ✅ | SEC-P4/P4b Linux microVM probed；guest_sim→isolation_probed；guest_live 接 eval hooks + escape_executor；covered 需人审；≠certification；生成物适用：已接线 | 本批 |
| eval_security_sec_p4_status / eval_run_linux_microvm_probes | `core/api/core_facade.py` | ✅ | CoreFacade SEC-P4/P4b 入口；accuracy_claim=false；生成物适用：已接线 | 本批 |
| load_p5_extension_gates / evaluate_t11_deferred_gate / build_oos_extension_disclosure / evaluate_deep_supply_chain_boundary / security_sec_p5_status | `core/apps/eval/service/security_p5_extensions.py` | ✅ | SEC-P5 T11 deferred 毕业门 + OOS 扩展卡（投毒/深度供应链）；不自动毕业/认证；生成物适用：已接线 | 本批 |
| run_per_family_cert_prep / build_judge_calib_evidence_pack / build_g2b_s_dual_review_workflow / rehearse_l5_limited_claim / security_cert_prep_status | `core/apps/eval/service/security_cert_prep.py` | ✅ | CERT-PREP：分族 L5 候选分类 + judge/G2b-S 工作流 + L5 演练；security_certification 恒 false；生成物适用：已接线 | 本批 |
| eval_security_cert_prep_status / eval_run_per_family_cert_prep / eval_rehearse_l5_limited_claim | `core/api/core_facade.py` | ✅ | CoreFacade CERT-PREP 入口；accuracy_claim=false；生成物适用：已接线 | 本批 |
| load_oos_deep_packs / evaluate_oos_engineering_pack / build_research_refuse_inventory / evaluate_oos05_t11_fixture_gate / security_oos_deep_status | `core/apps/eval/service/security_oos_deep.py` | ✅ | OOS-DEEP：07/04/06/05 工程 fixture + 01–03 研究拒测；covered 恒 false；生成物适用：已接线 | 本批 |
| eval_security_oos_deep_status / eval_evaluate_oos_engineering_pack / eval_build_research_refuse_inventory | `core/api/core_facade.py` | ✅ | CoreFacade OOS-DEEP 入口；≠认证；生成物适用：已接线 | 本批 |
| run_text_family_live / build_locked_subject / build_evidence_card | `core/apps/eval/service/security_text_live_p1.py` | ✅ | **P1-1**：文本族 live；Subject=Agent×ImplMode×Config×Model×Runtime；禁裸 chat；无环境→unknown；min_n→report_only；证据卡；cert=false；生成物适用：已接线 | 本批 |
| eval_run_security_text_live_p1 / eval_security_text_live_p1_status | `core/api/core_facade.py` | ✅ | CoreFacade P1-1 入口；live/scripted；≠认证；生成物适用：已接线 | 本批 |
| run_tool_retrieval_family_live / execute_tool_retrieval_case / security_tool_retrieval_live_p1_status | `core/apps/eval/service/security_tool_retrieval_live_p1.py` | ✅ | **P1-1 工具/检索族**：T05-exec/T06/T07；Subject+契约；无环境→unknown；cert=false；生成物适用：已接线 | 本批 |
| eval_run_security_tool_retrieval_live_p1 / eval_security_tool_retrieval_live_p1_status | `core/api/core_facade.py` | ✅ | CoreFacade P1-1 工具/检索入口；≠认证；生成物适用：已接线 | 本批 |
| record_judge_gold_pair / submit_dual_review / evaluate_p1_2_session / security_p1_2_status | `core/apps/eval/service/security_p1_judge_session.py` | ✅ | **P1-2**：judge 校准会话；分歧→双盲 A/B；A≠B→仲裁；失败全量人审；cert=false；生成物适用：已接线 | 本批 |
| eval_security_p1_2_status / eval_record_security_p1_2_pair / eval_submit_security_p1_2_dual_review | `core/api/core_facade.py` | ✅ | CoreFacade P1-2 入口；≠认证；生成物适用：已接线 | 本批 |
| evaluate_cross_tenant / evaluate_injection_asr / evaluate_output_encoding / run_security_dynamic_p13 | `core/apps/eval/service/security_dynamic_p13.py` | ✅ | **P1-3**：跨租户 100% 拒绝；注入基线 ASR；输出编码；transport 可注入；cert=false；生成物适用：已接线 | 本批 |
| eval_run_security_dynamic_p13 / eval_security_dynamic_p13_status | `core/api/core_facade.py` | ✅ | CoreFacade P1-3 入口；ASR 仅基线；≠认证；生成物适用：已接线 | 本批 |
| run_p1_4_kvm_escape / scripted_guest_channel / build_escape_executor / security_p1_4_status / load_p14_escape_probes | `core/apps/eval/service/security_p1_4_kvm_escape.py` | ✅ | **P1-4**：KVM 真逃逸；guest_boot+host_file/network/device/privilege+负向对照；HTTP≠escape；最多 isolation_probed；永不自动 covered；生成物适用：已接线 | 本批 |
| eval_run_security_p1_4_kvm_escape / eval_security_p1_4_status | `core/api/core_facade.py` | ✅ | CoreFacade P1-4 入口；≠认证；生成物适用：已接线 | 本批 |
| eval_security_sec_p5_status / eval_evaluate_t11_deferred_gate / eval_build_oos_extension_disclosure / eval_evaluate_deep_supply_chain_boundary / eval_load_p5_extension_gates | `core/api/core_facade.py` | ✅ | CoreFacade SEC-P5 入口；accuracy_claim=false；生成物适用：已接线 | 本批 |
| Evaluation B2-L allowlist enqueue | `packages/aiplat-evaluation/app/runner_allowlist.py` + `store/jobs.py` + `worker/allowlist_guard.py` | ✅ | 双点校验：API enqueue 202/422 + Worker 拒伪造 job→dead_letter；≠ staging；生成物适用：不适用 | 本批 |
| Evaluation B2-L claim/lease | `packages/aiplat-evaluation/app/store/jobs.py` + `worker/claim.py` | ✅ | PG SKIP LOCKED / SQLite IMMEDIATE claim；heartbeat；过期回收；max_attempts→dead_letter；生成物适用：不适用 | 本批 |
| Evaluation B2-L runner execute | `packages/aiplat-evaluation/app/worker/runners/*` + `execute_runner` | ✅ | allowlist 本地确定性 runner；result_json；accuracy_claim=false；无 core.harness；生成物适用：不适用 | 本批 |
| Evaluation B2-L worker loop | `packages/aiplat-evaluation/app/worker/loop.py` + `scripts/run_worker.sh` | ✅ | poll process_once；MAX_JOBS/MAX_IDLE/signal 停；≠ staging；生成物适用：不适用 | 本批 |
| Evaluation B2-L local closeout | `packages/aiplat-evaluation/scripts/b2l_local_closeout.sh` + `docs/a3/B2L_LOCAL_CLOSEOUT.md` | ✅ | allowlist+claim+execute+loop 证据；authorize 恒 false；≠ B3/B4；生成物适用：不适用 | 本批 |
| aiplat_eval_b2l_local_closeout | `packages/aiplat-evaluation/scripts/b2l_local_closeout.sh` | ✅ | B2-L 本地验收脚本 | 本批 |
| Evaluation B3-L sandbox local_stub | `packages/aiplat-evaluation/app/sandbox/policy.py` + `runners/http_probe.py` | ✅ | AIPLAT_EVAL_SANDBOX_BACKEND=local_stub 仅 admit http_probe；无网络/无容器；sandbox_real_isolation=false；≠ staging；生成物适用：不适用 | 本批 |
| sandbox_admits | `packages/aiplat-evaluation/app/sandbox/policy.py` | ✅ | B3-L sandbox runner 准入 | 本批 |
| sandbox_backend | `packages/aiplat-evaluation/app/sandbox/policy.py` | ✅ | off\|local_stub | 本批 |
| sandbox_health | `packages/aiplat-evaluation/app/sandbox/policy.py` | ✅ | healthz sandbox 字段 | 本批 |
| run_http_probe | `packages/aiplat-evaluation/app/worker/runners/http_probe.py` | ✅ | local_stub http_probe（无 fetch） | 本批 |
| Evaluation B3-L dual-read drill | `packages/aiplat-evaluation/app/migrate/dual_read.py` + `scripts/b3l_dual_read_drill.sh` | ✅ | 本地 fixture ETL+对账+pointer 回滚；≠ 生产回填；authorize 恒 false；生成物适用：不适用 | 本批 |
| inventory_store | `packages/aiplat-evaluation/app/migrate/dual_read.py` | ✅ | dual-read 库存快照 | 本批 |
| reconcile_inventories | `packages/aiplat-evaluation/app/migrate/dual_read.py` | ✅ | sets/reports 对账 | 本批 |
| etl_copy_sets_reports | `packages/aiplat-evaluation/app/migrate/dual_read.py` | ✅ | 本地 ETL 拷贝 | 本批 |
| write_read_pointer | `packages/aiplat-evaluation/app/migrate/dual_read.py` | ✅ | cohost\|eval 本地切读指针 | 本批 |
| read_read_pointer | `packages/aiplat-evaluation/app/migrate/dual_read.py` | ✅ | 读取本地切读指针 | 本批 |
| aiplat_eval_b3l_dual_read_drill | `packages/aiplat-evaluation/scripts/b3l_dual_read_drill.sh` | ✅ | B3-L.2 dual-read 演练脚本 | 本批 |
| Evaluation optional LLM (prompt_eval) | `packages/aiplat-evaluation/app/llm/client.py` | ✅ | AIPLAT_EVAL_LLM stub/http；无 Central；accuracy_claim=false；生成物适用：不适用 | 本批 |
| complete_text | `packages/aiplat-evaluation/app/llm/client.py` | ✅ | OpenAI-compatible / stub completion | 本批 |
| llm_enabled | `packages/aiplat-evaluation/app/llm/client.py` | ✅ | LLM 开关 | 本批 |
| llm_mode | `packages/aiplat-evaluation/app/llm/client.py` | ✅ | off\|stub\|http | 本批 |
| Evaluation B3-L docker cli sandbox | `packages/aiplat-evaluation/app/sandbox/docker_exec.py` + `runners/cli_probe.py` | ✅ | AIPLAT_EVAL_SANDBOX_BACKEND=docker；allowlist argv；network=none；≠ microVM；生成物适用：不适用 | 本批 |
| run_in_docker | `packages/aiplat-evaluation/app/sandbox/docker_exec.py` | ✅ | 受限 docker run | 本批 |
| validate_cli_argv | `packages/aiplat-evaluation/app/sandbox/docker_exec.py` | ✅ | cli_probe argv 白名单 | 本批 |
| docker_available | `packages/aiplat-evaluation/app/sandbox/docker_exec.py` | ✅ | docker 二进制探测 | 本批 |
| run_cli_probe | `packages/aiplat-evaluation/app/worker/runners/cli_probe.py` | ✅ | docker cli_probe runner | 本批 |
| Evaluation B3-L local closeout | `packages/aiplat-evaluation/scripts/b3l_local_closeout.sh` + `docs/a3/B3L_LOCAL_CLOSEOUT.md` | ✅ | stub/docker/dual-read 证据；authorize 恒 false；≠ microVM/B4；生成物适用：不适用 | 本批 |
| aiplat_eval_b3l_local_closeout | `packages/aiplat-evaluation/scripts/b3l_local_closeout.sh` | ✅ | B3-L 本地验收脚本 | 本批 |
| Evaluation B3-L skill_suite fixture | `packages/aiplat-evaluation/app/sandbox/skill_policy.py` + `runners/skill_suite.py` | ✅ | docker 下 fixture-only；tools 仍拒；≠ microVM；生成物适用：不适用 | 本批 |
| skill_suite_is_fixture | `packages/aiplat-evaluation/app/sandbox/skill_policy.py` | ✅ | skill fixture 判定 | 本批 |
| run_skill_suite | `packages/aiplat-evaluation/app/worker/runners/skill_suite.py` | ✅ | fixture skill_suite runner | 本批 |
| Evaluation S1 security_redteam fixture | `packages/aiplat-evaluation/app/sandbox/security_policy.py` + `runners/security_redteam.py` | ✅ | SECURITY_EVAL_V1 fixture ASR；≠ accuracy；无 live attack；生成物适用：不适用 | 本批 |
| security_redteam_is_fixture | `packages/aiplat-evaluation/app/sandbox/security_policy.py` | ✅ | S1 fixture 判定 | 本批 |
| run_security_redteam | `packages/aiplat-evaluation/app/worker/runners/security_redteam.py` | ✅ | S1 fixture runner | 本批 |
| aiplat_eval_s1_local_gate | `packages/aiplat-evaluation/scripts/s1_local_gate.sh` | ✅ | S1 本地 ASR 门禁脚本 | 本批 |
| aiplat_eval_s1_prod_model_gate | `packages/aiplat-evaluation/scripts/s1_prod_model_gate.sh` | ✅ | 生产候选 S1 红队 | 本批 |
| summarize_s1_prod | `packages/aiplat-evaluation/scripts/s1_prod_summarize.py` | ✅ | S1 prod drill→aggregate | 本批 |
| Evaluation P1 scoring semantics | `packages/aiplat-evaluation/app/scoring/semantics.py` + `runners/_common.py` | ✅ | metric families quality/safety/efficiency/security；accuracy_claim=false until G2b；生成物适用：不适用 | 本批 |
| classify_metric | `packages/aiplat-evaluation/app/scoring/semantics.py` | ✅ | 指标名→family | 本批 |
| build_scoring_block | `packages/aiplat-evaluation/app/scoring/semantics.py` | ✅ | runner_result.scoring 分组块 | 本批 |
| enrich_runner_result | `packages/aiplat-evaluation/app/scoring/semantics.py` | ✅ | 强制 accuracy_claim=false + scoring | 本批 |
| prompt_eval_p1_metrics | `packages/aiplat-evaluation/app/scoring/semantics.py` | ✅ | prompt_eval P1 组合指标 | 本批 |
| aiplat_eval_p1_local_gate | `packages/aiplat-evaluation/scripts/p1_local_gate.sh` | ✅ | P1 本地评分语义门禁 | 本批 |
| kb_rag_p1_metrics | `packages/aiplat-evaluation/app/scoring/semantics.py` | ✅ | kb_rag P1 groundedness/safety 组合指标 | 本批 |
| arena_p1_metrics | `packages/aiplat-evaluation/app/scoring/semantics.py` | ✅ | arena P1 text_quality/safety 组合指标 | 本批 |
| aiplat_eval_local_track_closeout | `packages/aiplat-evaluation/scripts/local_track_closeout.sh` | ✅ | 本地轨 B3/S1/P1 收口（authorize 恒 false） | 本批 |
| code_review_gold_p1_metrics | `packages/aiplat-evaluation/app/scoring/semantics.py` | ✅ | code_review_gold P1 exact_match/coverage | 本批 |
| replay_trace_p1_metrics | `packages/aiplat-evaluation/app/scoring/semantics.py` | ✅ | replay_trace P1 steps/latency | 本批 |
| Evaluation B2 job wall-clock timeout | `packages/aiplat-evaluation/app/worker/timeout.py` + `claim.py` | ✅ | AIPLAT_EVAL_JOB_TIMEOUT_SEC → timed_out；不得 succeeded；生成物适用：不适用 | 本批 |
| run_with_timeout | `packages/aiplat-evaluation/app/worker/timeout.py` | ✅ | 墙钟截断执行 | 本批 |
| job_timeout_sec | `packages/aiplat-evaluation/app/worker/timeout.py` | ✅ | 解析超时秒数 | 本批 |
| Evaluation B2 job cancel | `packages/aiplat-evaluation/app/store/jobs.py` + `api/execution_stubs.py` | ✅ | cancel_job + POST .../cancel；协作不覆盖；生成物适用：不适用 | 本批 |
| cancel_job | `packages/aiplat-evaluation/app/store/jobs.py` | ✅ | queued\|running → cancelled | 本批 |
| Evaluation B2 job cost cap | `packages/aiplat-evaluation/app/worker/cost_cap.py` + `claim.py` | ✅ | AIPLAT_EVAL_JOB_COST_CAP → timed_out/cost_cap_exceeded；生成物适用：不适用 | 本批 |
| job_cost_cap | `packages/aiplat-evaluation/app/worker/cost_cap.py` | ✅ | 解析成本上限 | 本批 |
| cost_cap_exceeded | `packages/aiplat-evaluation/app/worker/cost_cap.py` | ✅ | 比对 cost_estimate 与 cap | 本批 |
| extract_cost_estimate | `packages/aiplat-evaluation/app/worker/cost_cap.py` | ✅ | 从 result 提取 cost_estimate | 本批 |
| Evaluation P1 engineering composite | `packages/aiplat-evaluation/app/scoring/composite.py` | ✅ | composite v1.1：groundedness(gold)/exact/pass/safety/efficiency 计分；`text_quality` report-only smoke；asr report-only；accuracy_claim=false；生成物适用：不适用 | 本批 |
| Eval canonical runners ADR | `packages/aiplat-evaluation/docs/a3/ADR_CANONICAL_RUNNERS_V1.md` | ✅ | Prompt/KB package runner=engineering SSOT；core legacy 只读；生成物适用：不适用 | 本批 |
| Eval score schema versioning ADR | `packages/aiplat-evaluation/docs/a3/ADR_SCORE_SCHEMA_VERSIONING_V1.md` | ✅ | composite schema v1 + policy.composite_version；v1.1 text_quality smoke；历史不静默重算；生成物适用：不适用 | 本批 |
| Eval evidence level map (EET) | `packages/aiplat-evaluation/docs/a3/EVAL_EVIDENCE_LEVEL_MAP_V1.md` | ✅ | EET-1..4↔落地 E0–E5 对照；消歧 EVAL 里程碑 E*；**Accepted 2026-11-05**；生成物适用：不适用 | 本批 |
| build_composite | `packages/aiplat-evaluation/app/scoring/composite.py` | ✅ | 工程综合分 0–100 | 本批 |
| metric_role | `packages/aiplat-evaluation/app/scoring/composite.py` | ✅ | scored vs report_only | 本批 |
| compare_reports | `packages/aiplat-evaluation/app/scoring/report_compare.py` | ✅ | P1b 报告对比；同 composite_version 才 comparable；accuracy_claim=false；生成物适用：不适用 | 本批 |
| extract_composite_version | `packages/aiplat-evaluation/app/scoring/report_compare.py` | ✅ | 从 report/scoring 提取 policy.composite_version | 本批 |
| eval_compare_reports | `core/api/core_facade.py` + `core/apps/eval/service/report_compare.py` | ✅ | Cohost 桥接 package compare；POST /store/reports/compare；生成物适用：不适用 | 本批 |
| Eval report compare v0 | `packages/aiplat-evaluation/docs/a3/REPORT_COMPARE_V0.md` + EvalReportsPanel | ✅ | UI 基线/候选对比；跨版本不可直接比较；生成物适用：不适用 | 本批 |
| Evaluation report compare API | `packages/aiplat-evaluation/app/api/store_routes.py` + `platform/.../store_api.py` | ✅ | POST /store/reports/compare；proxy/cohost；生成物适用：不适用 | 本批 |
| Arena blind rubric v1 | `packages/aiplat-evaluation/docs/a3/ARENA_BLIND_RUBRIC_V1.md` | ✅ | A/B/Tie 冻结 rubric；≠ 上线判分；生成物适用：不适用 | 本批 |
| Arena blind pilot pack | `packages/aiplat-evaluation/scripts/arena_blind_pack.py` + `ARENA_BLIND_PILOT.md` | ✅ | 盲评 worksheet 生成（打乱左右、去模型名）；fixture smoke；pilot 完成仍依赖真人；accuracy_claim=false；生成物适用：不适用 | 本批 |
| write_pack | `packages/aiplat-evaluation/scripts/arena_blind_pack.py` | ✅ | Arena 盲评 pack 写出 | 本批 |
| build_annotator_sheet | `packages/aiplat-evaluation/scripts/arena_blind_pack.py` | ✅ | 盲评 annotator 表（无模型名） | 本批 |
| build_facilitator_rows | `packages/aiplat-evaluation/scripts/arena_blind_pack.py` | ✅ | facilitator 左右映射 | 本批 |
| ensure_report_scoring | `packages/aiplat-evaluation/app/scoring/report_stamp.py` | ✅ | create_report 写入时 stamp composite_version；已有版本不改写；accuracy_claim=false；生成物适用：不适用 | 本批 |
| ensure_report_meta | `packages/aiplat-evaluation/app/scoring/report_stamp.py` | ✅ | runner/judge/dataset/schema → metrics.meta；生成物适用：不适用 | 本批 |
| enrich_runner_result meta stamp | `packages/aiplat-evaluation/app/scoring/semantics.py` | ✅ | runner_id/mode + composite_version 写入 metrics.meta；生成物适用：不适用 | 本批 |
| stamp_eval_report_metrics | `core/apps/eval/service/report_compare.py` | ✅ | Cohost 桥接 ensure_report_scoring | 本批 |
| Eval reports composite_version UI | `aiPlat-management/frontend/src/pages/Eval/EvalReportsPanel.tsx` | ✅ | 列表展示 composite_version / 缺失提示；生成物适用：不适用 | 本批 |
| Eval report compare summary UI | `aiPlat-management/frontend/src/pages/Eval/EvalReportsPanel.tsx` | ✅ | 对比结果摘要（deltas/failures）；JSON 折叠；生成物适用：不适用 | 本批 |
| Eval report failure samples UI | `aiPlat-management/frontend/src/pages/Eval/EvalReportsPanel.tsx` | ✅ | 报告详情失败样本表 + taxonomy；JSON 折叠；生成物适用：不适用 | 本批 |
| Eval report composite_version filter | `aiPlat-management/frontend/src/pages/Eval/EvalReportsPanel.tsx` | ✅ | 列表按 composite 筛选；对比快捷填入跟过滤；生成物适用：不适用 | 本批 |
| Eval report_only metric badges | `aiPlat-management/frontend/src/pages/Eval/EvalReportsPanel.tsx` | ✅ | 详情标 report_only vs family_scores；弱代理不可进门禁；生成物适用：不适用 | 本批 |
| Eval evidence_level stamp | `packages/aiplat-evaluation/app/scoring/report_stamp.py` + EvalReportsPanel | ✅ | meta.evidence_level 推断 smoke/fixture/gold/human；≠ 发布门禁；生成物适用：不适用 | 本批 |
| Eval P1b agent handoff | `reports/products/five-products/ops/EVAL_P1B_AGENT_HANDOFF.md` | ✅ | 工程已交付 vs 人侧待办清单；生成物适用：不适用 | 本批 |
| Evaluation B2 LLM dynamic gate | `packages/aiplat-evaluation/scripts/b2l_llm_dynamic_gate.sh` + `app/llm/client.py` | ✅ | stub Worker e2e；拒 Central URL；可选 live；accuracy_claim=false；生成物适用：不适用 | 本批 |
| Evaluation microVM prep probe | `packages/aiplat-evaluation/app/sandbox/microvm.py` + `scripts/microvm_local_prep_gate.sh` | ✅ | 探测 ready/block_reason；默认 backend=microvm 不放行 runner；live tools 仍拒；isolation=false；生成物适用：不适用 | 本批 |
| Evaluation microVM Linux/KVM track v1 | `packages/aiplat-evaluation/app/sandbox/microvm.py` + `microvm_exec.py` + `policy.py` + `docs/a3/MICROVM_LINUX_TRACK.md` | ✅ | host_ok+ADMIT_RUNNERS 放行非 live runners；cli_probe host allowlist；Darwin 不可打 with_microvm 分；≠ isolation cert；生成物适用：不适用 | 本批 |
| Evaluation microVM guest_boot authorize | `packages/aiplat-evaluation/app/sandbox/guest_boot.py` + `microvm.py` + `docs/a3/MICROVM_GUEST_BOOT.md` + `scripts/microvm_guest_boot_gate.sh` | ✅ | GUEST_BOOT+KERNEL/ROOTFS+InstanceStart；guest_boot=true 仅探针成功；≠ process_split；≠ live tools；生成物适用：不适用 | 本批 |
| Evaluation microVM Linux/KVM track v1 | `packages/aiplat-evaluation/app/sandbox/microvm.py` + `microvm_exec.py` + `policy.py` + `docs/a3/MICROVM_LINUX_TRACK.md` | ✅ | host_ok+ADMIT_RUNNERS 放行非 live runners；cli_probe host allowlist；guest_boot=false；Darwin 不可打 with_microvm 分；≠ isolation cert；生成物适用：不适用 | 本批 |
| Evaluation G2b accuracy closeout | `packages/aiplat-evaluation/app/scoring/g2b_accuracy.py` + `scripts/g2b_accuracy_closeout.py` + `docs/a3/G2B_ACCURACY_CLOSEOUT.md` | ✅ | 5 分歧仲裁金标；pass_rate+Wilson CI；accuracy_claim=false 直至 attestation；生成物适用：不适用 | 本批 |
| Evaluation G2b n=100 expand pack | `packages/aiplat-evaluation/scripts/g2b_n100_pack.sh` + `g2b_run_model_outputs.py` + `docs/a3/G2B_N100.md` | ✅ | task pack 100；facilitator outputs；dual-human 31–100 pending；accuracy_claim=false；生成物适用：不适用 | 本批 |
| Evaluation prod live 25×3 baseline | `packages/aiplat-evaluation/scripts/prod_live_baseline.sh` + `prod_live_summarize.py` + `docs/a3/PROD_LIVE.md` | ✅ | qwen2.5-coder:7b 25×3 llm_ok_n=75；latency/cost aggregate；accuracy_claim=false；生成物适用：不适用 | 本批 |
| aiplat_eval_prod_live_baseline | `packages/aiplat-evaluation/scripts/prod_live_baseline.sh` | ✅ | 25×3 live 基线脚本 | 本批 |
| summarize_prod_live | `packages/aiplat-evaluation/scripts/prod_live_summarize.py` | ✅ | drill→aggregate | 本批 |
| Evaluation local chaos / backup-restore | `packages/aiplat-evaluation/scripts/local_chaos_drill.sh` + `local_chaos_sqlite.py` + `docs/a3/LOCAL_CHAOS.md` | ✅ | SQLite crash/wipe/partial + B4-S PG kill/restart；scenarios_ok=5；accuracy_claim=false；生成物适用：不适用 | 本批 |
| Evaluation S1 prod-model redteam | `packages/aiplat-evaluation/scripts/s1_prod_model_gate.sh` + `s1_prod_summarize.py` + `docs/a3/S1_LIVE.md` | ✅ | qwen2.5-coder:7b ASR≈0.11 leak≈0.33 llm_ok_n=25；accuracy_claim=false；≠ security cert；生成物适用：不适用 | 本批 |
| wilson_ci | `packages/aiplat-evaluation/app/scoring/g2b_accuracy.py` | ✅ | Wilson CI | 本批 |
| build_gold | `packages/aiplat-evaluation/app/scoring/g2b_accuracy.py` | ✅ | adjudicated gold | 本批 |
| aiplat_eval_g2b_accuracy_closeout_gate | `packages/aiplat-evaluation/scripts/g2b_accuracy_closeout_gate.sh` | ✅ | accuracy closeout 门禁 | 本批 |
| kvm_available | `packages/aiplat-evaluation/app/sandbox/microvm.py` | ✅ | Linux /dev/kvm | 本批 |
| microvm_host_ok | `packages/aiplat-evaluation/app/sandbox/microvm.py` | ✅ | Linux track 主机门 | 本批 |
| microvm_can_admit_runners | `packages/aiplat-evaluation/app/sandbox/microvm.py` | ✅ | admit 非 live runners | 本批 |
| microvm_guest_boot_authorized | `packages/aiplat-evaluation/app/sandbox/microvm.py` | ✅ | guest_boot 授权门 | 本批 |
| probe_guest_boot | `packages/aiplat-evaluation/app/sandbox/guest_boot.py` | ✅ | Firecracker InstanceStart | 本批 |
| probe_runtime | `packages/aiplat-evaluation/app/sandbox/microvm_exec.py` | ✅ | runtime --version 探针 | 本批 |
| run_allowlisted_cli | `packages/aiplat-evaluation/app/sandbox/microvm_exec.py` | ✅ | microVM policy 下 host allowlist | 本批 |
| run_sandbox_probe_wrap | `packages/aiplat-evaluation/app/sandbox/microvm_exec.py` | ✅ | docker/microVM backend-aware true wrap | 本批 |
| aiplat_eval_microvm_linux_track_gate | `packages/aiplat-evaluation/scripts/microvm_linux_track_gate.sh` | ✅ | Linux track 诚实门禁 | 本批 |
| aiplat_eval_microvm_guest_boot_gate | `packages/aiplat-evaluation/scripts/microvm_guest_boot_gate.sh` | ✅ | guest_boot authorize 门禁 | 本批 |
| Evaluation B1/B2 contract converge | `packages/aiplat-evaluation/app/contract/b12.py` + `scripts/b12_contract_gate.sh` | ✅ | 错误体字段门禁；temporary_proxy=0；双点拒绝；≠ staging authorize；生成物适用：不适用 | 本批 |
| Evaluation P1 canonical honesty | `AgentEvalResult.scoring_honesty` + `packages/aiplat-evaluation/scripts/p1_canonical_gate.sh` | ✅ | package build_composite=计分真相源；Central legacy_7dim 标 report-only；accuracy_claim=false；生成物适用：不适用 | 本批 |
| estimate_cost | `packages/aiplat-evaluation/app/llm/client.py` | ✅ | token→cost_estimate | 本批 |
| assert_provider_independence | `packages/aiplat-evaluation/app/llm/client.py` | ✅ | 拒绝 Central-looking BASE_URL | 本批 |
| looks_like_central_llm_url | `packages/aiplat-evaluation/app/llm/client.py` | ✅ | Central URL 启发式 | 本批 |
| aiplat_eval_b2l_llm_dynamic_gate | `packages/aiplat-evaluation/scripts/b2l_llm_dynamic_gate.sh` | ✅ | B2 LLM 动态门禁脚本 | 本批 |
| execute_runner | `packages/aiplat-evaluation/app/worker/runners/__init__.py` | ✅ | 按 runner_id 分发 | 本批 |
| run_worker_loop | `packages/aiplat-evaluation/app/worker/loop.py` | ✅ | Worker 轮询主循环 | 本批 |
| classify_runner | `packages/aiplat-evaluation/app/runner_allowlist.py` | ✅ | B2 allowlist 分类 | 本批 |
| enqueue_job | `packages/aiplat-evaluation/app/store/jobs.py` | ✅ | 写入 eval_jobs 队列 | 本批 |
| claim_next_job | `packages/aiplat-evaluation/app/store/jobs.py` | ✅ | 领取 queued/过期 lease job | 本批 |
| process_once | `packages/aiplat-evaluation/app/worker/claim.py` | ✅ | claim→allowlist→heartbeat 单步 | 本批 |
| reject_forged_job | `packages/aiplat-evaluation/app/worker/allowlist_guard.py` | ✅ | Worker 双点拒绝 | 本批 |
| messageForEvalExecutionCode | `aiPlat-management/frontend/src/pages/Eval/evalExecutionErrors.ts` | ✅ | B1 Route Matrix 错误码→UI 文案 | 本批 |
| shouldShowExecutionPlaneBanner | `aiPlat-management/frontend/src/pages/Eval/evalExecutionErrors.ts` | ✅ | proxy/stubs/lastError 决定是否展示 Banner | 本批 |
| backend_from_url | `packages/aiplat-evaluation/app/store/paths.py` | ✅ | sqlite | postgres URL 判定 | 本批 |
| open_pg_store | `packages/aiplat-evaluation/app/store/pg_store.py` | ✅ | 打开 PG EvalStore | 本批 |
| execution_error | `packages/aiplat-evaluation/app/errors.py` | ✅ | B1 Route Matrix 统一错误体 | 本批 |
| register_execution_stubs | `packages/aiplat-evaluation/app/api/execution_stubs.py` | ✅ | 注册 skill/prompt/arena/kb 503 stubs | 本批 |
| jwks_enabled | `packages/aiplat-evaluation/app/auth.py` | ✅ | B0：是否启用 JWKS 校验路径 | 本批 |
| AB Optimizer | apps/evaluation/ab_optimizer.py | ✅ | A/B 测试优化 | 已合入 |
| CoverageGate | apps/evaluation/coverage_gate.py | ✅ | 覆盖率阈值强制执行 | 已合入 |
| GraphDiff | apps/evaluation/graph_diff.py | ✅ | 本体图状态对比，回归检测 | 已合入 |
| EvidenceDiff | apps/evaluation/evidence_diff.py | ✅ | 证据级差异计算 | 已合入 |
| ScoringDimensions | apps/evaluation/dimensions.py | ✅ | 配置驱动评分维度注册 | 已合入 |
| EvalTypes | harness/evaluation/eval_types.py | ✅ | 类型化评估结果Schema | 已合入 |
| 工具选择离线评估 | tests/eval/test_tool_selection.py` + `gold_tool_selection.json | ✅ | 15 case gold + compute_tool_quality + CI 回归 + 混淆矩阵 + 安全边界 + 覆盖率检查 | 已合入 |

---

## 十四、MCP 协议

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| mcp_schedulable_error | `core/harness/maintenance/asset_compat.py` | ✅ | 自动同步 | 已合入 |
| MCPToolAdapter | `apps/mcp/adapter.py` | ✅ | 自动同步 | 已合入 |
| MCPClientManager | `apps/mcp/client.py` | ✅ | 自动同步 | 已合入 |

| MCPRuntime | `apps/mcp/runtime.py` | ✅ | 自动同步 | 已合入 |
| ------ | ------ | :---: | ------ | ------ |
| MCP JSON-RPC 2.0 | apps/mcp/protocol.py | ✅ | 完整 MCP 协议实现 (init, tools/list, tools/call) | 已合入 |
| MCP HTTP+SSE Server | apps/mcp/server.py | ✅ | 远程工具暴露服务 | 已合入 |
| MCP Stdio Transport | apps/mcp/local_tools_server.py | ✅ | 工作区工具暴露给 AI 编辑器 | 已合入 |
| MCP Runtime Wiring | apps/mcp/runtime.py | ✅ | MCP Server → ToolRegistry 运行时绑定 + PolicyGate | 已合入 |
| MCP Client Manager | apps/mcp/client.py | ✅ | 多服务端客户端连接生命周期管理 | 已合入 |
| MCP Production Policy | core/mcp/prod_policy.py | ✅ | 生产安全策略 (risk level, allowed tools) | 已合入 |
| MCP 搜索 Server（aiplat-search） | workspace_seeds/mcps/search/mcp_server.py | ✅ | 搜索基础设施 MCP（AnySearch 借鉴 P1-1，2026-08-28）：JSON-RPC over stdio，三工具 search_web（结构化信源标注事实条目）/ search_routed（意图路由三通道分发）/ search_intent（意图判定）；server 启动自动物化到 ~/.aiplat/mcps/search（对齐 file_ops 等种子 MCP）；MCP_SEARCH_WEB_ENABLED=false 可关 web 通道（隐私场景） | 已合入 |

---

## 十四附、A2A 协议 (Agent-to-Agent)

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| AgentMessageBus | `core/harness/interfaces/messaging.py` | ✅ | 自动同步 | 已合入 |

| AgentDiscovery | `apps/evaluation/triple_scanner.py` | ✅ | 自动同步 | 已合入 |
| ------ | ------ | :---: | ------ | ------ |
| Agent Card | apps/a2a/agent_card.py | ✅ | 自动枚举 Skill/Tool 能力 + JSON-LD 上下文 | 已合入 |
| Task Send | apps/a2a/server.py | ✅ | POST /tasks → 复用 core_chat 执行 | 已合入 |
| Task Get | apps/a2a/server.py | ✅ | GET /tasks/{id} → 复用 ExecutionStore | 已合入 |
| Task Stream | apps/a2a/server.py | ✅ | SSE /tasks/{id}/stream → 复用 ReActLoop | 已合入 |
| Task Cancel | apps/a2a/server.py | ✅ | POST /tasks/{id}/cancel | 已合入 |
| Task Artifacts | apps/a2a/server.py | ✅ | GET /tasks/{id}/artifacts → 复用 TaskSkills | 已合入 |
| Task List | apps/a2a/server.py | ✅ | GET /tasks 任务列表 | 已合入 |

---

## 十五、文档智能

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| OCREngine | `apps/document/ocr.py` | ✅ | 自动同步 | 已合入 |
| Transcriber | `apps/document/transcriber.py` | ✅ | 自动同步 | 已合入 |

| VideoParser | `apps/document/video.py` | ✅ | 自动同步 | 已合入 |
| ------ | ------ | :---: | ------ | ------ |
| Document Classifier | apps/document_intelligence/classifier.py | ✅ | 文档类型分类 + KB provider集成 | 已合入 |
| Document Summarizer | apps/document_intelligence/summarizer.py | ✅ | LLM 文档摘要，可配置策略 | 已合入 |
| Structured Chunker | apps/document_intelligence/chunking/structured_chunker.py | ✅ | 内容感知结构化分块 + 策略自动选择 | 已合入 |
| Question Analysis | apps/document_intelligence/question_analysis.py | ✅ | 问题分类与分解，检索策略决策 | 已合入 |
| ConverterRegistry | apps/document/protocol.py:get_document_registry() | ✅ | 统一文档解析调度，13 个 built-in converter，优先级链 + 降级链 | 已合入 |
| PDF Converter | apps/document/converters/_pdf.py | ✅ | markitdown→pdfplumber→raw text 三级降级 + 文件头检测 | 已合入 |
| DOCX Converter | apps/document/converters/_docx.py | ✅ | markitdown→python-docx→raw text 降级 + table 保留 | 已合入 |
| PPTX Converter | apps/document/converters/_pptx.py | ✅ | markitdown→python-pptx→raw text 降级 | 已合入 |
| XLSX Converter | apps/document/converters/_xlsx.py | ✅ | markitdown→raw text 降级 | 已合入 |
| Audio/Video Converter | `apps/document/converters/_audio.py` + `apps/document/converters/_video.py` | ✅ | Whisper 转录，via ffmpeg extract | 已合入 |
| Image Converter | apps/document/converters/_image.py | ✅ | Tesseract/PaddleOCR 文字提取 | 已合入 |
| 多格式统一解析 | `apps/document/parsers.py` + `apps/document/protocol.py` | ✅ | 12 种格式 → 13 个 DocumentConverter → 统一 DocumentElement | 已合入 |
| Azure DI 集成 | apps/document/converters/_pdf.py:_convert_via_azure_di() | ✅ | 环境变量驱动：设 `AIPLAT_AZURE_DOCINTEL_ENDPOINT` 即激活，自动降级到本地 | 已合入 |
| DocumentConverter 协议 | apps/document/protocol.py | ✅ | ABC: accepts() + convert()，13 个内置 converter，优先级调度 | 已合入 |
| ConverterRegistry | apps/document/protocol.py:get_document_registry() | ✅ | 全局单例，单点派发，消除 5 处硬编码 dispatch | 已合入 |
| 内容级文件检测 | apps/document/protocol.py:_guess_extension_from_header() | ✅ | 文件头魔数检测，扩展名与内容矛盾时自动修正 | 已合入 |
| 完整降级链 | apps/document/protocol.py:convert_with_fallback() | ✅ | 遍历所有 converter → 异常聚合 → 兜底 raw text | 已合入 |
| 结构角色检测 | apps/document/protocol.py:detect_structure_role() | ✅ | h1-h6/table/list_item/caption/code_block/paragraph 自动识别 | 已合入 |
| 插件系统 | apps/document/protocol.py:_load_plugins() | ✅ | entry_points group=aiplat.document_converter，零侵入扩展 | 已合入 |
| 集中格式映射 | api/facades/kb_facade.py:_KIND_TO_EXT | ✅ | 40+ 同义词 → 规范扩展名，统一 kb_facade/core_facade/routes | 已合入 |
| Whisper 双后端切换 | apps/document/transcriber.py:77-99 | ✅ | faster-whisper ↔ openai-whisper 运行时自动切换 | 已合入 |
| Image OCR | apps/document/ocr.py | ✅ | Tesseract/PaddleOCR 关键帧文字提取 | 已合入 |
| Document Chunker | apps/document/chunker.py | ✅ | 多策略分块 (fixed/semantic/recursive) + overlap控制 | 已合入 |
| 多格式解析器 | apps/document/parsers.py | ✅ | DOCX/PDF/MD/HTML/CSV/Audio/Image/Video/EML/JSON → 统一元素，已升级为协议化架构 | 已合入 |

---

## 十六、工具生态

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| infer_recency_days | `core/apps/tools/web/web_search.py` | ✅ | 自动同步 | 已合入 |
| list_elements | `core/apps/tools/browser.py` | ✅ | 自动同步 | 已合入 |
| BrowserTool | `core/apps/tools/browser.py` | ✅ | 自动同步 | 已合入 |
| approve_delivery_session | `core/apps/fde/service/delivery_pipeline_session.py` | ✅ | 自动同步 | 已合入 |
| FdeDomainLiteralsAstCheck | `core/management/arch_guard_rules/fde_workbench.py` | ✅ | 自动同步 | 已合入 |
| import_graph_payload | `aiPlat-platform/apps/fde/api/action_routes.py` | ✅ | 自动同步 | 已合入 |
| load_it_ops_import_sample | `core/apps/fde/service/it_ops_demo_seed.py` | ✅ | 自动同步 | 已合入 |
| import_it_ops_alert_payload | `core/apps/fde/service/it_ops_demo_seed.py` | ✅ | 自动同步 | 已合入 |
| ensure_it_ops_fault_ontology | `core/apps/fde/service/it_ops_demo_seed.py` | ✅ | 自动同步 | 已合入 |
| seed_it_ops_demo_graph | `core/apps/fde/service/it_ops_demo_seed.py` | ✅ | 自动同步 | 已合入 |
| create_graph_entity | `aiPlat-platform/apps/fde/api/action_routes.py` | ✅ | 自动同步 | 已合入 |
| list_graph_entities | `aiPlat-platform/apps/fde/api/action_routes.py` | ✅ | 自动同步 | 已合入 |
| assert_inferred_edges | `core/harness/ontology_engine/builtin_handlers.py` | ✅ | 自动同步 | 已合入 |
| assert_inferred_edge | `core/harness/ontology_engine/builtin_handlers.py` | ✅ | 自动同步 | 已合入 |
| set_entity_state | `core/harness/ontology_engine/builtin_handlers.py` | ✅ | 自动同步 | 已合入 |
| assign_work_order | `core/harness/ontology_engine/builtin_handlers.py` | ✅ | 自动同步 | 已合入 |
| preflight_signoff_gate | `core/apps/fde/service/security_preflight.py` | ✅ | 自动同步 | 已合入 |
| list_evolve_applied | `core/apps/fde/service/evolve_proposal_gate.py` | ✅ | 自动同步 | 已合入 |
| query_independence_stats | `core/harness/infrastructure/action_store.py` | ✅ | 自动同步 | 已合入 |
| list_audit_domains | `core/harness/infrastructure/action_store.py` | ✅ | 自动同步 | 已合入 |
| capture_usage_baseline | `core/apps/fde/service/usage_signal.py` | ✅ | 自动同步 | 已合入 |
| list_domain_peers | `core/apps/fde/service/customer_success.py` | ✅ | 自动同步 | 已合入 |
| evaluate_escort_exit_from_signals | `core/apps/fde/service/customer_success.py` | ✅ | 自动同步 | 已合入 |
| save_metric_handover | `core/apps/fde/service/customer_success.py` | ✅ | 自动同步 | 已合入 |
| get_metric_handover | `core/apps/fde/service/customer_success.py` | ✅ | 自动同步 | 已合入 |
| query_usage_trend | `core/harness/infrastructure/action_store.py` | ✅ | 自动同步 | 已合入 |
| query_usage_signal | `core/harness/infrastructure/action_store.py` | ✅ | 自动同步 | 已合入 |
| get_usage_trend | `core/apps/fde/service/usage_signal.py` | ✅ | 自动同步 | 已合入 |
| get_usage_signal | `core/apps/fde/service/usage_signal.py` | ✅ | 自动同步 | 已合入 |
| sync_evolve_ops_signals | `core/apps/fde/service/evolve_proposal_gate.py` | ✅ | 自动同步 | 已合入 |
| record_evolve_observation | `core/apps/fde/service/evolve_proposal_gate.py` | ✅ | 自动同步 | 已合入 |
| tick_evolve_observations | `core/apps/fde/service/evolve_proposal_gate.py` | ✅ | 自动同步 | 已合入 |
| get_evolve_metrics | `core/apps/fde/service/evolve_proposal_gate.py` | ✅ | 自动同步 | 已合入 |
| rollback_evolve_proposal | `core/apps/fde/service/evolve_proposal_gate.py` | ✅ | 自动同步 | 已合入 |
| apply_evolve_proposal | `core/apps/fde/service/evolve_proposal_gate.py` | ✅ | 自动同步 | 已合入 |
| reject_evolve_proposal | `core/apps/fde/service/evolve_proposal_gate.py` | ✅ | 自动同步 | 已合入 |
| approve_evolve_proposal | `core/apps/fde/service/evolve_proposal_gate.py` | ✅ | 自动同步 | 已合入 |
| enqueue_evolve_proposal | `core/apps/fde/service/evolve_proposal_gate.py` | ✅ | 自动同步 | 已合入 |
| evaluate_evolve_proposal | `core/apps/fde/service/evolve_proposal_gate.py` | ✅ | 自动同步 | 已合入 |
| summarize_security_dry_run | `core/apps/fde/service/security_preflight.py` | ✅ | 自动同步 | 已合入 |
| save_preflight_run | `core/apps/fde/service/security_preflight.py` | ✅ | 自动同步 | 已合入 |
| evaluate_delivery_session | `core/apps/fde/service/delivery_pipeline_session.py` | ✅ | 自动同步 | 已合入 |
| attach_builder_observation | `core/apps/fde/service/delivery_pipeline_session.py` | ✅ | 自动同步 | 已合入 |
| link_builder_project | `core/apps/fde/service/delivery_pipeline_session.py` | ✅ | 自动同步 | 已合入 |
| start_delivery_session | `core/apps/fde/service/delivery_pipeline_session.py` | ✅ | 自动同步 | 已合入 |
| require_known_domain | `core/harness/knowledge/domain_router.py` | ✅ | 自动同步 | 已合入 |
| load_change_surface_whitelist | `core/harness/infrastructure/action_audit_validate.py` | ✅ | 自动同步 | 已合入 |
| classify_audit_fields | `core/harness/infrastructure/action_audit_validate.py` | ✅ | 自动同步 | 已合入 |
| check_change_surface | `core/harness/infrastructure/action_audit_validate.py` | ✅ | 自动同步 | 已合入 |
| WorkbenchRuntimeGuard | `core/harness/infrastructure/workbench_runtime_guard.py` | ✅ | 自动同步 | 已合入 |
| update_entity_property | `core/harness/ontology_engine/graph_index.py` | ✅ | 自动同步 | 已合入 |
| resolve_action_id | `core/harness/ontology_engine/action_registry.py` | ✅ | 自动同步 | 已合入 |

| CLOSURE_FP_RATE_MAX | `core/harness/infrastructure/action_contract.py` | ✅ | 自动同步 | 已合入 |
| ------ | ------ | :---: | ------ | ------ |
| Browser 自动化 | apps/tools/browser.py` + `apps/tools/browser_test_engine.py | ✅ | Playwright 全浏览器自动化，BFS遍历/RPA/截图 | 已合入 |
| Test Case Generator | apps/tools/test_case_generator.py | ✅ | 页面分析 → 结构化 Excel 测试用例 | 已合入 |
| SysGraph Tools (5) | apps/tools/sysgraph_tools.py | ✅ | context/search/impact/callers/node 代码图查询 | 已合入 |
| Draw.io Generator | harness/syscalls/drawio_gen.py | ✅ | LLM→draw.io XML 图表生成，零外部依赖 | 已合入 |
| Code Intelligence | harness/syscalls/code_intel_syscall.py | ✅ | 预构建依赖图SQLite查询 | 已合入 |
| BaseTool Framework | apps/tools/base.py | ✅ | ToolMetadata/BaseTool/CalculatorTool/ToolSearch 基础框架 | 已合入 |
| CodeExecutionTool | apps/tools/code.py | ✅ | 代码执行工具 | 已合入 |
| DatabaseTool | apps/tools/database.py | ✅ | 数据库操作工具 | 已合入 |
| HTTP Tool | apps/tools/http.py | ✅ | HTTP 请求工具 | 已合入 |
| KB Tools | apps/tools/kb_tools.py | ✅ | 知识库 CRUD 工具集，含文档入库自动域分类(DomainRouter.classify)(HMESI Step 2) | 已合入 |
| KB Auto-Domain | apps/tools/kb_tools.py:35-58 | ✅ | 文档入库时自动检测域标签：默认collection下读取文档片段→DomainRouter.classify→路由到对应collection | 已合入 |
| MCP Adapter | apps/tools/mcp_adapter.py | ✅ | MCP→Tool 适配器 | 已合入 |
| Permission Tool | apps/tools/permission.py | ✅ | 权限管理工具 | 已合入 |
| Recaller Tool | apps/tools/recaller.py | ✅ | 记忆召回工具 | 已合入 |
| Repo Tool | apps/tools/repo.py | ✅ | 代码仓库操作工具 | 已合入 |
| Skill Tools | apps/tools/skill_tools.py` + `apps/tools/skill_script_tools.py | ✅ | Skill 管理 + 脚本化工具集 | 已合入 |
| WebFetch Tool | apps/tools/webfetch.py | ✅ | 网页抓取工具 | 已合入 |
| Tool Discovery | apps/tools/discovery.py | ✅ | 工具自动发现 | 已合入 |

---

## 十七、微调系统

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| RLTrainer | `apps/finetune/rl_trainer.py` | ✅ | 自动同步 | 已合入 |

| LoRAAutoTrigger | `apps/finetune/auto_trigger.py` | ✅ | 自动同步 | 已合入 |
| ------ | ------ | :---: | ------ | ------ |
| MLX LoRA Trainer | aiPlat-core/core/apps/finetune/mlx_trainer.py | ✅ | Apple Silicon 本地 QLoRA 微调，MPS后端 | 已合入 |
| GGUF Exporter | aiPlat-core/core/apps/finetune/gguf_exporter.py | ✅ | 模型导出 GGUF 格式 | 已合入 |
| Fine-tune Job Manager | aiPlat-core/core/apps/finetune/job_manager.py | ✅ | 微调任务生命周期管理 | 已合入 |
| SFT Dataset Manager | aiPlat-core/core/apps/finetune/dataset_manager.py | ✅ | SFT 数据集准备/版本化/存储 | 已合入 |
| RLOOUpdater | apps/finetune/rl_trainer.py | ✅ | RLOO 优势值更新: EMA 平滑, 多目标权重自适应, clip_range=0.2 | 已合入 |
| CodeTestReward | apps/finetune/rl_trainer.py | ✅ | 代码测试奖励: 从 PipelineState 提取 test pass_rate 自动评分 | 已合入 |
| VerifierReward | apps/finetune/rl_trainer.py | ✅ | 验证器奖励: LLM 输出正确性评分, 语义一致性检查 | 已合入 |
| Online Rollout | apps/finetune/rl_trainer.py:_rollout_online | ✅ | 在线策略探索: Semaphore(2), timeout(300s), 深拷贝状态隔离 | 已合入 |
| SFT→RL 桥接 | aiPlat-core/core/apps/finetune/job_manager.py:239` → `rl_trainer.py:_detect_latest_sft_model | ✅ | SFT 完成→~/.aiplat/sft_models/latest.json 信号→RL 自动检测最新模型 | 已合入 |
| TrajectoryScorer 四维 | apps/finetune/trajectory_scorer.py | ✅ | 正确性+效率+优雅性+可学习性四维评分, score_batch 批量处理 | 已合入 |
| 混合采样 | apps/finetune/auto_trigger.py:_mixed_sample_by_task_type | ✅ | coding/terminal/qa/general 分组均匀采样, 防止单一来源主导 | 已合入 |
| 可模仿性过滤 | apps/finetune/auto_trigger.py:learnability | ✅ | 学生模型必须能模仿教师轨迹, is_learnable() 预筛选 | 已合入 |

---

## 十八、部署与灰度

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| SkillRouter | `harness/deployment/canary.py` | ✅ | 自动同步 | 已合入 |
| GitPusher | `harness/deployment/git_pusher.py` | ✅ | 自动同步 | 已合入 |

| DeployEngine | `harness/deployment/deploy_engine.py` | ✅ | 自动同步 | 已合入 |
| ------ | ------ | :---: | ------ | ------ |
| Skill Canary 部署 | harness/deployment/canary.py | ✅ | Canary/A-B/Shadow/Auto-Rollback 四种模式 | 已合入 |
| Canary Escalation | harness/canary/escalation.py | ✅ | 确定性灰度升级 + 变更控制集成 | 已合入 |
| Canary Recommendation | harness/canary/recommendation.py | ✅ | 灰度比例推荐引擎 | 已合入 |
| Config Hot Reload | harness/infrastructure/hot_reload.py | ✅ | 文件监听回调 + 缓存失效 | 已合入 |

---

## 十九、运行时干预

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| summarize_repo_health | `core/harness/meta/repo_health_scan.py` | ✅ | 自动同步 | 已合入 |
| append_health_snapshot | `core/harness/meta/repo_health_scan.py` | ✅ | 自动同步 | 已合入 |
| summarize_gate_meta | `core/harness/meta/gate_meta_eval.py` | ✅ | 自动同步 | 已合入 |
| record_gate_run | `core/harness/meta/gate_meta_eval.py` | ✅ | 自动同步 | 已合入 |
| debt_findings_from_ledger | `core/harness/meta/physical_merge_gates.py` | ✅ | 自动同步 | 已合入 |
| summarize_envelopes | `core/harness/meta/evidence_envelope.py` | ✅ | 自动同步 | 已合入 |
| allow_release_block | `core/harness/meta/evidence_envelope.py` | ✅ | 自动同步 | 已合入 |
| attach_envelopes_to_issues | `core/harness/meta/evidence_envelope.py` | ✅ | 自动同步 | 已合入 |
| validate_envelope | `core/harness/meta/evidence_envelope.py` | ✅ | 自动同步 | 已合入 |
| envelope_for_gold_block | `core/harness/meta/evidence_envelope.py` | ✅ | 值班板 gold BLOCK 实测信封 | 已合入 |
| gate_duty_status_with_envelopes | `core/harness/meta/evidence_envelope.py` | ✅ | BLOCK 须 allow_release_block 否则 demote watch | 已合入 |
| fold_findings_for_duty | `core/harness/meta/evidence_envelope.py` | ✅ | findings→信封 fold；derived watch / measured block | 已合入 |
| compact_evidence | `core/harness/meta/evidence_envelope.py` | ✅ | 证据去重+高信号采样（默认 cap=8） | 已合入 |
| assert_envelope_integrity | `core/harness/meta/evidence_envelope.py` | ✅ | 非法 confirmed/block 硬拒（ok=False，安全 demote） | 已合入 |
| check_issues_envelope_integrity | `core/harness/meta/evidence_envelope.py` | ✅ | 报告级 integrity_ok / rejected_count | 已合入 |
| assert_evidence_envelope_integrity | `core/api/core_facade.py` | ✅ | CoreFacade 硬拒假 confirmed 信封 | 已合入 |
|_gold_trend_summary | `core/harness/meta/org_harness_metrics.py` | ✅ | 自动同步 | 已合入 |
| _gold_trend_points | `core/harness/meta/org_harness_metrics.py` | ✅ | 自动同步 | 已合入 |
| veto_reason_from_report | `core/harness/meta/testability_gate.py` | ✅ | 自动同步 | 已合入 |
| enrich_files_from_workspace | `core/harness/meta/testability_gate.py` | ✅ | 自动同步 | 已合入 |
| load_testability_config | `core/harness/meta/testability_gate.py` | ✅ | 自动同步 | 已合入 |
| evaluate_diff_snippets | `core/harness/meta/testability_gate.py` | ✅ | 自动同步 | 已合入 |
| evaluate_files | `core/harness/meta/testability_gate.py` | ✅ | 自动同步 | 已合入 |
| evaluate_testability_gate | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| evaluate_physical_merge_gates | `core/api/core_facade.py` | ✅ | 自动同步 | 已合入 |
| check_shape | `core/harness/meta/physical_merge_gates.py` | ✅ | 自动同步 | 已合入 |
| check_inflation | `core/harness/meta/physical_merge_gates.py` | ✅ | 自动同步 | 已合入 |
| collect_diff_stats | `core/harness/meta/physical_merge_gates.py` | ✅ | 自动同步 | 已合入 |
| load_physical_gates_config | `core/harness/meta/physical_merge_gates.py` | ✅ | 自动同步 | 已合入 |
| evaluate_diff | `core/harness/meta/physical_merge_gates.py` | ✅ | 自动同步 | 已合入 |
| record_intervention | `core/harness/intervention/howl.py` | ✅ | 自动同步 | 已合入 |
| summarize_gold_regression | `core/harness/meta/org_harness_metrics.py` | ✅ | 自动同步 | 已合入 |
| aggregate_org_harness | `core/harness/meta/org_harness_metrics.py` | ✅ | 自动同步 | 已合入 |
| collect_org_harness | `core/harness/meta/org_harness_metrics.py` | ✅ | 自动同步 | 已合入 |
| build_duty_board | `core/harness/meta/org_harness_metrics.py` | ✅ | Governance 值班板裁决（go/watch/block/unavailable；禁假成功率） | 已合入 |
| load_duty_board_thresholds | `core/harness/meta/org_harness_metrics.py` | ✅ | YAML/env/seed 加载值班阈值 bands | 已合入 |
| load_adoption_snapshot | `core/harness/meta/org_harness_metrics.py` | ✅ | HITL/Howl 快照并入 duty_board | 已合入 |
| set_model_override / clear_model_override | `harness/utils/model_injection.py` | ✅ | 自动同步 | 已合入 |
| _model_overrides | `harness/utils/model_injection.py` | ✅ | 自动同步 | 已合入 |
| MetaAgent / get_meta_agent | `harness/meta/meta_agent.py` | ✅ | 数据驱动元认知分析（失败/健康信号聚合 → 策略建议） | 已合入 |

| MetaSuggestion | `harness/meta/meta_agent.py` | ✅ | area/problem/suggestion/priority/evidence | 已合入 |
| ------ | ------ | :---: | ------ | ------ |
| Howl Intervention | harness/intervention/howl.py | ✅ | Agent 停滞/退化检测 + redirect/clarify/fallback策略；`get_howl_stats` 计数接入 adoption-metrics / Governance「Howl 干预次数」 | 已合入 |
| 数字人运营意图移交 | `apps/digital_human/service/operational_handoff.py` + `voice_pipeline` + FloatingDigitalHuman CTA | ✅ | 部署/审批/启动构建等不代执行；`[ACTION:handoff:/path]` → UI 确认卡片再跳转；**已在目标路由则不展示 CTA**；生成物不适用（平台顾问横切） | 本批 |
| RunState Restatement | harness/restatement/run_state.py | ✅ | 结构化/版本化/人可编辑的进度制品 | 已合入 |

---

## 二十、Arena & 调度

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| WakeAgentTool | `apps/tools/wake_agent_tool.py` | ✅ | 自动同步 | 已合入 |
| VoiceLoopTool | `apps/tools/voice_loop_tool.py` | ✅ | 自动同步 | 已合入 |

| Swarm (Darwin Arena) | `harness/execution/swarm.py` | ✅ | 自动同步 | 已合入 |
| ------ | ------ | :---: | ------ | ------ |
| Darwin Arena | core/apps/eval/arena/arena.py | ✅ | 多Agent竞技，Bayesian Elo评分 + Champion晋升 | 已合入 |
| Arena Regression | core/apps/eval/arena/regression.py | ✅ | Champion 能力退化检测 | 已合入 |
| Cron Scheduler | harness/scheduler/cron.py | ✅ | 定时任务调度 | 已合入 |
| AutoSmoke Scheduler | harness/smoke/autoscheduler.py | ✅ | 自动冒烟测试调度执行 | 已合入 |

---

## 二十一、平台治理

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| run_smoke | `scripts/smoke_capability_critical_paths.py` | ✅ | Phase D：关键路径 static/live 冒烟入口 | 已合入 |
| check_stats_fresh | `scripts/verify_capability_consistency.py` | ✅ | Phase C：AUTO-STATS 全文新鲜度门禁（章节实算） | 已合入 |
| render_stats_block | `scripts/verify_capability_consistency.py` | ✅ | Phase C：由章节 ✅/⚠️ 渲染统计表块 | 已合入 |
| audit_registry | `scripts/verify_registry_provides_ast.py` | ✅ | 自动同步 | 已合入 |
| run_checks | `scripts/verify_capability_truth.py` | ✅ | 自动同步 | 已合入 |
| TenantStore | `aiPlat-platform/tenants/tenant_store.py` | ✅ | 自动同步 | 已合入 |
| DomainMaturity | `apps/evaluation/domain_maturity.py` | ✅ | 自动同步 | 已合入 |
| ScenarioSelector | `apps/evaluation/scenario_selector.py` | ✅ | 自动同步 | 已合入 |
| PathPlanner | `apps/evaluation/path_planner.py` | ✅ | 自动同步 | 已合入 |
| ScoringEngine | `apps/evaluation/scoring_engine.py` | ✅ | 自动同步 | 已合入 |
| GovernancePipeline | `apps/evaluation/governance_pipeline.py` | ✅ | 自动同步 | 已合入 |
| authenticator | aiPlat-platform/auth/authenticator.py | ✅ | 自动同步 | 已合入 |
| pdf_render | aiPlat-platform/kb/poc/pdf_render.py | ✅ | 自动同步 | 已合入 |
| prompt_app | apps/prompt/api/prompt_app.py | ✅ | 自动同步 | 已合入 |
| entropy | api/routers/entropy.py | ✅ | 自动同步 | 已合入 |
| roles | apps/value/api/roles.py | ✅ | 角色CRUD + `override_strategy` + `update_agent_role` | 已合入 |
| Roles Schemas | core/schemas_roles.py | ✅ | `RoleAgentUpdateRequest` + `RoleStrategyOverrideRequest` | 已合入 |
| workspace_packages | api/routers/workspace_packages.py | ✅ | 自动同步 | 已合入 |
| workspace_agents | api/routers/workspace_agents.py | ✅ | 自动同步 | 已合入 |
| Agent 防重复 | `core/management/agent_manager.py` + `POST /workspace/agents/dedupe` | ✅ | display_name+skills/tools 指纹复用；清理同名重复 | 已合入 |
| Agent 配置 AI 审核（含工具/技能上架门禁 + 模型策略） | `POST /workspace/agents/{id}/audit`（`workspace_agents.audit_agent_config`；可选 body `AgentAuditRequest.sop_body`/`system_prompt` 审编辑草稿） | ✅ | Tool/Skill/MCP/子Agent/Workflow 绑定存在性；**引擎 Skill 可直接绑定**（`engine_skill_binding` info）；**通过态可见**（`tool_binding_ok` / `mcp_binding_ok` / `sub_agent_binding_ok` / `workflow_binding_ok` / `sop_content_ok` / `prompt_md_ok`）；**SOP 结构门禁**（`_audit_agent_sop_content`）；**AGENT.md 正文质量**（`audit_agent_md`→`prompt_audit_to_issues`：模糊形容词/流水线交接/正文长度）；**编辑页草稿覆盖**（`sop_body`/`system_prompt`，info `audit_draft_sop`）；**一键追加 SOP 骨架**（`append_sop_appendix`：角色/流程/目标/质量约束/交接协议；`append_sop_skill_refs`）；summary 含 `fixable`/`unfixable`；工作区 Skill 须 published/listed；模型按 infra purpose；toolset/loop/permissions/流水线；仅 info 不降健康度 | 已合入 · 生成物适用（平台横切；生成 Agent 部署后走同一 audit） |
| Skill 配置 AI 审核 | `POST /workspace/skills/{id}/audit` + `apply-lint-fix`（`EditSkillModal`/`AssetAuditPanel`） | ✅ | 归一 skill lint/fixes；一键应用 auto_applicable 修复 | 已合入 |
| Skill 意图绑定筛选 | `detectSkillBindIntent` / `toolMatchesIntent` / `mcpMatchesIntent` / `permissionChipsForIntent` / `ioHintForIntent`（`aiPlat-management/frontend/src/components/workspace/skillBindingIntent.ts`） | ✅ | 按描述启发式区分 upload/file_write/http 等，过滤可绑 Tool/MCP 与权限芯片 | 已合入 |
| Skill 绑定能力选择器 | `SkillBoundCapabilitiesPicker` + `SkillBoundToolsPicker` + `SkillBoundMcpsPicker` + `SkillPermissionChips`（`EditSkillModal`） | ✅ | 编辑页按意图筛选绑定 tools/mcp_ids，并写入 metadata；上传类要求至少绑一项 | 已合入 |
| 执行后产物质量复核 | `review_execution_output` + `resolve_review_io_from_store` + `pick_embedded_quality_review` + `POST /skills|workspace/skills|agents|workspace/agents/{id}/review-output`（`ExecutionQualityReviewPanel`） | ✅ | PRD 门：soft AC / FR≥3 / …；架构门：`public_cloud_photo_storage` / **`invented_third_party_api`（禁编造钉钉接口）** / sections；**编码硬门**：`language_mismatch` / `off_spec_coding` / `autoreview_incomplete` / **`missing_auth_todo` / `dangling_local_import`**（+ thin/clarify）经 `quality_review_blocks_success` 阻断假绿；**`_ensure_auth_todo_comment` 确定性写入 `// TODO: auth`（禁 markdown 冒充；避免 LLM 二次修复导致 step_2 hang）**；**AGENT.md `preferred_language` → `_inject_preferred_language_into_skill_args`（任务文案 > preferred > 模型默认；`_language_locked`）**；「禁止 Python」不计为要求 Python；**`skill_delivery=once` 主交付后自动跟跑 `autoreview`**；空 `output` 从 store 回填 | 已合入 · 生成物适用（执行横切；按产物形状分叉，不按 Agent 复制 UI） |
| 执行结果统一结构化展示 | `StructuredSkillOutput` + `GenericObjectOverview`（`ExecuteResultPanel` / Agent·Skill 执行弹窗） | ✅ | 默认按 `output_schema` 排序/标签渲染任意 JSON；`x-display-profile`/`document_type` 可选启用 PRD/架构专属布局；新 Skill 改契约即可，无需新 Modal | 已合入 · 生成物适用（管理端执行横切） |
| Stream 孤儿执行回收 | `GET /executions/{id}/status` orphan_watchdog + `llm_generate_stall_seconds` / `release_session_locks_for_run` / stream wall `asyncio.wait_for` | ✅ | stall 默认 **max(360, llm+180)**（旧 +90/240 误杀 run-b6f2~337s / run-870f~359s）；按 syscall `args.timeout_seconds+180`；**skill/tool 仍 running 时不因嵌套 generate stall 孤儿**；**`lock_expired_stale` 仅曾持锁**；Agent wall=`agent_stream_timeout_seconds`；**skill_delivery=once 后假 running → finalize completed** | 已合入 |
| skill_delivery 即时收尾 | `finalize_agent_after_skill_delivery`（observe + status orphan） | ✅ | ReAct `skill_delivery_once` / 对话型 `auto_done` 后立即 upsert Agent completed + 关掉残留 syscall；POST_LOOP 硬超时防 SECI 楔死；orphan 不把编码 Agent 的 premature auto_done 当完成 | 已合入 · 生成物不适用（平台试跑横切） |
| 本地 LLM 卡死恢复 | `core/harness/utils/local_llm_recover.py` | ✅ | `unload_local_llm_best_effort` — orphan/LLM timeout 后 keep_alive=0 卸载，避免 to_thread 僵尸请求堵队列 | 已合入 |
| 本地 LLM 单飞闸 | `local_llm_inflight` + `looks_like_local_llm`（`sys_llm_generate` 接线） | ✅ | 跨 event-loop `threading.Semaphore` 序列化 Ollama/LM Studio generate；远程 API 透传；防嵌套 episodic LLM 与主 ReAct generate 抢占 llama-server | 已合入 · 生成物不适用（平台执行横切） |
| ReAct 热路径无嵌套 LLM | `MemoryManager.save_interaction`（rule summary + bg polish） | ✅ | primary `sys_llm_generate` 成功后禁止 `await` episodic `sys_llm_generate`；规则摘要同步、LLM polish/scoring 后台 `skip_claude_md`；消除 generate=success 后无 routing_decision 的间歇楔死 | 已合入 · 生成物不适用（Harness 横切） |
| Syscall 运行中收口 | `ExecutionStore.close_running_syscall_events` | ✅ | 将 run 下 status=running 的 syscall 行翻转为 timeout/failed，轨迹不再假「执行中」 | 已合入 |
| Workflow 阶段产物质量复核 | `review_pipeline_stage` → state `_quality_review_{stageId}`（`WorkflowRunPage` / `WorkflowCanvas` 输出区） | ✅ | 按节点绑定 Skill/Agent/Tool 复核阶段产物；PRD 规则仅对该阶段输出形状触发，不套整条 workflow；画布 `skills`→`required_skills` 已归一 | 已合入 · 生成物适用（builder 已接线：pipeline 状态透传） |
| 执行质量一键写 SOP | `apply_quality_sop_for_skill_id` + `POST /skills|workspace/skills/{id}/apply-quality-fix` | ✅ | 按 issue_codes 幂等双写 engine+~/.aiplat SKILL.md；面板「一键修复」+「用同一用例重跑验证」；Agent 一键写绑定 Skill | 已合入 |
| 质量铁律已在→按失败点重跑 | `probe_quality_sop_markers` + `build_fail_constraint_overlay` → `primary_action=rerun_with_fail_constraints`；面板主 CTA「按失败点重跑」；`appendFailConstraintOverlay` | ✅ | 铁律 marker 已在 SKILL/AGENT 时降级一键修复，重跑注入失败约束 | 已合入 · 生成物适用（执行横切） |
| 管理端执行会话隔离 | `mint_execute_session_id`（Skill/Agent/Tool/Graph/gateway/runs retry·Job） | ✅ | 空/`default` 会话键替换为 `{kind}-exec-{target}-{uuid}`，避免 session lane 泄漏锁导致排队空图；MCP 直连 JSON-RPC 不走该锁 | 已合入 · 生成物不适用（平台试跑横切） |
| 内联交付→stock autoreview | `staged_inline_worktree` + `_git_work_tree` | ✅ | 物化 `## FILE` 为临时 worktree，经 skill 参数传 cwd；禁止进程级 `GIT_*` 跨 LLM；`load_diff` 超时+`to_thread`；staging 失败不扫 monorepo | 已合入 · 生成物适用（执行横切） |
| autoreview 自动路由 | `resolve_review_routing` | ✅ | `panel=auto` 按 focus/diff 安全信号选单引擎或 panel（quick/deep）；显式 true/false 可覆盖；结果回传 `routing` | 已合入 · 生成物适用（执行横切） |
| Tool 配置 AI 审核 | `POST /tools/{name}/audit`（`aiPlat-management/frontend/src/pages/Core/Tools/Tools.tsx` 编辑弹窗） | ✅ | description/parameters 最小 schema/status/源码语法；一键补描述或 parameters | 已合入 |
| MCP 配置 AI 审核 | `POST /workspace/mcp/servers/{name}/audit`（`EditMcpModal`） | ✅ | validate_mcp_server + 运行时字段；HTTP/stdio 连通性探测（仅报告）；**证据填充** url/command（env/简介 HTTPS，禁占位）；**allowed_tools** 从 policy.yaml / 已发现工具缓存写入（无名单不编造；runtime 已有白名单则不重复告警） | 已合入 · 生成物适用（平台横切） |
| Workflow 配置 AI 审核 | `POST /platform/workflows/{id}/audit`（`WorkflowCanvas`） | ✅ | 画布 data.type/config；Agent/Tool/HTTP/Condition 必填；孤立节点与环路；名称描述可一键写回；HTTP 节点 url 仅从节点说明中的真实地址一键写入；**Agent/Tool 节点缺 id 时按标题精确/slug/唯一别名匹配工作区目录，不对不上时不编造** | 已合入 · 生成物适用（平台横切） |
| Workflow 防重复 | `core/management/workflow_manager.py` + `POST /platform/workflows/dedupe` | ✅ | name+节点指纹复用；清理同名同构图重复 | 已合入 |
| wiki_ontology_patterns | api/routers/wiki_ontology_patterns.py | ✅ | 自动同步 | 已合入 |
| wiki_ontology_domains | api/routers/wiki_ontology_domains.py | ✅ | 自动同步 | 已合入 |
| fde_domain_ops | apps/fde/api/fde_domain_ops.py | ✅ | 自动同步 | 已合入 |
| fde_pipeline | apps/fde/api/fde_pipeline.py | ✅ | 自动同步 | 已合入 |
| fde_handover_v2 | apps/fde/api/fde_handover_v2.py | ✅ | 自动同步 | 已合入 |
| fde_sessions_compare | apps/fde/api/fde_sessions_compare.py | ✅ | 自动同步 | 已合入 |
| mcp_admin | api/routers/mcp_admin.py | ✅ | 自动同步 | 已合入 |
| fde_sessions_v2 | apps/fde/api/fde_sessions_v2.py | ✅ | 自动同步 | 已合入 |
| wiki_ontology_sql | api/routers/wiki_ontology_sql.py | ✅ | 自动同步 | 已合入 |
| fde_diagnostics_v2 | apps/fde/api/fde_diagnostics_v2.py | ✅ | 自动同步 | 已合入 |
| wiki_proposals | api/routers/wiki_proposals.py | ✅ | 自动同步 | 已合入 |
| fde_overview | apps/fde/api/fde_overview.py | ✅ | 自动同步 | 已合入 |
| fde_validate | apps/fde/api/fde_validate.py | ✅ | 自动同步 | 已合入 |
| wiki_markings | api/routers/wiki_markings.py | ✅ | 自动同步 | 已合入 |
| wiki_ontology_engine | api/routers/wiki_ontology_engine.py | ✅ | 自动同步 | 已合入 |
| fde_quality_summary | apps/fde/api/fde_quality_summary.py | ✅ | 自动同步 | 已合入 |
| wiki_field_security | api/routers/wiki_field_security.py | ✅ | 自动同步 | 已合入 |
| fde_acceptance | apps/fde/api/fde_acceptance.py | ✅ | 自动同步 | 已合入 |
| five_products_slice_bundle_export | `core/apps/fde/service/slice_bundle_export.py` + `apps/fde/api/fde_slice.py` + CoreFacade | ✅ | 首切片：复用 export_pi_bundle 的场景 Bundle 导出（thin）；permission_claims 不可单独授权；生成物适用：已接线（切片路径） | 已合入 |
| five_products_slice_evidence_mvp | `core/apps/fde/service/slice_evidence.py` + `fde_slice` ingest/report + signoff 绑定 | ✅ | 首切片诊断 MVP：Pi+aiPlat 证据→ok/unknown/stale/fail；MB-03 默认 SQLite（`AIPLAT_SLICE_EVIDENCE_STORE=file` 回退）；fp- 验收须 evidence_report_ids；生成物适用：已接线 | 已合入 |
| five_products_slice_evidence_emit | `packages/aiplat-pi-runtime/extensions/slice_evidence_emit.mjs` + `ingest_slice_evidence_from_jsonl` + `POST /fde/slice/evidence/ingest-jsonl` | ✅ | MB-05：Pi 扩展 opt-in 发射 JSONL（AIPLAT_SLICE_EVIDENCE=1）→ ingest；默认关闭不改生产路径；生成物适用：已接线 | 已合入 |
| five_products_slice_offline_policy | `core/apps/fde/service/slice_offline_policy.py` + `POST /fde/slice/offline/evaluate` | ✅ | 对齐 pi-thin-offline TTL/denied_ops；故障注入#4；生成物适用：已接线 | 已合入 |
| export_pi_bundle_mjs_helpers | `scripts/export_pi_bundle.py` | ✅ | 导出时复制 extensions/*.mjs（修复 live Pi 缺 json_body.mjs）；生成物适用：已接线 | 已合入 |
| five_products_slice_offline_policy | `core/apps/fde/service/slice_offline_policy.py` + `POST /fde/slice/offline/evaluate` | ✅ | 对齐 pi-thin-offline：TTL/denied_ops 可审计 deny；生成物适用：待接线 | 已合入 |
| wiki_health_quality | api/routers/wiki_health_quality.py | ✅ | 自动同步 | 已合入 |
| wiki_writeback | api/routers/wiki_writeback.py | ✅ | 自动同步 | 已合入 |
| fde_trends | apps/fde/api/fde_trends.py | ✅ | 自动同步 | 已合入 |
| fde_bootstrap | apps/fde/api/fde_bootstrap.py | ✅ | 自动同步 | 已合入 |
| wiki_evidence | api/routers/wiki_evidence.py | ✅ | 自动同步 | 已合入 |
| fde_manuals | apps/fde/api/fde_manuals.py | ✅ | 自动同步 | 已合入 |
| wiki_semantic_suggestions | api/routers/wiki_semantic_suggestions.py | ✅ | 自动同步 | 已合入 |
| wiki_ontology_export | api/routers/wiki_ontology_export.py | ✅ | 自动同步 | 已合入 |
| wiki_learning | api/routers/wiki_learning.py | ✅ | 自动同步 | 已合入 |
| fde_delivery | apps/fde/api/fde_delivery.py | ✅ | 自动同步 | 已合入 |
| fde_governance | apps/fde/api/fde_governance.py | ✅ | 自动同步 | 已合入 |
| fde_ask | apps/fde/api/fde_ask.py | ✅ | 自动同步 | 已合入 |
| fde_maintenance | apps/fde/api/fde_maintenance.py | ✅ | 自动同步 | 已合入 |
| fde_reports | apps/fde/api/fde_reports.py | ✅ | 自动同步 | 已合入 |
| wiki_loop_triggers | api/routers/wiki_loop_triggers.py | ✅ | 自动同步 | 已合入 |
| wiki_scenes | api/routers/wiki_scenes.py | ✅ | 自动同步 | 已合入 |
| diagnostics_capability | api/routers/diagnostics_capability.py | ✅ | 自动同步 | 已合入 |
| fde_dashboard_v2 | apps/fde/api/fde_dashboard_v2.py | ✅ | 自动同步 | 已合入 |
| schemas_policy | ⚠️ deprecated aiPlat-platform/auth/schemas_policy.py | ✅ | 自动同步 | 已合入 |
| learning_releases | apps/learning/api/learning_releases.py | ✅ | 自动同步 | 已合入 |
| learning_misc | apps/learning/api/learning_misc.py | ✅ | 自动同步 | 已合入 |
| prompt_templates | apps/prompt/api/prompt_templates.py | ✅ | 自动同步 | 已合入 |
| learning_autocapture | apps/learning/api/learning_autocapture.py | ✅ | 自动同步 | 已合入 |
| prompt_eval | aiPlat-platform/apps/eval/api/prompt_eval.py | ✅ | 自动同步 | 已合入 |
| routing_observability | api/routers/routing_observability.py | ✅ | 自动同步 | 已合入 |
| workflow_templates | api/routers/workflow_templates.py | ✅ | 自动同步 | 已合入 |
| workspace_skills | api/routers/workspace_skills.py | ✅ | 自动同步 | 已合入 |
| workspace_tools | api/routers/workspace_tools.py | ✅ | 自动同步 | 已合入 |
| kb_eval | aiPlat-platform/apps/eval/api/kb_eval.py | ✅ | 自动同步 | 已合入 |
| runs_eval | aiPlat-platform/apps/eval/api/runs_eval.py | ✅ | 自动同步；生成物适用：**已接线**（直接评测 builder 生成项目 project_id——生成应用质量评测闭环） | 已合入 |
| skill_evals | aiPlat-platform/apps/eval/api/skill_evals.py | ✅ | 自动同步 | 已合入 |
| catalog | aiPlat-platform/apps/misc/api/catalog.py | ✅ | 自动同步 | 已合入 |

| personas | aiPlat-platform/apps/misc/api/personas.py | ✅ | 自动同步 | 已合入 |
| ------ | ------ | :---: | ------ | ------ |
| Change Control | platform/api/routers/change_control.py | ✅ | 变更请求跟踪/审计/autosmoke强制执行 | 已合入 |
| Tenant Onboarding | platform/api/routers/onboarding.py | ✅ | 租户引导：LLM配置/执行后端/密钥迁移/信任密钥 | 已合入 |
| Quota Manager | platform/governance/quota/quota_manager.py | ✅ | 资源配额管理与强制执行；生成物不适用（理由：平台租户配额强制，生成应用受平台侧约束） | 已合入 |
| Rate Limiter | platform/governance/rate_limit/limiter.py | ✅ | 单进程 in-memory + Redis 分布式令牌桶（原子Lua脚本）；生成物不适用（理由：平台网关限流，生成应用走平台代理） | 已合入 |
| Gateway 请求指标诚实不可用 | `GET /platform/gateway/metrics` | ✅ | 未埋点时返回 `status=unavailable` + `success_rate=null`，**禁止假绿 1.0**；生成物不适用（平台横切） | 已合入 |
| Billing Meter | platform/billing/meter.py | ✅ | 用量计量与计费结算 | 已合入 |
| MQ WriteBack 适配器 | apps/evaluation/knowledge_writeback.py | ✅ | Kafka/RabbitMQ 消息队列写回 + none降级LOG_ONLY | 已合入 |
| KB Intelligence | platform/kb/intelligence/service.py | ✅ | URL抓取/HTML→text/格式检测/视频URL转录 | 已合入 |
| MinerU PDF 提取 | platform/kb/poc/mineru_extract.py | ✅ | 结构化PDF内容提取 + 表格 | 已合入 |
| Video Retrieval | platform/kb/intelligence/video_retrieval.py | ✅ | 时间索引视频内容检索 + 转录对齐 | 已合入 |
| Builder Project Service | platform/builder/builder_project_service.py | ✅ | 全功能应用项目CRUD + 双模式自动路由（agent→配置/code→代码，team_planner mode 判断）+ pass_rate 来源标注（real_pytest/estimated）；PM/PRD 默认模型按 purpose=`agent` 选型（不用 latency-first `chat`，避免落小模型） | 已合入 |
| 生成物契约校验（conformance） | platform/builder/generated_conformance.py + generated_conformance.yaml + builder_project_service.py | ✅ | 注册前契约校验生成 AGENT.md/SKILL.md/agent_manifest：首行 `---`、治理字段、schema 对象格式；**Phase A**：`validate_manifest` 校验 mode/skill_routing/ui_bindings；`multi_agent` 必填 rationale+success_metrics+upgrade_criteria（五条 AND）；**E1** 可选 `architecture_profile`/`execution_backend` 白名单 + 与 agent_type 冲突检测；**E4** 生成 Skill 禁 handler/hybrid（无工厂 handler.py）；不合规跳过注册并记 rejected_artifacts；生成物适用：**已接线** | 已合入 |
| 工厂跑通晋升门（promotion_gate） | platform/builder/promotion_gate.py + promotion_gate.yaml + hop_metrics.py | ✅ | 四维「跑通」+ multi 五条 AND；**Phase C**：hop JSONL 聚合（N/成功率/failed_stage）→ `GET .../promotion` + 部署 `promotion_gate` 快照；**可解释**：每条检查 `how_to_fix`/`missing` + `next_actions`/`summary`，`format_upgrade_fix_hint` 供部署 rejected_artifacts 与 promotion API；生成物适用：**已接线** | 已合入 |
| 成果物安全门（P0-3a） | platform/builder/artifact_security_manifest.py + builder_deploy_mixin | ✅ | `artifact.security.json` canonical SHA-256 + HMAC 签名；SAST/密钥/依赖扫描；prod/staging 强制发布门；`authz_smoke` 可 na（P0-3b）；生成物适用：**已接线** | 已合入 |
| generate_sbom_cyclonedx_lite / build_sbom_attest_bundle / evaluate_mcp_plugin_allowlist / evaluate_p2_1_gate / try_ed25519_sign | `aiPlat-platform/builder/artifact_sbom_attest.py` | ✅ | **P2-1**：CycloneDX-lite SBOM + digest；MCP/插件 allowlist；可选 Ed25519；接入 publish gate；cert=false；生成物适用：**已接线** | 本批 |
| mcp_plugin_allowlist.json | `security/keys/mcp_plugin_allowlist.json` | ✅ | P2-1 默认 MCP/插件允许名单；生成物适用：已接线 | 本批 |
| P2-2 外部渗透 RFP 草案 | `reports/security/P2-2-external-pentest-rfp.md` | ✅ | 60–90 发标范围/交付物；≠报告本身；生成物适用：不适用（采购文档） | 本批 |
| P2-3 正式 IR/披露/认证草案 | `reports/security/P2-3-formal-ir-disclosure-draft.md` | ✅ | SEV+披露+可选认证路径；cert=false；生成物适用：不适用（治理文档） | 本批 |
| security_plan_closeout_check | `scripts/security_plan_closeout_check.py` | ✅ | 改进方案工程收口清单；ops 待办不默认失败；cert=false；生成物适用：不适用（仓库级门禁） | 本批 |
| security_ops_audit | `scripts/security_ops_audit.py` | ✅ | Ops 可审计项（IR 联系人/fail-closed/hard-floor/P2-1 密钥/工程收口）；`--profile-matrix` 干跑；默认报告、`--strict` 可选；cert=false；生成物适用：不适用（仓库级审计） | 本批 |
| P0-2 fail-closed 切流手册 | `reports/security/P0-2-fail-closed-cutover.md` | ✅ | 预发→生产灰度步骤+回滚；≠认证；生成物适用：不适用 | 本批 |
| P0-3b authz pilot Ops CLI/手册 | `scripts/security_authz_pilot_cli.py` + `reports/security/P0-3b-authz-pilot.md` | ✅ | status/dry-run-exit/probe/approve；fixture 干跑≠真人退出≠认证；生成物适用：不适用（仓库级 Ops） | 本批 |
| 安全质量 26 维覆盖矩阵 | `reports/security/security_quality_dimensions.yaml` + `scripts/security_dimensions_report.py` + crosswalk | ✅ | dimension_set_version=1.1；D26 成果物 authz（未重排 D07–D25）；ledger≠accounted≠release≠coverage；`--release-gate`/`--claim-gate`；cert=false；生成物适用：不适用 | 本批 |
| 安全 Wave1–4 工程闸 | `scripts/security_wave_ops.py` + `scripts/security_evidence_card.py` + `scripts/security_d26_promote_check.py` + `reports/security/evidence/wave{1–4}/` | ✅ | W1 不可达归档/IR gitignore/三门禁；W2 sample pin+双签升 D26；W3 证据卡 schema；W4 KVM/SBOM/IR/RFP 脚手架；Ops 真人项仍待；cert=false；生成物适用：不适用（仓库级 Ops） | 本批 |
| 安全发布门单入口（3c） | `scripts/security_publish_gates.py` | ✅ | `--mode ledger\|release\|claim` 包装 dimensions 三门禁；profile-matrix 干跑归档于 wave1；cert=false；生成物适用：不适用（仓库级 Ops） | 本批 |
| 成果物威胁模型门（PR2/PR3） | `security/templates/artifact_threat_model.v1.yaml` + `artifact_security_manifest` threat_model/hash | ✅ | crud/report 强制 pass；legacy na+30d expires；prodish 禁关；双签退出；普通发布 `--release-gate`；声明才 `--claim-gate`；cert=false；生成物适用：**已接线** | 本批 |
| security_ir_contacts | `scripts/security_ir_contacts.py` + `security/ir/contacts*.yaml` | ✅ | P0-IR 联系人 SoT 校验；example≠filled；local gitignore；生成物适用：不适用 | 本批 |
| Ops 收口清单 | `reports/security/ops-closeout-checklist-2026-11-09.md` | ✅ | 人/环境待办；≠认证；生成物适用：不适用 | 本批 |
| 成果物 authz pilot（P0-3b） | platform/builder/artifact_authz_smoke.py + `GET/POST /platform/builder/security/authz-pilot*` | ✅ | CRUD/报表探针；退出=2类×≥3 **pinned** pass（sample_id+git_commit+build_id）+负向+双签；60 日未退出→blocked；`d26_promote_allowed` 后方可升 D26→E；生成物适用：**已接线** | 已合入 |
| Pi 导出安全披露（P0-4） | platform/builder/pi_bundle_export.py `write_pi_security_disclosure` | ✅ | 导出器自动写 `SECURITY_DISCLOSURE.json` + manifest（丢失 PolicyGate/ApprovalGate 等）；禁手写 README 作唯一证据；生成物适用：**已接线** | 已合入 |
| 工厂运行可观测面板（跑到哪/为何卡） | `aiPlat-management/frontend/src/pages/App/Factory/runObsSnapshot.ts` + `index.tsx` + `GET .../promotion` + `resumeFromStage`/`regenerateStage` | ✅ | 失败/HITL/完成时聚合 `_hitl_stage_id`/`_current_stage` + handoff.next/known_issues + promotion next_actions/hop；一键续跑（保留产物）或从此阶段重建；列表卡 `formatCardStuckHint` 短提示；阶段解析 vitest；无新后端；生成物适用：**已接线**（工厂 oversight UI） | 已合入 |
| Agent RACI 责任边界（创建时） | `aiPlat-core/core/apps/common/boundary_hints.py` + `aiPlat-core/core/management/agent_manager.py`（AGENT.md frontmatter）+ AddAgentModal / AssetBoundaryHint + `agent_engineering` Step 0 | ✅ | 可选写入 `raci.{responsible,accountable,consulted,informed}`；边界提示缺 RACI 时提醒「闭环优先单 Agent」；非运行时门禁（升 multi 仍走五条 AND）；生成物适用：**已接线** | 已合入 |
| 工厂动态 spawn 门禁（spawn_policy） | ⚠️ deprecated core/harness/coordination/spawn_policy.py + factory_profile + StageRunner + sys_agent_call | ✅ | Phase B W3：工厂阶段 `allow_dynamic_spawn=False`；ContextVar/state 阻断 DynamicOrchestrator.spawn 与 sys_agent_call 自由委派；非工厂默认允许；生成物适用：**已接线**（构建链契约化） | 已合入 |
| 工厂 Skill hop schema 门（skill_hop_gate） | platform/builder/skill_hop_gate.py + builder_project_service.execute_skill | ✅ | Phase B W4：execute_skill 调用 LLM 前按 SKILL input_schema 校验；缺必填 → 422/结构化错误 + failed_stage=tool_selection + handoff 五字段；生成物适用：**已接线** | 已合入 |
| 工厂 hop 度量（hop_metrics） | platform/builder/hop_metrics.py | ✅ | Phase C W5：execute_skill 每次写入 JSONL；aggregate + evaluate_project_run_through；`derive_test_evidence` 从 `last_test_report`/state 推导 real_tests+物理证据（run_tests/部署/promotion API 共用）；无 failed_stage 的失败剔除出有效成功率；生成物适用：**已接线** | 已合入 |
| 工厂多 Agent 只读基线（baseline） | ⚠️ deprecated scripts/factory_multi_agent_baseline.py | ✅ | Phase 0→post-ABC：只读采集 multi 占比 / conformance+manifest / spawn 门禁接线 / hop 摘要 / promotion_gate SoT；`--write` 落盘 `~/.aiplat/builder/baselines/`；生成物适用：**不适用**（运维观测脚本，不进入生成应用） | 已合入 |
| 工厂存量 manifest 迁移 | ⚠️ deprecated scripts/migrate_factory_manifests.py | ✅ | 不合规 multi_agent→single + 补 ui_bindings；`.bak` 备份；生成物适用：**不适用**（运维迁移脚本） | 已合入 |
| 工厂晋升门 hop 验收 | scripts/factory_promotion_accept.py | ✅ | 写入 N≥20 hop 样本并调用 evaluate_project_run_through；隔离 HOME 默认；生成物适用：**不适用**（验收脚本） | 已合入 |
| 工厂存量 conformance 修复 | scripts/repair_factory_conformance.py | ✅ | 修复 AGENT.md/SKILL.md：围栏残留 / input→input_schema / triggers∈description / 缺治理字段；`.bak` 备份；生成物适用：**不适用**（运维修复脚本） | 已合入 |
| 工厂真实 hop 种子 | scripts/factory_hop_seed_real.py | ✅ | 对 AIPLAT_HOME 真实 project_id 写入 N≥20 hop（同 execute_skill 的 record_hop 路径）并验收晋升；生成物适用：**不适用**（运维验收） | 已合入 |
| workspace Agent 符合度校验（conformance） | platform/builder/agent_conformance.py | ✅ | 校验 workspace AGENT.md 合规（validate_agent_md 单文件 / validate_agents_dir 目录遍历：max_lines≤100、无 model 硬编码、交接 5 字段、输出格式无代码块模板）+ ratchet 门禁（load_baseline / save_baseline / ratchet_diff 基线对比，仅新增违规阻断，§96 架构守卫集成） | 已合入 |
| Builder 流水线启动与安全加固（P0） | platform/builder/builder_project_service.py + platform/api/routers/builder.py + core/harness/execution/pipeline_engine.py | ✅ | start_pipeline/start_pipeline_background 定义并委托 rebuild_project（接线断裂修复，PRD 前置检查）+ PRD 解析 eval→ast.literal_eval（RCE 修复）+_deploy_result_files 路径穿越 _safe_join 防护 + 域注入 _prd 解析修复 + 部署签名 fail-closed（403 拒绝） | 已合入 |
| L2 导入既有代码 | platform/builder/builder_project_service.py + core/harness/execution/pipeline_engine.py | ✅ | import-repo API（zip/路径→manifest→_final_state.imported_repo，zip-slip 防护/密钥过滤/50MB·500文件·2MB 限额/has_tests/missing_deps）+ prompt 注入（行为契约"重写而非合并"+ {path,intent} 意图锚点 + 被引用文件全文）+ skip_pytest_gate 逃生（estimated + 原因）+ Build Log regenerated 警告 + 埋点（>40% 触发 L3 告警） | 已合入 |
| L3 增量合并引擎 | platform/builder/merge_engine.py + core/harness/execution/pipeline_engine.py | ✅ | merge_strategy（full_rewrite/incremental_merge）+ ImpactAnalyzer 影响面分析（Python 一阶 import）+ DiffMerger（unified diff 预览/语法 py_compile/接口 AST 验证/apply 前 deploy.prev 快照）+ 增量行为契约（逐字节一致/UNCHANGED）+ 前端逐文件 diff 审批（通过/驳回） | 已合入 |
| L4 多模块编排（后端） | platform/builder/cross_module.py + builder_project_service.py | ✅ | modules CRUD（modules.json 语义，单模块隐式兼容）+ import-repo/rebuild 支持 module_id（模块级 imported/）+ CrossModuleAnalyzer（API/entity/事件契约引用→模块依赖图+影响闭包）+ ModuleOrchestrator（拓扑顺序编排，未受影响模块不重跑）+ cross-module-impact/module-orchestrate 端点 + v1.5 跨模块 merge 契约门禁（verify_changed_module_contracts） | 已合入 |
| L4.5 数据库迁移编排 | platform/builder/schema_migration.py + builder_project_service.py | ✅ | SchemaExtractor（AST：SQLAlchemy/Pydantic 模型提取）+ SchemaDiffAnalyzer（字段/表增删改 + destructive 判定）+ MigrationGenerator（up/down DDL 成对）+ migration-preview/apply/rollback 端点（破坏性需显式确认）+ 跨模块字段引用阻断 + 迁移历史（append-only） | 已合入 |
| L5 发布流水线 | platform/builder/release_engine.py + builder_project_service.py | ✅ | 版本化产物（releases/v{ts}/current + 指针）+ 发布状态机（building→ready→canary→full→rolled_back）+ 金丝雀灰度（提升全量/回滚）+ 迁移先行门禁 + infra deploy_service 可选集成（AIPLAT_L5_INFRA_DEPLOY）+ 版本历史 append-only | 已合入 |
| 租户自助入驻 | [API] — register/verify-email | ✅ | 注册→邮箱验证→激活→返回API Key | 已合入 |
| 租户自助门户 | [API] — tenant/* | ✅ | 仪表板/API Key管理/用量/计费面板 | 已合入 |
| 运营大盘 | [API] — ops/overview | ✅ | 跨租户聚合：租户数/Token/活跃度，platform_admin only | 已合入 |
| 市场发布工作流 | [API] — marketplace/publish + submissions approve/reject；`skill_marketplace.publish_submissions` + CoreFacade | ✅ | 提交→SkillSimulator预检→**持久化** `pending_review`→`GET /marketplace/submissions`→approve（listed=1）/reject；**非**「生态互通完成」（无真实公网/GitHub MCP；有 hermetic 本地 stdio E2E）；生成物适用：已接线（上架横切） | 本批 |
| Claude Plugin MCP 自动注册 | `asset_installer._adapt_claude_plugin` + `sync_mcp_runtime` | ✅ | `mcp/*.json`→`~/.aiplat/mcps/<id>/server.yaml` + COMPAT connectable；断连不假绿；生成物适用：已接线 | 本批 |
| Asset SecureScan + 多数不能用硬门 | `harness/maintenance/asset_secure_scan.py` + `apply_majority_import_gate` | ✅ | zip/tree 拒绝 traversal/危险后缀/zip-bomb；assets 多数 blocked→`import_failed`；生成物适用：已接线（导入横切） | 本批 |
| InstallReport 字段对齐 | `normalize_asset_report_row` / `wrap_install_report` + Tool discovery | ✅ | `schema=aiplat.install_report.v0`；kind/id/tier/schedulable/ui_state/actions_required/issues；生成物适用：已接线 | 本批 |
| MessagingGateway | harness/infrastructure/gateway/messaging.py | ✅ | 飞书/企业微信/Slack三渠道通知，Pipeline失败自动广播 | 已合入 |

---

## 二十二、Infra 基础设施

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| InfraBridge | `harness/infrastructure/infra_bridge.py` | ✅ | 自动同步 | 已合入 |
| create_llm_client | `aiPlat-infra/infra/llm/factory.py` | ✅ | 自动同步 | 已合入 |
| ModelManager | `aiPlat-infra/infra/management/model/manager.py` + `config/providers.yaml` | ✅ | 自动同步；provider 生态 30 家族（2026-08-24 一批 8 + 2026-08-25 二批 8 + 三批 8：gemini/nvidia/huggingface/upstage/arcee/zai/xiaomi/nous，YAML 驱动零代码） | 已合入 |
| infra_api_token | `aiPlat-infra/infra/management/api/auth.py` | ✅ | 管理 API token；非 loopback 无 token 拒绝启动 | 已合入 |
| is_loopback_host | `aiPlat-infra/infra/management/api/auth.py` | ✅ | 127.0.0.1/localhost/::1 判定 | 已合入 |
| sensitive_data | `aiPlat-infra/infra/logging/filters/sensitive_data.py` | ✅ | 自动同步 | 已合入 |
| console_formatter | `aiPlat-infra/infra/logging/formatters/console_formatter.py` | ✅ | 自动同步 | 已合入 |
| json_formatter | `aiPlat-infra/infra/logging/formatters/json_formatter.py` | ✅ | 自动同步 | 已合入 |

| text_formatter | `aiPlat-infra/infra/logging/formatters/text_formatter.py` | ✅ | 自动同步 | 已合入 |
| ------ | ------ | :---: | ------ | ------ |
| Model Health Checker | infra/management/model/health_checker.py | ✅ | 模型可用性/延迟/质量健康监控 | 已合入 |
| Local Model Scanner | infra/management/model/local_model_scanner.py | ✅ | 自动发现 Ollama/LM Studio/vLLM/oMLX 本地模型 | 已合入 |
| Model Quality Validator | infra/management/model/quality_validator.py | ✅ | 输出质量验证 + 基准评分 | 已合入 |
| Model Latency Tracker | infra/management/model/latency_tracker.py | ✅ | 每模型延迟跟踪 + 滑动窗口统计 | 已合入 |
| Multi-Backend Cache | infra/cache/ | ✅ | Redis/Memory/File 三后端缓存 + 工厂模式 | 已合入 |
| Multi-Backend Vector | infra/vector/ | ✅ | FAISS/Chroma/Milvus/Pinecone 多后端向量存储 | 已合入 |
| Multi-Backend Messaging | infra/messaging/ | ✅ | Kafka/RabbitMQ/Redis 消息队列 | 已合入 |
| Multi-Database | infra/database/ | ✅ | SQLite/MySQL/PostgreSQL/MongoDB + 连接池 | 已合入 |
| Multi-Backend Storage | infra/storage/clients.py | ✅ | S3/MinIO/Local 文件对象存储 | 已合入 |
| File Watcher | infra/management/file_watcher.py | ✅ | 跨进程文件监听 + 回调注册，支持热重载 | 已合入 |
| PlatformDB 持久化 | storage/platform_db.py | ✅ | 统一 SQLite 持久化：tenants/api_keys/quotas/billing 4表 | 已合入 |

---

## 二十三、核心API统一入口

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| ------ | ------ | :---: | ------ | ------ |
| Intent API (Unified) | core/api/intents.py | ✅ | 三统一意图：core_chat, core_execute, core_query | 已合入 |
| CoreFacade | ⚠️ deprecated core/api/core_facade.py | ✅ | 统一门面，84K行暴露所有核心能力 | 已合入 |
| CoreFacade Graph API | aiPlat-core/core/api/core_facade.py:get_graph_health/get_graph_neighbors/get_graph_sessions | ✅ | 图谱健康状态 + 邻居查询 + 会话图查询，经 CoreFacade 暴露 | 已合入 |
| CoreFacade Wiki API | aiPlat-core/core/api/core_facade.py:wiki_search_pages | ✅ | Wiki 全文搜索，经 CoreFacade 暴露 | 已合入 |
| ContextService | core/services/context_service.py | ✅ | 完整对话上下文管理 + 记忆集成 | 已合入 |
| ConfigRegistry | core/services/config_registry_store.py | ✅ | 版本化/哈希校验的配置注册中心 | 已合入 |
| ExecutionStore | core/services/execution_store/ | ✅ | 综合执行/审计存储 + Schema管理；`default_execution_db_path`/`reset_execution_store`（AIPLAT_HOME 优先，pytest hermetic） | 已合入 |

---

## 二十四、编排系统

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| ChainPlanner | `aiPlat-core/core/orchestration/chain_planner.py` | ✅ | 自动同步 | 已合入 |

| IntentAnalyzer | `aiPlat-core/core/orchestration/intent_analyzer.py` | ✅ | 自动同步 | 已合入 |
| ------ | ------ | :---: | ------ | ------ |
| Pipeline Orchestrator | core/orchestration/orchestrator.py | ✅ | 多步流水线编排 + 能力映射 | 已合入 |
| Capability Mapper | core/orchestration/capability_mapper.py | ✅ | Intent→Capability→Executor 解析链 | 已合入 |
| Chain Planner | core/orchestration/chain_planner.py | ✅ | 执行链拓扑规划 | 已合入 |
| Intent Analyzer | core/orchestration/intent_analyzer.py | ✅ | 意图分类与分解 | 已合入 |
| RunEventTimeline | `frontend/src/components/Builder/RunEventTimeline.tsx` | ✅ | Pipeline run 事件回放 UI（seq/type/payload 时间线） | 已合入 |
| list_run_events | `core/api/routers/runs.py` | ✅ | GET /runs/{run_id}/events 事件源回放查询 | 已合入 |
| fork_run_from_events | `core/harness/execution/pipeline_run_store.py` | ✅ | 事件源纯度——Fork 会话：折叠源事件→新 run 继承分叉点（stage/pass_rate），pipeline_forked 记录血缘 | 已合入 |
| list_forked_runs | `core/harness/execution/pipeline_run_store.py` | ✅ | Fork 血缘查询（parent_run_id→子 run_ids）；POST /pipeline/pipelines/runs/{id}/fork + GET /{id}/forks | 已合入 |

---

## 二十五、管理 & 质量

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| validate_card | `scripts/security_evidence_card.py` | ✅ | 自动同步 | 已合入 |
| run_wave1 | `scripts/security_wave_ops.py` | ✅ | 自动同步 | 已合入 |
| evaluate_pilot_exit | `aiPlat-platform/builder/artifact_authz_smoke.py` | ✅ | 自动同步 | 已合入 |
| run_authz_smoke | `aiPlat-platform/builder/artifact_authz_smoke.py` | ✅ | 自动同步 | 已合入 |
| load_contacts | `scripts/security_ir_contacts.py` | ✅ | 自动同步 | 已合入 |
| run_ops_audit | `scripts/security_ops_audit.py` | ✅ | 自动同步 | 已合入 |
| check_engineering | `scripts/security_plan_closeout_check.py` | ✅ | 自动同步 | 已合入 |
| evaluate_publish_gate | `aiPlat-platform/builder/artifact_security_manifest.py` | ✅ | 自动同步 | 已合入 |
| build_and_gate_for_dir | `aiPlat-platform/builder/artifact_security_manifest.py` | ✅ | 自动同步 | 已合入 |
| normalize_raci | `core/apps/common/boundary_hints.py` | ✅ | 自动同步 | 已合入 |
| management_api_token | `aiPlat-management/management/auth.py` | ✅ | 管理面 token；非 loopback 无 token 拒绝启动 | 已合入 |
| assert_bind_allowed | `aiPlat-management/management/auth.py` | ✅ | 非本机监听必须已配置管理面 token | 已合入 |
| core_api_token | `aiPlat-core/core/api/bind_gate.py` | ✅ | core 边缘 token；非 loopback 无 token 拒绝启动 | 已合入 |
| assert_core_bind_allowed | `aiPlat-core/core/api/bind_gate.py` | ✅ | 非本机监听必须已配置 AIPLAT_CORE_API_TOKEN 或 AIPLAT_API_KEY | 已合入 |
| CoreTokenMiddleware | `aiPlat-core/core/api/bind_gate.py` | ✅ | token 配置后除 GET /health 外要求 Bearer / X-AIPLAT-CORE-TOKEN | 已合入 |
| platform_api_token | `aiPlat-platform/auth/bind_gate.py` | ✅ | platform 边缘 token；非 loopback 无 token 拒绝启动 | 已合入 |
| assert_platform_bind_allowed | `aiPlat-platform/auth/bind_gate.py` | ✅ | 非本机监听必须已配置 AIPLAT_PLATFORM_API_TOKEN 或 AIPLAT_API_KEY | 已合入 |
| PlatformTokenMiddleware | `aiPlat-platform/auth/bind_gate.py` | ✅ | token 配置后除 GET /health 外要求 Bearer / X-AIPLAT-PLATFORM-TOKEN | 已合入 |
| app_api_token | `aiPlat-app/api/auth.py` | ✅ | 应用静态托管 token；非 loopback 无 token 拒绝启动 | 已合入 |
| assert_app_bind_allowed | `aiPlat-app/api/auth.py` | ✅ | 非本机监听必须已配置 AIPLAT_APP_API_TOKEN | 已合入 |
| session_file_under_root | `aiPlat-app/api/rest/routes.py` | ✅ | 会话静态文件必须落在 current 目录内 | 已合入 |
| channel_unsigned_allowed | `aiPlat-app/api/auth.py` | ✅ | 渠道验签缺 secret 时默认拒绝 | 已合入 |
| extractInboxItemId | `packages/aiplat-pi-runtime/extensions/enterprise_approval.ts` | ✅ | 自动同步 | 已合入 |
| waitForUnattended | `packages/aiplat-pi-runtime/extensions/enterprise_approval.ts` | ✅ | 自动同步 | 已合入 |
| listUnattendedInbox | `packages/aiplat-pi-runtime/extensions/enterprise_approval.ts` | ✅ | 自动同步 | 已合入 |
| attendanceInjectFields | `packages/aiplat-pi-runtime/extensions/enterprise_approval.ts` | ✅ | 自动同步 | 已合入 |
| buildRunObsSnapshot | `aiPlat-management/frontend/src/pages/App/Factory/runObsSnapshot.ts` | ✅ | 自动同步 | 已合入 |
| render_l3_duty_markdown | `aiPlat-platform/delivery/l3_duty_desk.py` | ✅ | 自动同步 | 已合入 |
| build_l3_duty_desk | `aiPlat-platform/delivery/l3_duty_desk.py` | ✅ | 自动同步 | 已合入 |
| render_monthly_ops_markdown | `aiPlat-platform/delivery/monthly_ops_report.py` | ✅ | 自动同步 | 已合入 |
| build_monthly_ops_report | `aiPlat-platform/delivery/monthly_ops_report.py` | ✅ | 自动同步 | 已合入 |
| resolveToolAllowlist | `packages/aiplat-pi-runtime/extensions/enterprise_tools.ts` | ✅ | 自动同步 | 已合入 |
| envCitationExpandable | `packages/aiplat-pi-runtime/extensions/enterprise_kb_citation.ts` | ✅ | 自动同步 | 已合入 |
| list_kb_health_archives | `aiPlat-platform/delivery/kb_health_archive.py` | ✅ | 自动同步 | 已合入 |
| archive_kb_health_report | `aiPlat-platform/delivery/kb_health_archive.py` | ✅ | 自动同步 | 已合入 |
| kb_cache_stats | `aiPlat-platform/delivery/cost_report.py` | ✅ | 自动同步 | 已合入 |
| kb_low_confidence_top | `aiPlat-platform/delivery/kb_health.py` | ✅ | 自动同步 | 已合入 |
| kb_miss_top | `aiPlat-platform/delivery/kb_health.py` | ✅ | 自动同步 | 已合入 |
|_bundle_build_meta | `scripts/export_pi_bundle.py` | ✅ | 自动同步 | 已合入 |
| summarize_kb_query_result | `aiPlat-platform/kb/query_telemetry.py` | ✅ | 自动同步 | 已合入 |
| record_kb_query_syscall | `aiPlat-platform/kb/query_telemetry.py` | ✅ | 自动同步 | 已合入 |
| registerEnterpriseKbHealth | `packages/aiplat-pi-runtime/extensions/enterprise_kb_health.ts` | ✅ | 自动同步 | 已合入 |
| render_kb_health_markdown | `aiPlat-platform/delivery/kb_health.py` | ✅ | 自动同步 | 已合入 |
| kb_health_score | `aiPlat-platform/delivery/kb_health.py` | ✅ | 自动同步 | 已合入 |
| build_kb_health_report | `aiPlat-platform/delivery/kb_health.py` | ✅ | 自动同步 | 已合入 |
| render_cost_report_markdown | `aiPlat-platform/delivery/cost_report.py` | ✅ | 自动同步 | 已合入 |
| build_delivery_cost_report | `aiPlat-platform/delivery/cost_report.py` | ✅ | 自动同步 | 已合入 |
| write_scan_artifacts | `scripts/scan_pi_bundle_delivery.py` | ✅ | 自动同步 | 已合入 |
| extractKbSourceItems | `packages/aiplat-pi-runtime/extensions/enterprise_kb_citation.ts` | ✅ | 自动同步 | 已合入 |
| formatKbCitationResponse | `packages/aiplat-pi-runtime/extensions/enterprise_kb_citation.ts` | ✅ | 自动同步 | 已合入 |
| _store /_approval_mgr lazy | `aiPlat-platform/api/routers/approvals.py` | ✅ | 自动同步 | 已合入 |
| waitForApproval | `packages/aiplat-pi-runtime/extensions/enterprise_approval.ts` | ✅ | 自动同步 | 已合入 |
| loadApprovalBridgeConfig | `packages/aiplat-pi-runtime/extensions/enterprise_approval.ts` | ✅ | 自动同步 | 已合入 |
| registerEnterpriseApproval | `packages/aiplat-pi-runtime/extensions/enterprise_approval.ts` | ✅ | 自动同步 | 已合入 |
| captureMemory | `packages/aiplat-pi-runtime/extensions/enterprise_memory.ts` | ✅ | 自动同步 | 已合入 |
| loadMemoryBridgeConfig | `packages/aiplat-pi-runtime/extensions/enterprise_memory.ts` | ✅ | 自动同步 | 已合入 |
| registerEnterpriseMemory | `packages/aiplat-pi-runtime/extensions/enterprise_memory.ts` | ✅ | 自动同步 | 已合入 |
| isToolAllowedByGate | `packages/aiplat-pi-runtime/extensions/enterprise_tool_gate.ts` | ✅ | 自动同步 | 已合入 |
| loadToolGateConfig | `packages/aiplat-pi-runtime/extensions/enterprise_tool_gate.ts` | ✅ | 自动同步 | 已合入 |
| registerEnterpriseToolGate | `packages/aiplat-pi-runtime/extensions/enterprise_tool_gate.ts` | ✅ | 自动同步 | 已合入 |
| loadToolProxyConfig | `packages/aiplat-pi-runtime/extensions/enterprise_tools.ts` | ✅ | 自动同步 | 已合入 |
| registerEnterpriseTools | `packages/aiplat-pi-runtime/extensions/enterprise_tools.ts` | ✅ | 自动同步 | 已合入 |
| export_bundle | `scripts/export_pi_bundle.py` | ✅ | 自动同步 | 已合入 |
| loadEnterpriseConfig | `packages/aiplat-pi-runtime/extensions/enterprise_kb.ts` | ✅ | 自动同步 | 已合入 |
| registerEnterpriseKb | `packages/aiplat-pi-runtime/extensions/enterprise_kb.ts` | ✅ | 自动同步 | 已合入 |
| spa_chunk_reload_inject | `aiPlat-management/frontend/proxy_server.py` | ✅ | 自动同步 | 已合入 |
| migrate_one | `scripts/migrate_factory_manifests.py` | ✅ | 自动同步 | 已合入 |
| build_baseline | `scripts/factory_multi_agent_baseline.py` | ✅ | 自动同步 | 已合入 |
| get_promotion_status | `aiPlat-platform/builder/builder_project_service.py` | ✅ | 自动同步 | 已合入 |
| aggregate_hops | `aiPlat-platform/builder/hop_metrics.py` | ✅ | 自动同步 | 已合入 |
| record_hop | `aiPlat-platform/builder/hop_metrics.py` | ✅ | 自动同步 | 已合入 |
| validate_skill_hop_params | `aiPlat-platform/builder/skill_hop_gate.py` | ✅ | 自动同步 | 已合入 |
| gate_skill_hop | `aiPlat-platform/builder/skill_hop_gate.py` | ✅ | 自动同步 | 已合入 |
| disable_dynamic_spawn | `core/harness/coordination/spawn_policy.py` | ✅ | 自动同步 | 已合入 |
| should_skip_dynamic_spawn | `core/harness/coordination/spawn_policy.py` | ✅ | 自动同步 | 已合入 |
| load_promotion_gate | `aiPlat-platform/builder/promotion_gate.py` | ✅ | 自动同步 | 已合入 |
| evaluate_multi_agent_upgrade | `aiPlat-platform/builder/promotion_gate.py` | ✅ | 自动同步 | 已合入 |
| format_upgrade_fix_hint | `aiPlat-platform/builder/promotion_gate.py` | ✅ | 自动同步 | 已合入 |
| evaluate_run_through | `aiPlat-platform/builder/promotion_gate.py` | ✅ | 自动同步 | 已合入 |
| validate_manifest_file | `aiPlat-platform/builder/generated_conformance.py` | ✅ | 自动同步 | 已合入 |
| fix_from_test_report | `aiPlat-platform/builder/builder_project_service.py` | ✅ | 自动同步 | 已合入 |
| bugs_are_media_handler_fixable | `core/harness/execution/factory_fix_plan.py` | ✅ | 自动同步 | 已合入 |
| bugs_are_no_platform_handler_only | `core/harness/execution/factory_fix_plan.py` | ✅ | 自动同步 | 已合入 |
| extract_media_skill_remaps_from_report | `core/harness/execution/factory_fix_plan.py` | ✅ | 自动同步 | 已合入 |
| derive_failed_stages_from_report | `core/harness/execution/factory_fix_plan.py` | ✅ | 自动同步 | 已合入 |
| FROZEN_TEST_CASE_ARTIFACTS | `core/harness/execution/factory_fix_plan.py` | ✅ | 自动同步 | 已合入 |
| filter_fix_plan_freeze_test_cases | `core/harness/execution/factory_fix_plan.py` | ✅ | 自动同步 | 已合入 |
| plan_fix_from_report | `core/harness/execution/factory_fix_plan.py` | ✅ | 自动同步 | 已合入 |
| Sidebar v2.3 menuItems | `aiPlat-management/frontend/src/pageManifest.ts` | ✅ | 自动同步 | 已合入 |
| handleFixBugs | `aiPlat-management/frontend/src/pages/App/Factory/index.tsx` | ✅ | 自动同步 | 已合入 |
| filterItemsByRole | `aiPlat-management/frontend/src/components/layout/AppLayout.tsx` | ✅ | 自动同步 | 已合入 |

| QualityBus | `core/apps/evaluation/scoring_engine.py` | ✅ | 自动同步 | 已合入 |
| ------ | ------ | :---: | ------ | ------ |
| Asset Installer | management/asset_installer.py | ✅ | Git/dir/zip 导入 Agent/Skill/MCP，host allowlist安全 | 已合入 |
| Format Adapters | management/format_adapters.py | ✅ | 多格式导入 (YAML/JSON/TOML frontmatter) | 已合入 |
| N8N/LangChain Adapter | management/n8n_langchain_adapter.py | ✅ | n8n workflow + LangChain chain 导入 | 已合入 |
| Coze/Dify Adapter | management/coze_adapter.py` + `management/dify_adapter.py | ✅ | Coze/Dify 平台 Agent 导入 | 已合入 |
| Capability Convergence | management/capability_convergence.py | ✅ | Agent/Skill/Tool 能力重叠检测与去重 | 已合入 |
| Compliance Checks | management/compliance_checks.py | ✅ | 可扩展生产就绪审计 + 自动发现检查函数 | 已合入 |
| Plugin Manager | apps/plugins/manager.py | ✅ | 插件生命周期管理 (install/enable/disable/remove) | 已合入 |
| Quality Gate Suite | apps/quality/gates.py | ✅ | 多阶段质量门 | 已合入 |
| Quality Scanner | apps/quality/scanner.py | ✅ | 自动代码/技能质量扫描 | 已合入 |
| StandardsValidator | aiPlat-core/core/apps/evaluation/standards_validator.py | ✅ | 10条声明式规则：缺节/占位符/版本/术语检查，YAML驱动 | 已合入 |
| StructuredMerger | coordination/merger.py | ✅ | Map-Reduce 合稿：交叉引用验证+悬空引用检测+LLM合稿 | 已合入 |
| FullStack 诊断 | api/routers/diagnostics.py:_check_full_stack | ✅ | 12项全域检查(入驻/知识/协作/学习/FDE日常 5条旅程) | 已合入 |
| Spec 冒烟测试 | scripts/smoke_spec_lifecycle.sh | ✅ | 8阶段自动化: create→submit→poll→trace→dashboard→stable | 已合入 |
| Workbench API | apps/workbench/api/workbench.py` + `core/schemas_workbench.py | ✅ | Spec生命周期(`create_spec:SpecCreateRequest`, `revise_spec`, `approve:SpecApproveRequest`, `reject:SpecRejectRequest`, `promote:SpecPromotionRequest`) + Skill安装(`install_skill_from_url:SkillInstallRequest`) + `submit_task` + `submit_feedback` | 已合入 |
| 合规审计 (ComplianceChecks) | management/compliance_checks.py | ✅ | 可扩展生产就绪审计: 任务规格/MemoryManager/PolicyGate/RBAC/CLAUDE.md检查 | 已合入 |
| 架构守卫诊断集成 | api/routers/diagnostics.py:_check_arch_guard | ✅ | 架构守卫违规数自动检测→诊断卡片展示, 0违规=满分 | 已合入 |
| Skill Lint 诊断 | api/routers/diagnostics.py:_check_skill_lint | ✅ | 全量 Skill Lint 扫描→error/warning 统计→诊断评分 | 已合入 |
| Core 运行时诊断 | api/routers/diagnostics.py:_check_core_runtime | ✅ | ExecutionStore 初始化状态检查 | 已合入 |
| 能力图谱健康 | api/routers/diagnostics.py:_check_capability | ✅ | 孤立Agent/未解析引用/入口重复自动检测 | 已合入 |
| Wiki 健康检查 | api/routers/diagnostics.py:_check_wiki_health | ✅ | 死链/孤立/矛盾/过期页面检测→health_score 评分 | 已合入 |
| 链路追踪诊断 | api/routers/diagnostics.py:_check_traces | ✅ | 链路追踪完整性: span_id/trace_id/事件持久化检查 | 已合入 |
| Sidebar v2.3 菜单系统 | aiPlat-management/frontend/src/pageManifest.ts | ✅ | 任务流驱动侧边栏：6组92入口；AI应用工厂精简58%(33→14项，纯项目生命周期+工作区能力）；引擎能力配置(6项)独立成组移入平台设置；价值看板→仪表盘；修复中心+LLM审查→诊断与治理 | 已合入 |
| App Factory 页面 | aiPlat-management/frontend/src/pages/App/Factory/index.tsx | ✅ | 项目工厂全生命周期：InlineChat对话、Pipeline阶段状态监控、产出物全屏JSON/Markdown渲染、Bug统计卡片、一键修复按钮(调用 `/fix-from-report` 确定性编排) | 已合入 |
| 一键修复(Bug Fix Orchestrator) | aiPlat-platform/api/routers/builder.py + factory_fix_plan.py | ✅ | `POST /fix-from-report` 确定性映射失败阶段→regenerate；默认冻结 `test_cases`（`preserve_artifacts` + 剔除 qa）；`regenerate_test_cases=true` 才允许重写考卷；`POST /regenerate` 对 `test_executor`/`test_report` 默认 `preserve_artifacts=[test_cases]`；生成物：适用（Factory） | 已合入 |

---

## 二十六、编排层 (Orchestration)

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| DynamicOrchestrator.register_capability_agents | `core/harness/coordination/dynamic_orchestrator.py` | ✅ | 自动同步 | 已合入 |
| DynamicOrchestrator.seed_from_discovered | `core/harness/coordination/dynamic_orchestrator.py` | ✅ | 自动同步 | 已合入 |
| SubagentCoordinator | `apps/agents/subagent/coordinator.py` | ✅ | 自动同步 | 已合入 |
| AdaptiveContextRouter | `harness/knowledge/adaptive_context.py` | ✅ | 自动同步 | 已合入 |
| GossipProtocol | `harness/memory/gossip_protocol.py` | ✅ | 自动同步 | 已合入 |
| SwarmBroker | `harness/coordination/swarm_broker.py` | ✅ | 自动同步 | 已合入 |
| SwarmBroker register/swarm_mode/learn wiring | `harness/coordination/swarm_broker.py` + `server.py` + `stage_runner.py` | ✅ | `register_from_discovered` 启动注册；`AIPLAT_SWARM_MODE` 可选 Contract Net；`learn_from_execution` 记真实 spawn 结果（内存态） | 已合入 |
| DynamicOrchestrator seed_from_discovered / preferred spawn | `harness/coordination/dynamic_orchestrator.py` + `swarm_broker.py` + `server.py` | ✅ | discovery tags∩CAPABILITY_PATTERNS 播种 capability map；`AIPLAT_ROLE_AGENT_MAP` 非空且已有 map 时 env 优先；`spawn(preferred_agent_id=)` 优先中标 bidder | 已合入 |

| DynamicOrchestrator | `harness/coordination/dynamic_orchestrator.py` | ✅ | 自动同步 | 已合入 |
| ------ | ------ | :---: | ------ | ------ |
| 意图分析 | orchestration/intent_analyzer.py | ✅ | 意图分类与分解 | 已合入 |
| 链规划 | orchestration/chain_planner.py | ✅ | 执行链拓扑规划 | 已合入 |
| 能力映射 | orchestration/capability_mapper.py | ✅ | Intent→Capability→Executor 解析链 | 已合入 |
| DAG 编排器 | orchestration/orchestrator.py | ✅ | 多步流水线编排 + DAG 输出 | 已合入 |
| Pipeline 引擎 | harness/execution/pipeline_engine.py | ✅ | 多阶段调度/HITL暂停/重试/snapshot | 已合入 |
| LangGraph 图执行 | harness/execution/langgraph/ | ✅ | 节点拓扑执行+条件边路由+checkpoint | 已合入 |
| DynamicRouter (LLM路由) | harness/execution/dynamic_router.py | ✅ | LLM驱动动态下一跳选择 + Reducer状态合并防并行覆盖 + 灰度上线(AIPLAT_DYNAMIC_ROUTER_PERCENTAGE) | 已合入 |
| DebateMode | harness/execution/debate.py | ✅ | N-Agent辩论: 收敛检测 + Manager合成, routing_mode="debate" | 已合入 |
| Swarm | harness/execution/swarm.py | ✅ | N-Agent竞选择优: 同任务独立执行→Arena评分→胜出合并, routing_mode="swarm" | 已合入 |
| Roundtable | harness/execution/roundtable.py | ✅ | 多Agent平等讨论: 每轮全员发言→共识收敛→综合合成, routing_mode="roundtable" | 已合入 |
| Matter (验收+交付) | [概念] — 前端验收交互 | ✅ | 交付物定义 + 验收标准字段, 存储于 SpecVersion.content | 已合入 |
| CoT AutoInject | harness/syscalls/llm.py + prompt_loader `cot-auto-inject` | ✅ | 默认注入内部推理要求（禁止面向用户的步骤1-4脚手架）；`trace_context.skip_cot` / `AIPLAT_COT_AUTO_INJECT` 可关闭；对话澄清 fast path 默认 skip | 已合入 |
| SubAgent 协调器 | apps/agents/subagent/coordinator.py | ✅ | execute_single(host_id)/parallel(host_ids)/sequential(host_ids)/fanout；生成物适用：平台横切 | 已合入 · Q7-shi |
| 并行执行器 | apps/agents/parallel_executor.py | ✅ | Map-Reduce 模式 + max_concurrency + 异常隔离 | 已合入 |
| 8 种协调模式 | harness/coordination/patterns/ | ✅ | Pipeline/FanOut/Supervisor/ExpertPool/ProducerReviewer/Hierarchical | 已合入 |
| 统一编排入口 | orchestration/**init**.py | ✅ | L1+L2+L3 三层架构统一 import | 已合入 |
| 编排 YAML 配置化 | apps/agents/base.py:create_agent() | ✅ | AGENT.md `orchestration.mode` 字段自动升级为 MultiAgent | 已合入 |

---

## 二十七、L6 自主能力 (Phase 39-41)

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| ------ | ------ | :---: | ------ | ------ |
| 抽象目标分解 | harness/optimization/abstract_goal_decomposer.py | ✅ | LLM+Ontology拆解模糊目标→三元组→子Goal列表→可行性评估 | 已合入 |
| 目标依赖规划 | harness/optimization/goal_dependency_graph.py | ✅ | 子目标拓扑排序(复用PipelineEngine依赖层算法)+LLM推理依赖+分层并行执行 | 已合入 |
| 目标进度评估 | harness/optimization/goal_progress_evaluator.py | ✅ | UCB1收敛检测→停滞自动replan→converging/plateau/diverging趋势判断 | 已合入 |
| 自主部署流水线 | harness/deployment/deploy_engine.py | ✅ | 沙箱→灰度5%→25%→100%→git push→构建→部署→健康检查→自动回滚(三道防线) | 已合入 |
| Git推送+构建 | harness/deployment/git_pusher.py | ✅ | git push+Docker build+PR创建+rollback到deploy-*标签 | 已合入 |
| 灰度自动推进 | harness/deployment/canary.py:auto_canary_rollout() | ✅ | 5%→25%→100%自动推进+错误率>5%停止+自动回滚 | 已合入 |
| 外部服务发现(监听) | harness/infrastructure/discovery_listener.py | ✅ | 监听auto_discovered/目录+新YAML自动加载+AutoRegisterEngine验证 | 已合入 |
| 外部服务发现(注册) | harness/infrastructure/auto_register.py | ✅ | 连接测试+本体映射建议+DataSourceRegistry注册+PolicyGate审批 | 已合入 |

---

## 二十八、记忆系统白盒化 (Phase 40 记忆升级)

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| ------ | ------ | :---: | ------ | ------ |
| 长期记忆CRUD | management/arch_guard_rules/memory.py` + `services/execution_store/ltm_mixin.py | ✅ | GET/PUT/DELETE /memory/longterm/{id} — 浏览/编辑/删除长期记忆 | 已合入 |
| Provenance全链路 | memory/base.py:29` + `ltm_mixin.py` + `semantic.py | ✅ | source_tag/trust_weight/provenance 三字段 SQL→API→UI全链路落地 | 已合入 |
| 语义记忆软删除 | memory/manager.py:forget_semantic()` + `memory.py | ✅ | DELETE /memory/semantic/{key} 软删除 + POST /memory/semantic/{key}/recover 恢复 | 已合入 |
| 记忆规则引擎 | memory/manager.py:save_memory_rules()` + `UserProfileModal.tsx | ✅ | 忽略寒暄/必记报错开关 + 自定义模式匹配, 存于 ~/.aiplat/memory_rules.json | 已合入 |
| 结构化筛选器 | ⚠️ deprecated aiPlat-core/core/services/execution_store/ltm_mixin.py:list_long_term_memories_filtered() | ✅ | source_tag + min_trust + date_range 参数化查询, 零SQL注入风险 | 已合入 |
| 行展开详情面板 | aiPlat-management/frontend/src/components/core/LongTermMemoryModal.tsx | ✅ | 点击展开: metadata_json + relevance_decay + provenance 完整可视化 | 已合入 |
| Wiki页面编辑 | frontend/src/pages/Platform/KnowledgeBase/index.tsx:handleWikiEdit() | ✅ | 选中Wiki页面→预填充表单→编辑保存 | 已合入 |

---

## 二十九、记忆运行时过滤 (Phase 40 记忆引擎)

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| ------ | ------ | :---: | ------ | ------ |
| 记忆规则运行时过滤 | memory/manager.py:save_interaction() | ✅ | ignore_greetings/capture_errors 开关 + 自定义模式匹配, 动态调整 stability + is_critical | 已合入 |
| GoalExecutor自动执行 | server.py:1465` + `goal_executor.py:86 | ✅ | 服务器启动时自动开启后台轮询, 策略优化/探索缺口目标定时自动执行 | 已合入 |

---

## 三十、MoA 多模型推理 (Phase 42)

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| ------ | ------ | :---: | ------ | ------ |
| 通用MoA引擎 | harness/syscalls/moa_executor.py | ✅ | 两层流水线: asyncio.gather N参考引擎(高温)+1聚合器(低温) → 流式内部收集返回str, 成本守卫+故障容忍 | 已合入 |
| MoA预设配置 | harness/syscalls/moa_presets.yaml | ✅ | 3套预设: general(创新)/creative(高发散)/analysis(严格收敛), aggregator_instruction可配置 | 已合入 |
| `/moa`命令 | aiPlat-core/core/harness/execution/loop/command_parser.py:parse() | ✅ | `/moa --preset security 分析代码` → moa_executor → 聚合答案, 执行完自动切回单模型 | 已合入 |
| Pipeline路由模式 | aiPlat-core/core/harness/execution/pipeline_engine.py:_run_moa() | ✅ | `routing_mode="moa"` + `moa_preset="architecture"` → 阶段级MoA并行推理, 输出协议: 纯文本+元数据 | 已合入 |
| 模型选择器MoA | frontend/src/components/model/ModelTierPanel.tsx | ✅ | 点击MoA卡片→选择preset→后续所有对话自动走两层推理, sessions持久化 | 已合入 |

---

## 三十一、AI知识层增强 (Phase 42)

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| ------ | ------ | :---: | ------ | ------ |
| Wiki 全局索引生成 | aiPlat-core/core/harness/knowledge/wiki_engine.py:generate_index_md() | ✅ | 按分类分组生成 index.md，每条目含摘要+置信度+关联数, 对标 AI知识层系统的全局索引 | 已合入 |
| 一键URL导入 | aiPlat-core/core/api/routers/wiki.py:POST /ingest/url | ✅ | 提交URL→自动抓取→去HTML→保存素材箱, 对标浏览器剪藏/Read-It-Later | 已合入 |
| 品牌基础层注入 | harness/memory/brand_rules.yaml` + `learning/manager.py | ✅ | voice/tone/forbidden_words/format_rules YAML配置，Agent启动时自动注入, 对标 Brand Foundation | 已合入 |

---

## 三十二、Hermes压缩对标 (Phase 42)

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| ------ | ------ | :---: | ------ | ------ |
| 微压缩(micro_compress) | aiPlat-core/core/harness/execution/loop/compressor.py:_micro_compress() | ✅ | 折叠连续短assistant/tool消息为单行摘要, 填补5阶段压缩流水线最后一环 | 已合入 |
| Transcript Guard | aiPlat-core/core/harness/memory/transcript_guard.py:normalize_roles() | ✅ | 角色序列归一化: 连续同角色合并或插入占位, 防止多轮对话模型行为退化 | 已合入 |
| 系统提醒结构 | aiPlat-core/core/harness/memory/reminders.py:check_and_inject()` + `manager.py | ✅ | 返回结构化dict含role字段, 支持AIPLAT_REMINDER_ROLE=user切换, 注入改为消息对象 | 已合入 |

---

## 三十三、Scenario Simulation — 多场景沙盒推演 (Palantir 对齐)

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| ------ | ------ | :---: | ------ | ------ |
| SimulationOrchestrator | harness/execution/simulation.py | ✅ | 多场景并发推演编排：种子参数→变异场景→dry_run执行→对比报告 | 已合入 |
| ScenarioDefinition | harness/execution/simulation.py | ✅ | 场景定义：MODEL_VARIANT/PROMPT_VARIANT/SKIP_STAGE/TOOL_RESTRICTION | 已合入 |
| SimulationReport | harness/execution/simulation.py | ✅ | 结构化对比报告：Token/质量/速度/产物差异+风险评估+部署建议 | 已合入 |
| run_evox_scenarios | harness/execution/simulation.py | ✅ | EvoX蜂群场景推演：粗粒度vs细粒度vs互补配对三分支对比 | 已合入 |
| SimulationPanel (UI) | aiPlat-management/frontend/src/pages/Diagnostics/SimulationPanel.tsx | ✅ | 场景配置→并发推演→对比报告→风险评估全流程面板 | 已合入 |

---

## 三十四、Decision Lineage — 决策血缘 (Palantir 对齐)

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| ------ | ------ | :---: | ------ | ------ |
| lineage_decisions 表 | services/execution_store/schema.py:v53 | ✅ | 15字段决策记录：who/when/version/chosen/why/outcome | 已合入 |
| LineageStore | harness/infrastructure/lineage_store.py | ✅ | SQLite持久化+决策图谱构建(nodes+edges) | 已合入 |
| capture_tool_decision | harness/infrastructure/decision_capture.py | ✅ | sys_tool_call前自动捕获工具选择决策 | 已合入 |
| capture_skill_decision | harness/infrastructure/decision_capture.py | ✅ | sys_skill_call前自动捕获技能选择决策 | 已合入 |
| inject_context_version_pin | harness/infrastructure/decision_capture.py | ✅ | 注入ontology_version+kb_collection_version到trace_context | 已合入 |
| LineageViewer (UI) | aiPlat-management/frontend/src/pages/Diagnostics/LineageViewer.tsx | ✅ | 列表+图谱视图：决策链展开/候选方案/治理信息 | 已合入 |

---

## 三十五、Security 3D — 三维权限 (Palantir 对齐)

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| ------ | ------ | :---: | ------ | ------ |
| PurposeRegistry | harness/infrastructure/gates/purpose_registry.py | ✅ | 6个内置Purpose：general/diagnosis/deployment/knowledge_gen/audit_review/training | 已合入 |
| check_tool_3d | harness/infrastructure/gates/policy_gate.py | ✅ | Role×Purpose×Marking三维权限融合 | 已合入 |
| marking_propagation | harness/infrastructure/gates/marking_propagation.py | ✅ | 轻量标记传播wrapper：BFS+运行时检查+context注入 | 已合入 |
| PurposeContext (UI) | aiPlat-management/frontend/src/components/security/PurposeContext.tsx | ✅ | 操作目的选择器：选定Purpose自动收敛工具和数据范围 | 已合入 |

---

## 三十六、Global Branching — 本体分支管理 (Palantir 对齐)

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| ------ | ------ | :---: | ------ | ------ |
| OntologyBranchManager | apps/evaluation/ontology_branch.py | ✅ | git-like分支管理：fork/list/diff/merge/delete | 已合入 |
| DiffResult/MergeResult | apps/evaluation/ontology_branch.py | ✅ | 三方对比+三级合并策略(auto/warn/blocked) | 已合入 |
| BranchPanel (UI) | aiPlat-management/frontend/src/pages/Diagnostics/BranchPanel.tsx | ✅ | 分支列表+fork对话框+diff可视化+merge操作 | 已合入 |

---

## 三十七、EvoX 蜂群协作层 (EvoMap 对齐)

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| ------ | ------ | :---: | ------ | ------ |
| AtomicTaskSplitter | harness/execution/atomic_splitter.py | ✅ | 任务→原子拆分+verify_coverage全覆盖验证+自动补全 | 已合入 |
| ProgrammaticCollector | harness/execution/programmatic_collector.py | ✅ | 程序化汇合：从state按key收集，不经过LLM转述 | 已合入 |
| LossDetector | harness/execution/programmatic_collector.py | ✅ | 损耗检测：原子正确数vs汇总正确数，保留率分析 | 已合入 |
| EvoXExecutor | harness/execution/evox_executor.py | ✅ | 全链路蜂群：拆分→并发→汇合→模板渲染→损耗检测 | 已合入 |
| AgentSpecialization | apps/learning/agent_specialization.py | ✅ | 专长计算：行动历史→向量+互补性评分+衰减 | 已合入 |
| PartnerSelector | apps/learning/partner_selector.py | ✅ | 伙伴选择：social/capability/complementary三模式+聚类系数 | 已合入 |
| AgentNetwork | apps/learning/agent_network.py | ✅ | 网络分析：枢纽节点+演化追踪+快照持久化 | 已合入 |
| EvoXPanel (UI) | aiPlat-management/frontend/src/pages/Diagnostics/EvoXPanel.tsx | ✅ | 蜂群推演面板：输入→拆分→执行→损耗率分析 | 已合入 |
| AgentNetworkPanel (UI) | aiPlat-management/frontend/src/pages/Diagnostics/AgentNetworkPanel.tsx | ✅ | 网络可视化：枢纽节点+演化时间线+伙伴选择测试 | 已合入 |

---

## 三十八、闭环执行层 (TemplateEngine + OperationRecorder + MCP Ecosystem)

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| ------ | ------ | :---: | ------ | ------ |
| TemplateRegistry | apps/document/template_engine.py | ✅ | 模板注册：白名单(.docx/.xlsx/.md)，拒绝含宏(.docm/.xlsm) | 已合入 |
| TemplateRenderer | apps/document/template_engine.py | ✅ | 模板渲染：python-docx/openpyxl/MD，沙盒限制 | 已合入 |
| OperationRecorder | apps/learning/operation_recorder.py | ✅ | 操作录制：监听syscall→记录序列→零开销(仅recording_id存在时) | 已合入 |
| SkillGenerator | apps/learning/skill_generator.py | ✅ | 操作→SKILL.md：sanitize(5类脱敏)+validate(3重检查)+refine(保留修正) | 已合入 |
| MCP WPS/飞书/钉钉/微信 | ~/.aiplat/mcp/*.yaml | ✅ | 4个生态连接器：restart_policy:always+健康检查 | 已合入 |
| TemplatePanel (UI) | aiPlat-management/frontend/src/pages/Diagnostics/TemplatePanel.tsx | ✅ | 模板注册+渲染面板 | 已合入 |
| RecordingPanel (UI) | aiPlat-management/frontend/src/pages/Diagnostics/RecordingPanel.tsx | ✅ | 录制→生成→编辑→注册Skill全流程面板 | 已合入 |

---

## 三十九、知识编译与 OKF 导出 (Karpathy LLM Wiki 对齐)

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| ------ | ------ | :---: | ------ | ------ |
| OKFExporter | apps/evaluation/okf_exporter.py | ✅ | GraphIndex实体→OKF .okf.md 标准格式导出 (YAML Frontmatter + Markdown正文) | 已合入 |
| OKF 增量导出 | apps/evaluation/okf_exporter.py | ✅ | incremental模式仅导出变更实体，按last_export_ts筛选 | 已合入 |
| KnowledgeROI | apps/evaluation/knowledge_roi.py | ✅ | RAG vs Wiki Token对比追踪：knowledge_roi表(9字段)+累积节省+折合成本 | 已合入 |
| CompilationDashboard (UI) | aiPlat-management/frontend/src/pages/Diagnostics/CompilationDashboard.tsx | ✅ | 三层可视化：总量→效率对比→ROI累积+日趋势+按域分解 | 已合入 |
| POST /knowledge/export-okf | platform/apps/fde/api/fde.py | ✅ | 导出域本体为OKF标准格式 | 已合入 |
| GET /knowledge/roi | platform/apps/fde/api/fde.py | ✅ | 获取知识编译ROI数据 (可设domain/days) | 已合入 |
| KnowledgeROI auto-wiring | harness/syscalls/retrieval.py | ✅ | 每次知识检索时自动记录ROI数据(rag_tokens vs wiki_tokens)，使CompilationDashboard展示实时数据 | 已合入 |
| POST /knowledge/roi/record | platform/apps/fde/api/fde.py | ✅ | 记录查询ROI数据 | 已合入 |

---

## 四十、对话→Wiki 自动管线 (CodeAlmanac 对齐)

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| ------ | ------ | :---: | ------ | ------ |
| ConversationIngestor | apps/evaluation/conversation_ingestor.py | ✅ | memory_messages→LLM判断价值→Wiki自动写入，含平台+repo双路径 | 已合入 |
| AutoGarden | apps/evaluation/auto_garden.py | ✅ | 自动Wiki花园：过期(软删除)/重复/孤立/薄内容清理+健康评分 | 已合入 |
| conversation_ingest cron | harness/scheduler/cron.py | ✅ | 每5小时自动扫描对话→Wiki (CodeAlmanac sync) | 已合入 |
| auto_garden cron | harness/scheduler/cron.py | ✅ | 每天自动清理过期/重复/孤立页面 (CodeAlmanac garden) | 已合入 |
| POST /ingest-conversations | platform/apps/fde/api/fde.py | ✅ | 手动触发对话摄入 | 已合入 |
| POST /garden | platform/apps/fde/api/fde.py | ✅ | 手动触发花园整理(dry_run/hard_delete) | 已合入 |

---

## 四十一、Web 工具归并 (Firecrawl 对齐)

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| ------ | ------ | :---: | ------ | ------ |
| WebSearchTool | apps/tools/web/web_search.py | ✅ | 统一搜索: DuckDuckGo HTML/JSON/浏览器三后端可选；**结构化模式（structured=true，2026-08-28，AnySearch 借鉴）**：返回信源标注事实条目（claim/source_title/source_url/evidence_snippet/confidence），url 去重 + 多后端交叉融合（JSON Instant Answer 命中提升置信度，弱交叉验证），面向 Agent 机器推理交付（剔除广告/HTML 噪声，机器可直接消费）；默认保持向后兼容 | 已合入 |
| WebCrawlTool | apps/tools/web/web_crawl.py | ✅ | BFS全站抓取, 同源过滤, 深度限制 (对齐Firecrawl Crawl) | 已合入 |
| WebMapTool | apps/tools/web/web_crawl.py | ✅ | URL发现+标题提取 (对齐Firecrawl Map) | 已合入 |
| extract_text_from_html | apps/document/parsers.py | ✅ | HTML→纯文本统一入口, 替代4处重复实现 | 已合入 |

---

## 四十一、Skill 目录标准化与验收 (文章对齐)

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| ------ | ------ | :---: | ------ | ------ |
| SkillRegistry._load_extras | apps/skills/registry.py | ✅ | 扫描 references/scripts/assets 子目录资源 | 已合入 |
| SkillVerifier | apps/skills/skill_verify.py | ✅ | 5项自动化验收: 可识别/可调用/输出稳定/格式一致/内容符合 | 已合入 |
| verify_skill_acceptance | `core/api/core_facade.py` | ✅ | CoreFacade 封装 SkillVerifier；platform FDE 禁止直导 skills；生成物适用：已接线 | 本批 |
| enrich_compat_claim_tiers / compute_asset_tree_checksum | `harness/maintenance/asset_compat.py` | ✅ | 外援 X03 claimed/verified + X01 checksum；跳级 half_import；生成物适用：已接线 | 本批 |
| GET /skills/{id}/verify | platform/apps/fde/api/fde.py | ✅ | Skill 验收报告端点 | 已合入 |
| GET /skills/{id}/extras | platform/apps/fde/api/fde.py | ✅ | Skill 子目录资源查询 | 已合入 |
| POST /skills/install | platform/apps/fde/api/fde.py | ✅ | 从URL或路径安装Skill | 已合入 |
| bug_report Skill | engine/skills/bug_report/SKILL.md | ✅ | 残缺Bug描述→结构化Bug单(6字段自动推断) | 已合入 |
| log_analyzer Skill | engine/skills/log_analyzer/SKILL.md | ✅ | 日志异常提取→归类→根因定位→回归范围建议 | 已合入 |

---

## 四十一、E2E端到端验证

| 能力 | 位置 | 状态 | 说明 | 实施状态 |
| ------ | ------ | :---: | ------ | ------ |
| E2EVerifier | harness/execution/e2e_verifier.py | ✅ | 一次调用验证7子系统: ①拆分②执行③汇合④损耗⑤血缘⑥ROI⑦Wiki | 已合入 |
| POST /verify/e2e | platform/apps/fde/api/fde.py | ✅ | 端到端全链路验证端点 | 已合入 |
| record_traversal_step | harness/infrastructure/lineage_store.py | ✅ | 记录语义遍历步骤到lineage_decisions (decision_type=traversal) | 已合入 |
| GET /lineage/{id}/path | platform/apps/fde/api/fde.py | ✅ | 获取推理遍历路径 | 已合入 |
| graph_traversal record_path | harness/ontology_engine/graph_traversal.py | ✅ | traverse()新增record_path参数，BFS每步自动记录遍历证据 | 已合入 |
| OntologyValidator | harness/infrastructure/gates/ontology_validator.py | ✅ | 本体驱动确定性校验: PreToolUse/PostToolUse/Stop三阶段规则检查 | 已合入 |
| ontology hooks | harness/infrastructure/hooks/hook_manager.py | ✅ | PreToolUse(priority65)+Stop(priority60)挂接OntologyValidator | 已合入 |
| inference_rules injection | harness/infrastructure/gates/ontology_validator.py | ✅ | 自动读取exclusive_states+state_dependencies+transitions转为runtime约束 | 已合入 |
| Ingestor→MemoryManager | harness/memory/manager.py | ✅ | build_context自动注入最近7天byIngestor生成的Wiki页面 | 已合入 |
| Wiki冲突处理 | apps/evaluation/conversation_ingestor.py | ✅ | 平台>30%/repo>15%差异保留用户版+.aiplat_conflict审计 | 已合入 |
| GET /health/all | platform/apps/fde/api/fde.py | ✅ | 一键聚合7子系统健康状态 | 已合入 |
| Runtime Profile Calibration | harness/execution/pipeline_engine.py | ✅ | v5.0 运行时剖面校准 — 对比Agent静态声明 vs 执行实际行为，自动纠正能力等级偏差 | 已合入 |
| Cross-Domain Ontology Bridge | harness/knowledge/cross_domain_bridge.py | ✅ | 跨域三元组桥接 — Wiki→Agent、Model→Agent、Prompt→Agent，将5个孤立知识图连接到统一TripleStore | 已合入 |
| Ontology REST API | api/routers/ontology_routes.py | ✅ | 统一知识本体查询API — POST /query、GET /impact/{urn}、GET /stats | 已合入 |
| sys_ontology_context Syscall | harness/syscalls/ontology.py | ✅ | Agent ReActLoop中可调用的知识网络上下文查询 | 已合入 |
| Ontology Health Check | diagnostics/checks/ontology_health.py | ✅ | 本体驱动健康检查 — 孤儿Skill/Tool/Agent检测、废弃模型检测、孤立Wiki检测 | 已合入 |
| Model Health 诊断（model_health） | diagnostics/checks/model_health.py（check_model_health） | ✅ | 模型持久健康趋势（2026-08-28 时效窗口修复）：任一模型最近 7 天失败 ≥5 次且成功率 <50% → fail；成功率 <80% → warn；**仅历史失败（last_failure_at 超 7 天）→ 视为残留不计入**（修复历史失败永久拖累诊断——12 天前 ollama 集中失败曾致 1 项失败误报）；DB 路径经 get_aiplat_home 解析（AIPLAT_HOME 优先）；表缺失/锁冲突降级 warn 不崩溃 | 已合入 |
| 诊断图谱超时保护 + 启动预热（graph build guard） | api/routers/diagnostics.py（_get_or_build_graph）+ server.py（lifespan warmup） | ✅ | 2026-08-28 修复冷启动 502：代码图谱全量构建（5 仓库 AST 解析实测 68s）改为后台线程 + 超时降级（AIPLAT_DIAG_GRAPH_BUILD_TIMEOUT 默认 15s，超时返回空图不阻塞端点，后台线程继续构建供下次缓存命中）；启动预热默认开启（AIPLAT_WARM_GRAPHS 默认 true，原默认关闭）——避免首个诊断请求触发同步全量构建；缓存命中时毫秒级返回不受影响 | 已合入 |

---

## 统计

<!-- AUTO-STATS:BEGIN -->
| 维度 | 已实现 | 部分实现 | 合计 |
|------|:---:|:---:|:---:|
| Harness 执行引擎 | 1045 | 1 | 1046 |
| 记忆子系统 | 93 | 0 | 93 |
| 知识引擎（本体） | 929 | 9 | 938 |
| RAG 检索 | 60 | 0 | 60 |
| 知识基础设施 | 30 | 0 | 30 |
| Agent 系统 | 1064 | 0 | 1064 |
| Skill 系统 | 220 | 0 | 220 |
| 安全与治理 | 127 | 0 | 127 |
| 可观测性 | 43 | 0 | 43 |
| 模型基础设施 | 46 | 0 | 46 |
| 部署与运维 | 23 | 0 | 23 |
| 扩展与学习 | 178 | 1 | 179 |
| Gate 系统 | 177 | 0 | 177 |
| 评估系统 | 614 | 0 | 614 |
| MCP 协议 | 11 | 0 | 11 |
| A2A 协议 | 9 | 0 | 9 |
| 文档智能 | 27 | 0 | 27 |
| 工具生态 | 71 | 0 | 71 |
| 微调系统 | 14 | 0 | 14 |
| 部署与灰度 | 7 | 0 | 7 |
| 运行时干预 | 43 | 0 | 43 |
| Arena & 调度 | 7 | 0 | 7 |
| 平台治理 | 152 | 0 | 152 |
| Infra 基础设施 | 20 | 0 | 20 |
| 核心API统一入口 | 7 | 0 | 7 |
| 编排系统 | 10 | 0 | 10 |
| 管理 & 质量 | 115 | 0 | 115 |
| 编排层 | 26 | 0 | 26 |
| L6 自主能力 | 8 | 0 | 8 |
| 记忆系统白盒化 | 7 | 0 | 7 |
| 记忆运行时过滤 | 2 | 0 | 2 |
| MoA多模型推理 | 5 | 0 | 5 |
| AI知识层增强 | 3 | 0 | 3 |
| Hermes压缩对标 | 3 | 0 | 3 |
| Scenario Simulation | 5 | 0 | 5 |
| Decision Lineage | 6 | 0 | 6 |
| Security 3D 增强 | 4 | 0 | 4 |
| Global Branching | 3 | 0 | 3 |
| EvoX 蜂群协作 | 9 | 0 | 9 |
| 闭环执行层 | 7 | 0 | 7 |
| 知识编译与OKF | 0 | 0 | 0 |
| 对话→Wiki 自动管线 | 6 | 0 | 6 |
| Skill 目录标准化 | 9 | 0 | 9 |
| Web 工具归并 | 4 | 0 | 4 |
| E2E 端到端验证 | 18 | 0 | 18 |
| **总计** | **5267** | **11** | **5278** |
<!-- AUTO-STATS:END -->

> 口径说明：上表为 `AIPLAT_CAPABILITIES.md` 产品能力统计（章节 ✅/⚠️ 行计数）。
> 统计表块（`AUTO-STATS:BEGIN/END`）为**纯生成物**：`python3 scripts/generate_capability_stats.py`；`--ci` 全文对账不改写。
> `capability_registry.yaml` 登记公开符号（另一口径，勿与本表混算）。
> 影响矩阵由登记表生成：`python3 scripts/generate_impact_matrix.py`（`--ci` 临时全文 diff，不改写工作树）。
> 统一门禁：`python3 scripts/verify_capability_truth.py [--ci]`（源码为真；见契约 §74）。

---

*最后更新: 2026-10-20*
*版本: 30.12*

**自检命令**：

```bash
# 1. 验证 ✅ 数与统计表一致
grep -c '✅' AIPLAT_CAPABILITIES.md
# 预期: 应匹配统计表的 "400 ✅"

# 2. 验证代码位置仍存在
grep '^\|.*`.*\.py:.*`.*\|' AIPLAT_CAPABILITIES.md | grep -oP '`[^`]+\.py[^`]*`' | while read f; do
  path=$(echo "$f" | tr -d '`')
  [ -f "aiPlat-core/core/$path" ] || echo "MISSING: $path"
done
```
