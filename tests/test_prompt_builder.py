from ats.rewrite.prompt_builder import build_rewrite_prompt
from ats.rewrite.rewrite_models import RewriteRequest


def test_build_rewrite_prompt():
    request = RewriteRequest(
        original_text="Worked on authentication.",
        rewrite_goal="Professional",
        section="Experience",
    )

    prompt = build_rewrite_prompt(request)

    assert "Worked on authentication." in prompt
    assert "Professional" in prompt
    assert "Experience" in prompt
    assert "Never invent facts" in prompt
    assert "Preserve the original meaning" in prompt