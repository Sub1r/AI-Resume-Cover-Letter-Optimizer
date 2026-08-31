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
                title="Missing Technical Skills",
                issue="Python is missing from the resume.",
                recommendation="Add Python.",
            ),

            BatchRewriteItem(
                id=2,
                title="Missing Technical Skills",
                issue="Docker is missing from the resume.",
                recommendation="Add Docker.",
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

    assert "Return ONLY JSON." in prompt
    assert "Never invent facts." in prompt