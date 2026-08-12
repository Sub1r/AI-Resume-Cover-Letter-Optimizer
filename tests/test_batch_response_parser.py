import pytest

from ats.rewrite.batch_response_parser import (
    parse_batch_response,
)


def test_parse_batch_response():

    response = """
    [
        {
            "id": 1,
            "rewritten": "Add Python."
        },
        {
            "id": 2,
            "rewritten": "Add Docker."
        }
    ]
    """

    result = parse_batch_response(response)

    assert len(result) == 2

    assert result[1] == "Add Python."
    assert result[2] == "Add Docker."


def test_parse_batch_response_invalid_json():

    with pytest.raises(ValueError, match="Invalid JSON response."):
        parse_batch_response("Not JSON")