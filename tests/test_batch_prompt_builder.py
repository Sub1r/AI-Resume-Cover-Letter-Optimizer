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


def test_batch_prompt_contains_conditional_preservation_instruction():
    """The prompt must explicitly instruct the model to preserve conditional
    and qualifying language from the original recommendation."""

    request = BatchRewriteRequest(
        category="Skills",
        rewrite_goal="Professional",
        items=[
            BatchRewriteItem(
                id=1,
                title="Missing Technical Skills",
                issue="Python is missing from the resume.",
                recommendation="Add Python if you have experience with it.",
            ),
        ],
    )

    prompt = build_batch_rewrite_prompt(request)

    # The prompt must tell the model not to drop conditional/qualifying phrases.
    assert "conditional" in prompt.lower() or "qualifying" in prompt.lower()
    # Specifically, "only if applicable" or equivalent wording must appear.
    assert "if applicable" in prompt or "only if" in prompt
    # The prompt must prohibit converting optional advice into unconditional.
    assert "unconditional" in prompt.lower() or "optional" in prompt.lower()


def test_batch_prompt_omits_category_when_none_and_includes_when_set():
    without_category = BatchRewriteRequest(
        category="Skills",
        rewrite_goal="Professional",
        items=[
            BatchRewriteItem(
                id=1,
                title="Missing Python",
                issue="Python missing.",
                recommendation="Add Python.",
            )
        ],
    )
    assert '"category"' not in build_batch_rewrite_prompt(without_category)

    with_category = BatchRewriteRequest(
        category="All Categories",
        rewrite_goal="Professional",
        items=[
            BatchRewriteItem(
                id=1,
                title="Weak project bullets",
                issue="No metrics.",
                recommendation="Add measurable metrics.",
                category="Projects",
            )
        ],
    )
    prompt = build_batch_rewrite_prompt(with_category)
    assert '"category": "Projects"' in prompt