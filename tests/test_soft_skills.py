from ats.soft_skills import extract_soft_skills


def test_extract_single_soft_skill():
    text = """
    Excellent communication skills.
    """

    assert extract_soft_skills(text) == {
        "communication"
    }


def test_extract_multiple_soft_skills():
    text = """
    Leadership
    Teamwork
    Problem Solving
    """

    assert extract_soft_skills(text) == {
        "leadership",
        "teamwork",
        "problem solving",
    }


def test_ignore_unknown_words():
    text = """
    Python
    Docker
    Kubernetes
    """

    assert extract_soft_skills(text) == set()


def test_case_insensitive():
    text = """
    COMMUNICATION
    LEADERSHIP
    """

    assert extract_soft_skills(text) == {
        "communication",
        "leadership",
    }