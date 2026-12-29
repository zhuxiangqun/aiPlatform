"""Pipeline stage core execution（从 pipeline_engine 迁出，Phase 2）。

职责：单 stage 核心执行路径（sandbox / debate / plan / core_chat / StageRunner）。
非目标：`_exec_stage` 调度外壳、skill 落盘/deploy、HITL 主循环。
"""
from __future__ import annotations

import logging
from typing import Any, Dict

from core.schemas_builder import PipelineStageConfig, stage_uses_react_loop


class PipelineStageCoreMixin:
    """PipelineEngine 的 stage 核心执行 mixin。"""

    async def _run_stage_core(
        self, stage: PipelineStageConfig, state: Dict[str, Any],
        prompt: str, agent_type: str, stage_model: Any,
    ) -> str:
        """Execute a single pipeline stage — extracted from _exec_stage for testability.

        Fixes applied:
        - CRITICAL #2: session_id uses state.get('session_id') not 'project_id'
        - CRITICAL #5: stage_model passed to ChatContext for non-React paths
        """
        # Sandbox path
        if getattr(stage, 'sandbox', False):
            # Phase C: lazy infra Exec handle before legacy StageSandbox (wrap-to-infra)
            _exec_handle = None
            try:
                from core.harness.execution.exec_adapter import ensure_exec_handle
                _exec_handle = ensure_exec_handle(
                    str(state.get("session_id") or ""),
                    reason="stage_sandbox",
                )
            except Exception:
                logging.debug("exec_adapter ensure_exec_handle skipped", exc_info=True)
            from core.harness.execution.sandbox import create_sandbox
            sb = create_sandbox(stage,
                timeout_seconds=getattr(stage, 'stage_timeout_seconds', 600),
                cpu_limit_seconds=getattr(stage, 'sandbox_cpu_limit_seconds', 300),
                memory_limit_mb=getattr(stage, 'sandbox_memory_limit_mb', 1024),
                max_processes=getattr(stage, 'sandbox_max_processes', 100),
            )
            try:
                sandbox_result = await sb.execute(
                    stage_config={"id": stage.id, "agent_id": stage.agent_id, "agent_type": agent_type},
                    state_snapshot=dict(state),
                )
            finally:
                if _exec_handle is not None:
                    try:
                        from core.harness.execution.exec_adapter import teardown_handle
                        teardown_handle(_exec_handle)
                    except Exception:
                        logging.debug("exec_adapter teardown skipped", exc_info=True)
            if sandbox_result.success:
                return sandbox_result.output or ""
            raise RuntimeError(sandbox_result.error or "sandbox_execution_failed")

        # Debate path: adversarial multi-agent debate (config-driven via debate_participants field)
        participants = getattr(stage, 'debate_participants', None) or []
        if participants:
            return await self._run_debate_stage(stage, state, prompt, stage_model)

        # Non-React path: route by concrete node_type from workflow canvas
        node_type = getattr(stage, 'node_type', None) or 'agent'
        node_cfg = getattr(stage, 'node_config', None) or {}

        # Start/End/Human are declarative — no engine execution needed (matching Dify/Coze)
        if node_type in ('start', 'end', 'human'):
            return ''
        if node_type == 'llm':
            # Direct LLM call with config from canvas
            canvas_prompt = (node_cfg.get('prompt') or '').strip()
            if not canvas_prompt:
                state[f"_stage_input_{stage.id}"] = "(no prompt configured)"
                return json.dumps({"raw_output": "(no prompt configured — enter a prompt in the LLM node settings)"})
            # Resolve per-node input_variables (user-defined bindings like query={{start.question}})
            ivars = node_cfg.get('input_variables', []) if isinstance(node_cfg, dict) else []
            if ivars:
                jinja_ctx: dict = {}
                for _s in self._config.stages:
                    val = state.get(_s.output_artifact)
                    if val:
                        jinja_ctx[_s.output_artifact or _s.id] = val
                jinja_ctx.update({k: v for k, v in state.items() if not k.startswith('_')})
                for iv in ivars:
                    name = iv.get('name', '') if isinstance(iv, dict) else ''
                    raw_val = iv.get('value', '') if isinstance(iv, dict) else ''
                    if name and raw_val:
                        resolved = self._render_jinja2(raw_val, jinja_ctx) if '{{' in str(raw_val) else raw_val
                        state[name] = resolved
            # Override stage input with actual prompt sent to LLM (not the full _build_prompt)
            llm_prompt = canvas_prompt
            # Render {{start.var}} / {{stage.output}} templates via Jinja2
            if '{{' in canvas_prompt:
                jinja_ctx: dict = {}
                for _s in self._config.stages:
                    val = state.get(_s.output_artifact)
                    if val:
                        jinja_ctx[_s.output_artifact or _s.id] = val
                jinja_ctx.update({k: v for k, v in state.items() if not k.startswith('_')})
                llm_prompt = self._render_jinja2(canvas_prompt, jinja_ctx)
            state[f"_stage_input_{stage.id}"] = llm_prompt[:5000]
            llm_model_name = node_cfg.get('model') or (best_model_for_purpose("chat"))
            llm_memory_window = int(node_cfg.get('memory_window', 0))
            if llm_memory_window > 0 and isinstance(llm_prompt, str) and len(llm_prompt) > llm_memory_window:
                llm_prompt = llm_prompt[-llm_memory_window:]
            llm_temp = float(node_cfg.get('temperature', 0.7))
            llm_max_tokens = int(node_cfg.get('max_tokens', 2048))
            llm_output_schema = node_cfg.get('output_schema', '')
            # Engine infra — progress emission (shared with _run_stage_skill)
            _stage_tag = getattr(stage, 'output_artifact', '') or stage.id
            state["_progress"] = {"stage": _stage_tag, "status": "running",
                                  "started_at": __import__("time").time(),
                                  "backend": "llm", "current_step": 0}
            if self._persist_callback:
                self._persist_callback(dict(state))
            from core.harness.syscalls.llm import sys_llm_generate
            kwargs: dict = {
                'trace_context': {"source": f"workflow_llm_{stage.id}"},
                'temperature': llm_temp,
                'max_tokens': llm_max_tokens,
            }
            if llm_output_schema.strip():
                try:
                    import json as _json
                    from core.utils.json_utils import build_llm_response_format
                    schema = _json.loads(llm_output_schema) if isinstance(llm_output_schema, str) else llm_output_schema
                    _rf = build_llm_response_format(schema, name=f"stage_{getattr(stage, 'id', 'output')}")
                    if _rf:
                        kwargs['response_format'] = _rf
                except Exception: logging.warning('best-effort operation', exc_info=True)  # noqa: intentional — best-effort operation, logged at debug
            # Build messages — support multimodal vision when enabled
            vision_enabled = node_cfg.get('vision', False)
            image_url = node_cfg.get('image_url', '')
            if vision_enabled and image_url and image_url.strip():
                messages = [{"role": "user", "content": [
                    {"type": "text", "text": llm_prompt},
                    {"type": "image_url", "image_url": {"url": image_url.strip()}},
                ]}]
            else:
                messages = [{"role": "user", "content": llm_prompt}]
            # bypass-ok: workflow_canvas_llm
            resp = await sys_llm_generate(
                None,
                messages,
                model_name=llm_model_name,
                **kwargs
            )
            result_text = getattr(resp, 'content', '') or str(resp)
            # Engine infra — model health recording (shared with _run_stage_skill)
            try:
                from core.harness.utils.model_injection import _record_success as _eng_record_success
                _llm_latency = 0  # latency tracking not available in canvas node path
                _eng_record_success(llm_model_name, latency_ms=_llm_latency, purpose="chat")
            except Exception:
                logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)
            # Token tracking for LLM node path (aligns with StageRunner path at L1537-1539)
            usage = getattr(resp, 'usage', None)
            if isinstance(usage, dict):
                from core.harness.execution.pipeline_stage import record_stage_tokens
                _sk = str(getattr(stage, "id", "") or node_type or "llm_node")
                _aliases = []
                for _a in (
                    getattr(stage, "output_artifact", None),
                    getattr(stage, "skill_name", None),
                    getattr(stage, "agent_id", None),
                ):
                    _t = str(_a or "").strip()
                    if _t and _t != _sk and _t not in _aliases:
                        _aliases.append(_t)
                record_stage_tokens(
                    state,
                    int(usage.get("total_tokens", 0) or 0),
                    stage_key=_sk,
                    also_keys=_aliases,
                    prompt=int(usage.get("prompt_tokens", 0) or 0),
                    completion=int(usage.get("completion_tokens", 0) or 0),
                )
            return result_text

        if node_type == 'code':
            # Execute via sys_tool_call → CodeExecutionTool (trace_id + PolicyGate)
            lang = node_cfg.get('language', 'python')
            snippet = node_cfg.get('snippet', 'print("hello")')
            timeout_ms = node_cfg.get('timeout_sec', 30) * 1000
            from core.harness.syscalls.tool import sys_tool_call
            try:
                result = await sys_tool_call(
                    'code_execute',
                    {'language': lang, 'code': snippet, 'timeout': timeout_ms},
                    trace_context={"source": f"workflow_code_{stage.id}"}
                )
                output = getattr(result, 'output', '') or str(result)
                if hasattr(result, 'success') and not result.success:
                    return f"Code execution failed: {getattr(result, 'error', 'unknown')}"
                return output
            except Exception as e:
                return f"Code execution failed: {e}"

        if node_type == 'http':
            # Execute via sys_tool_call → HTTPClientTool (trace_id + SSRF proxy support)
            method = node_cfg.get('method', 'GET')
            url = node_cfg.get('url', '')
            if not url:
                return "HTTP node: no URL configured"
            headers_str = node_cfg.get('headers', '{}')
            headers = json.loads(headers_str) if isinstance(headers_str, str) else headers_str
            body = node_cfg.get('body', '')
            timeout_ms = int(node_cfg.get('read_timeout', node_cfg.get('timeout_sec', 15))) * 1000
            connect_timeout = int(node_cfg.get('connect_timeout', 10))
            write_timeout = int(node_cfg.get('write_timeout', 10))
            from core.harness.syscalls.tool import sys_tool_call
            try:
                tool_params = {'method': method, 'url': url, 'headers': headers, 'body': body,
                     'timeout': timeout_ms, 'connect_timeout': connect_timeout, 'write_timeout': write_timeout}
                # Auth params
                auth_type = node_cfg.get('auth_type', 'none')
                if auth_type != 'none':
                    tool_params['auth_type'] = auth_type
                    if auth_type == 'basic':
                        tool_params['auth_user'] = node_cfg.get('auth_user', '')
                        tool_params['auth_pass'] = node_cfg.get('auth_pass', '')
                    elif auth_type == 'bearer':
                        tool_params['auth_token'] = node_cfg.get('auth_token', '')
                    elif auth_type == 'apikey':
                        tool_params['auth_key_name'] = node_cfg.get('auth_key_name', '')
                        tool_params['auth_key_value'] = node_cfg.get('auth_key_value', '')
                result = await sys_tool_call(
                    'http_request', tool_params,
                    trace_context={"source": f"workflow_http_{stage.id}"}
                )
                output = getattr(result, 'output', '') or str(result)
                if hasattr(result, 'success') and not result.success:
                    return f"HTTP request failed: {getattr(result, 'error', 'unknown')}"
                return f"HTTP {getattr(result, 'status_code', '?')}: {str(output)[:5000]}"
            except Exception as e:
                return f"HTTP request failed: {e}"

        if node_type == 'condition':
            # Support both legacy single-expression and new multi-rule evaluation
            rules = node_cfg.get('rules', None)
            true_label = node_cfg.get('true_label', 'True')
            false_label = node_cfg.get('false_label', 'False')
            # Build context from upstream artifacts
            ctx_vars = {}
            for s in self._config.stages:
                val = state.get(s.output_artifact)
                if val:
                    if isinstance(val, dict):
                        ctx_vars[s.output_artifact] = val
                    elif isinstance(val, str):
                        ctx_vars[s.output_artifact] = val[:200]
            try:
                if rules and isinstance(rules, list) and len(rules) > 0:
                    # Multi-rule evaluation: [{field, op, value}], logic=AND|OR
                    logic = node_cfg.get('logic', 'AND')
                    results = []
                    for rule in rules:
                        field = rule.get('field', '')
                        op = rule.get('op', '==')
                        val = rule.get('value', '')
                        # Resolve field from context
                        actual = ctx_vars.get(field)
                        if actual is None:
                            results.append(False)
                            continue
                        if isinstance(actual, dict):
                            actual = actual.get(val) if op == 'has_key' else str(actual)
                        if isinstance(actual, str):
                            val = str(val)
                        # Evaluate
                        try:
                            if op == '==': r = actual == val
                            elif op == '!=': r = actual != val
                            elif op == '>': r = float(actual) > float(val)
                            elif op == '<': r = float(actual) < float(val)
                            elif op == '>=': r = float(actual) >= float(val)
                            elif op == '<=': r = float(actual) <= float(val)
                            elif op == 'contains': r = str(val).lower() in str(actual).lower()
                            elif op == 'not_contains': r = str(val).lower() not in str(actual).lower()
                            elif op == 'is_empty': r = not bool(actual)
                            elif op == 'not_empty': r = bool(actual)
                            elif op == 'has_key': r = isinstance(actual, dict) and val in actual
                            else: r = False
                        except Exception: r = False
                        results.append(r)
                    passed = all(results) if logic == 'AND' else any(results)
                else:
                    # Legacy single-expression mode
                    expr = node_cfg.get('expression', 'true')
                    result = eval(expr, {"__builtins__": {}}, ctx_vars)
                    if isinstance(result, str):
                        result = result.lower() in ('true', 'yes', '1')
                    passed = bool(result)
                return f"Condition: {true_label if passed else false_label}"
            except Exception as e:
                return f"Condition eval failed: {e}"

        if node_type == 'knowledge':
            # Execute via sys_tool_call → KBQueryTool (trace_id + PolicyGate)
            kb_name = node_cfg.get('kb_name', '')
            kb_query = node_cfg.get('query') or prompt
            kb_top_k = int(node_cfg.get('top_k', 3))
            kb_rerank = node_cfg.get('rerank', False)
            kb_vector_provider = node_cfg.get('vector_search_provider', '')
            if not kb_query.strip():
                return "Knowledge node: no query provided"
            # Optional: vector search via lancedb
            if kb_vector_provider == 'lancedb':
                try:
                    import lancedb
                    db_path = node_cfg.get('vector_db_path', get_aiplat_data_dir("vectors"))
                    db = lancedb.connect(db_path)
                    table_names = db.table_names()
                    target_table = kb_name if kb_name and kb_name in table_names else (table_names[0] if table_names else None)
                    if target_table:
                        tbl = db.open_table(target_table)
                        results = tbl.search(kb_query).limit(kb_top_k).to_list()
                        chunks = [f"[{i+1}] {r.get('content', str(r))[:500]}" for i, r in enumerate(results)]
                        return "Vector search results:\n" + "\n".join(chunks) if chunks else "No vector results found"
                except ImportError:
                    pass  # lancedb not installed, fall through to kb_query  # noqa: optional-dependency
                except Exception as e:
                    return f"Vector search failed: {e}"
            from core.harness.syscalls.tool import sys_tool_call
            try:
                result = await sys_tool_call(
                    'kb_query',
                    {'collection_id': kb_name or DomainRouter.default_collection(), 'question': kb_query, 'limit': kb_top_k},
                    trace_context={"source": f"workflow_knowledge_{stage.id}"}
                )
                output = getattr(result, 'output', '') or str(result)
                if hasattr(result, 'success') and not result.success:
                    return f"Knowledge retrieval failed: {getattr(result, 'error', 'unknown')}"
                # Optional re-ranking via InfraReranker (W4/A2 migrate — no engine LLM prompt)
                if kb_rerank and output:
                    try:
                        import re as _re_rr
                        from core.harness.infrastructure.base_model_adapter import create_adapter
                        raw = str(output)
                        parts = [p.strip() for p in _re_rr.split(r"\n\s*---\s*\n|\n\n+", raw) if p.strip()]
                        if len(parts) < 2:
                            parts = [ln.strip() for ln in raw.splitlines() if ln.strip()]
                        candidates = [{"text": p[:2000]} for p in parts[: max(int(kb_top_k or 5) * 3, 8)]]
                        ranked = None
                        if candidates:
                            adapter = create_adapter("reranker")
                            ranked = adapter.rerank(kb_query, candidates, top_k=int(kb_top_k or 5))
                        if ranked:
                            lines = []
                            for i, r in enumerate(ranked[: int(kb_top_k or 5)]):
                                t = str(r.get("text") or "")[:500]
                                lines.append(f"[{i+1}] {t}")
                            output = "[Re-ranked]\n" + "\n".join(lines)
                        else:
                            logging.getLogger(__name__).debug(
                                "workflow knowledge rerank: InfraReranker unavailable; keeping original hits"
                            )
                    except Exception: logging.warning('best-effort operation', exc_info=True)  # noqa: intentional — best-effort operation, logged at debug
                return str(output)[:5000] or "Knowledge node: no results"
            except Exception as e:
                return f"Knowledge retrieval failed: {e}"

        if node_type == 'tool':
            tool_name = node_cfg.get('tool_name', '')
            tool_params_str = node_cfg.get('params', '{}')
            if not tool_name:
                return "Tool node: no tool name configured"
            try:
                import json as _json
                params = _json.loads(tool_params_str) if isinstance(tool_params_str, str) else tool_params_str
                from core.harness.syscalls.tool import sys_tool_call
                result = await sys_tool_call(tool_name, params or {}, trace_context={"source": f"workflow_tool_{stage.id}"})
                return f"Tool '{tool_name}': {str(result)[:2000]}"
            except Exception as e:
                return f"Tool call failed: {e}"

        if node_type == 'list':
            # List operator: filter/sort/slice/map on upstream array
            operation = node_cfg.get('operation', 'filter')
            param = node_cfg.get('list_param', '')
            # Get upstream data (first available array from input artifacts)
            upstream_data = None
            for s in self._config.stages:
                val = state.get(s.output_artifact)
                if isinstance(val, list):
                    upstream_data = val
                    break
                elif isinstance(val, dict):
                    for v in val.values():
                        if isinstance(v, list):
                            upstream_data = v
                            break
                    if upstream_data: break
            if not isinstance(upstream_data, list):
                return "List operator: no upstream list found, or upstream output is not a list"
            try:
                if operation == 'filter':
                    # param: Python expression, e.g., "item.get('price',0) > 100"
                    result = [item for item in upstream_data if eval(param, {"__builtins__": {}}, {"item": item})]
                elif operation == 'sort':
                    # param: "price desc" or "price"
                    parts = param.strip().split()
                    key = parts[0] if parts else ''
                    reverse = len(parts) > 1 and parts[1].lower() == 'desc'
                    if key:
                        result = sorted(upstream_data, key=lambda x: (x.get(key, 0) if isinstance(x, dict) else x), reverse=reverse)
                    else:
                        result = sorted(upstream_data, reverse=reverse)
                elif operation == 'slice':
                    # param: "0:10" or "5:"
                    parts = param.strip().split(':')
                    start = int(parts[0]) if parts[0] else 0
                    end = int(parts[1]) if len(parts) > 1 and parts[1] else len(upstream_data)
                    result = upstream_data[start:end]
                elif operation == 'map':
                    # param: "item.name" or Python expression
                    result = [eval(param, {"__builtins__": {}}, {"item": item}) for item in upstream_data]
                else:
                    result = upstream_data
                return f"List {operation}: {len(upstream_data)} → {len(result)} items"
            except Exception as e:
                return f"List operation failed: {e}"

        if node_type == 'assigner':
            target_var = node_cfg.get('target_var', '')
            expr = node_cfg.get('expression', '')
            if not target_var or not expr.strip():
                return "Assigner: target variable name and expression required"
            # Build context from upstream artifacts
            ctx = {}
            for s in self._config.stages:
                val = state.get(s.output_artifact)
                if val:
                    ctx[s.output_artifact] = val
            try:
                result = eval(expr, {"__builtins__": {}}, {"data": ctx, **ctx})
                return json.dumps({target_var: result}, ensure_ascii=False)
            except Exception as e:
                return f"Assigner evaluation failed: {e}"

        if node_type == 'loop':
            source_var = node_cfg.get('source_var', '')
            body_template = node_cfg.get('body_template', '')
            loop_mode = node_cfg.get('loop_mode', 'sequential')
            max_concurrency = int(node_cfg.get('max_concurrency', 5))
            if not source_var or not body_template.strip():
                return "Loop node: source variable and body template required"
            # Find upstream array
            upstream_array = None
            for s in self._config.stages:
                val = state.get(s.output_artifact)
                if isinstance(val, dict):
                    if source_var in val and isinstance(val[source_var], list):
                        upstream_array = val[source_var]
                        break
                    for v in val.values():
                        if isinstance(v, dict) and source_var in v and isinstance(v[source_var], list):
                            upstream_array = v[source_var]
                            break
                    if upstream_array: break
                elif isinstance(val, list) and source_var and source_var in str(val):
                    upstream_array = val
                    break
            if not isinstance(upstream_array, list):
                return f"Loop node: '{source_var}' not found or not an array in upstream output"
            results = []
            ctx_base = {}
            for s in self._config.stages:
                v = state.get(s.output_artifact)
                if v: ctx_base[s.output_artifact] = v
            if loop_mode == 'parallel':
                try:
                    from core.harness.integration import get_parallel_executor
                    _pe = get_parallel_executor()
                    parallel_analyze, create_dummy_agent, EmbeddingBridge = _pe.parallel_analyze, _pe.create_dummy_agent, _pe.EmbeddingBridge
                    topics = [
                        self._render_jinja2(body_template, {**ctx_base, 'loop': {'item': item, 'index': idx}}).strip()
                        for idx, item in enumerate(upstream_array)
                    ]
                    map_result = await parallel_analyze(
                        topics, create_dummy_agent, max_concurrency=max_concurrency)
                    raw_results = [str(r.get("output", r)) if isinstance(r, dict) else str(r)
                                   for r in map_result.get("results", [])]
                    # EmbeddingBridge: compress results
                    bridge = EmbeddingBridge(compression_ratio=0.5)
                    compacted = []
                    for r in raw_results:
                        if isinstance(r, str) and len(r) > 1500:
                            _vec, summary = await bridge.encode(r)
                            compacted.append(f"[EmbeddingBridge:{summary}]")
                        else:
                            compacted.append(r)
                    results = compacted
                except Exception:
                    for idx, item in enumerate(upstream_array):
                        ctx = {**ctx_base, 'loop': {'item': item, 'index': idx}}
                        try:
                            results.append(self._render_jinja2(body_template, ctx).strip())
                        except Exception as e:
                            results.append(f"Error at index {idx}: {e}")
            else:
                for idx, item in enumerate(upstream_array):
                    ctx = {**ctx_base, 'loop': {'item': item, 'index': idx}}
                    try:
                        rendered = self._render_jinja2(body_template, ctx)
                        results.append(rendered.strip())
                    except Exception as e:
                        results.append(f"Error at index {idx}: {e}")
            return json.dumps({'results': results, 'count': len(results), 'mode': loop_mode}, ensure_ascii=False)

        if node_type == 'aggregator':
            # Collect all upstream artifacts into a single merged object
            mode = node_cfg.get('agg_mode', 'object')
            collected = {}
            for s in self._config.stages:
                val = state.get(s.output_artifact)
                if val:
                    collected[s.output_artifact or s.id] = val
            if mode == 'list':
                return json.dumps(list(collected.values()), ensure_ascii=False)
            return json.dumps(collected, ensure_ascii=False)

        if node_type == 'template':
            tpl = node_cfg.get('template', '')
            if not tpl.strip():
                return "Template node: no template provided"
            # Build context from upstream artifacts
            ctx = {}
            for s in self._config.stages:
                val = state.get(s.output_artifact)
                if val:
                    ctx[s.output_artifact] = val
            try:
                result = self._render_jinja2(tpl, ctx)
                return result
            except Exception as e:
                return f"Template rendering failed: {e}"

        if node_type == 'algorithm':
            # Deterministic computation — no LLM, guaranteed reproducible
            func_name = node_cfg.get('function_name', '')
            if not func_name:
                return json.dumps({"success": False, "error": "algorithm node: no function_name configured"})

            func_params = node_cfg.get('function_params', {})
            if isinstance(func_params, str):
                try:
                    func_params = json.loads(func_params)
                except Exception:
                    func_params = {}

            # Resolve upstream artifact references in params
            upstream = {}
            for s in self._config.stages:
                val = state.get(s.output_artifact)
                if val is not None:
                    upstream[s.output_artifact] = val

            from core.harness.execution.algorithm_node import execute_algorithm
            algo_result = execute_algorithm(func_name, func_params, upstream_artifacts=upstream)
            return json.dumps(algo_result, ensure_ascii=False, default=str)

        if node_type == 'plan':
            # Planner-Generator-Evaluator: structured task plan output
            plan_hint = node_cfg.get('hint', 'Break down the objective into 3-7 verifiable tasks.')
            plan_format = node_cfg.get('format', 'json')
            from core.harness.utils.prompt_loader import _sync_resolve
            prompt = _sync_resolve("technical-planner", context=plan_hint)
            from core.harness.syscalls.llm import sys_llm_generate
            from core.harness.utils.model_injection import best_model_for_purpose
            # Engine infra — progress + trace (shared with _run_stage_skill)
            _plan_model = best_model_for_purpose("chat")
            # bypass-ok: workflow_plan_node
            resp = await sys_llm_generate(
                None, [{"role": "user", "content": prompt}],
                model_name=_plan_model,
                max_tokens=1000,
                trace_context={"source": f"workflow_plan_{stage.id}"},
            )
            plan_text = getattr(resp, 'content', '') or str(resp)
            # Engine infra — model health recording
            try:
                from core.harness.utils.model_injection import _record_success as _plan_record_success
                _plan_record_success(_plan_model, latency_ms=0, purpose="chat")
            except Exception:
                logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)
            state["_task_plan"] = plan_text
            return plan_text

        # Fallback: conversational agents use core_chat, react uses StageRunner
        if not stage_uses_react_loop(stage, agent_type):
            import uuid as _uuid
            from core.api.intents import core_chat, ChatContext
            result = await core_chat(ChatContext(
                agent_name=stage.agent_id,
                session_id=f"{state.get('session_id', 'pipeline')}_stage_{stage.id}",
                user_input=prompt,
                model=stage_model,  # FIX #5: Pass stage model config
            ))
            state["_stage_trace_id"] = result.trace_id
            return result.reply or ""

        # ReAct loop path (code generation, default): direct StageRunner
        # Model swap is handled by the caller (_exec_stage) under _model_lock.
        return await self._stage_runner.run(prompt, state, stage=stage)


