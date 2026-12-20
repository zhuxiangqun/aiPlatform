"""record_stage_tokens — Factory run billing accumulator."""

from core.harness.execution.pipeline_stage import record_stage_tokens, tokens_from_llm_response


class _Resp:
    def __init__(self, prompt=0, completion=0, total=0, model_name="m"):
        self.input_tokens = prompt
        self.output_tokens = completion
        self.tokens_used = total
        self.model_name = model_name

    @property
    def usage(self):
        t = self.tokens_used or (self.input_tokens + self.output_tokens)
        return {
            "prompt_tokens": self.input_tokens,
            "completion_tokens": self.output_tokens,
            "total_tokens": t,
        }


def test_record_stage_tokens_accumulates_by_key():
    state = {}
    record_stage_tokens(state, 100, stage_key="s1", model="a", prompt=80, completion=20)
    record_stage_tokens(state, 50, stage_key="s1", prompt=10, completion=40)
    assert state["_stage_tokens_used"] == 150
    assert state["stage_tokens"]["s1"]["tokens"] == 150
    assert state["stage_tokens"]["s1"]["prompt"] == 90
    assert state["stage_tokens"]["s1"]["model"] == "a"


def test_record_stage_tokens_also_keys_mirror_no_double_count():
    """also_keys 只镜像主键，不得把 n 再加到别名上。"""
    state = {}
    record_stage_tokens(
        state,
        200,
        stage_key="qa_agent",
        also_keys=["test_cases", "test_case_generation"],
        model="deepseek-chat",
        prompt=120,
        completion=80,
    )
    assert state["_stage_tokens_used"] == 200
    assert state["stage_tokens"]["qa_agent"]["tokens"] == 200
    assert state["stage_tokens"]["test_cases"]["tokens"] == 200
    assert state["stage_tokens"]["test_cases"]["model"] == "deepseek-chat"
    assert state["stage_tokens"]["test_case_generation"]["tokens"] == 200
    # 第二次：主键再累加；别名仍等于主键，不双计
    record_stage_tokens(
        state,
        50,
        stage_key="qa_agent",
        also_keys=["test_cases"],
        prompt=30,
        completion=20,
    )
    assert state["_stage_tokens_used"] == 250
    assert state["stage_tokens"]["qa_agent"]["tokens"] == 250
    assert state["stage_tokens"]["test_cases"]["tokens"] == 250


def test_tokens_from_llm_response_estimates_when_empty():
    total, prompt, completion, model, estimated = tokens_from_llm_response(
        _Resp(),
        fallback_texts=["abcd" * 100],
    )
    assert estimated is True
    assert total == 100
    assert prompt == 0
    assert model == "m"


def test_tokens_from_llm_response_prefers_usage():
    total, prompt, completion, model, estimated = tokens_from_llm_response(
        _Resp(prompt=10, completion=5, total=15, model_name="x"),
        fallback_texts=["ignored"],
    )
    assert estimated is False
    assert (total, prompt, completion, model) == (15, 10, 5, "x")
