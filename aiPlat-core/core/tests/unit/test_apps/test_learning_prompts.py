"""learning prompts 须经 prompt_loader，禁在 assessment/paths 内嵌「你是」。"""


def test_register_learning_prompts_resolves_templates():
    from core.apps.learning.prompts import register_learning_prompts
    from core.harness.utils.prompt_loader import _sync_resolve

    register_learning_prompts()
    open_ended = _sync_resolve(
        "learning-assess-open-ended",
        question="Q1",
        rubric="R1",
        answer_text="A1",
    )
    assert "Q1" in open_ended and "R1" in open_ended and "A1" in open_ended
    coding = _sync_resolve(
        "learning-assess-coding",
        question="Q2",
        rubric="R2",
        code="print(1)",
    )
    assert "print(1)" in coding
    body = _sync_resolve(
        "learning-chapter-body",
        path_name="path-a",
        title="T",
        target_role="learner",
        estimated_minutes="10",
        concepts_str="- c1",
    )
    assert "path-a" in body and "T" in body
