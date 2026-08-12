from ats.rewrite.batch_models import (
    BatchRewriteItem,
    BatchRewriteRequest,
)
from ats.rewrite.batch_prompt_builder import (
    build_batch_rewrite_prompt,
)


def test_build_batch_rewrite_prompt():

    request = BatchRewriteRequest(
        category="Skills",
        rewrite_goal="Professional",
        items=[
            BatchRewriteItem(
                id=1,
                original_text="Add Python.",
            ),
            BatchRewriteItem(
                id=2,
                original_text="Add Docker.",
            ),
        ],
    )

    prompt = build_batch_rewrite_prompt(request)

    assert "Skills" in prompt
    assert "Professional" in prompt

    assert "Add Python." in prompt
    assert "Add Docker." in prompt

    assert '"id": 1' in prompt
    assert '"id": 2' in prompt

    assert '"rewritten"' in prompt

    assert "Return ONLY valid JSON." in prompt
    assert "Never invent information." in prompt