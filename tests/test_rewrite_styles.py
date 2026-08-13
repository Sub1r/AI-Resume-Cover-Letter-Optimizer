from ats.rewrite.rewrite_styles import RewriteStyle


def test_rewrite_style_values():

    assert RewriteStyle.PROFESSIONAL == "Professional"
    assert RewriteStyle.CONCISE == "Concise"
    assert RewriteStyle.ATS_OPTIMIZED == "ATS Optimized"
    assert RewriteStyle.FRIENDLY == "Friendly"
    assert RewriteStyle.EXECUTIVE == "Executive"