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


def test_parse_batch_response_dict_not_list():
    """A JSON object instead of array must raise ValueError."""
    with pytest.raises(ValueError, match="Expected a JSON array response."):
        parse_batch_response('{"id": 1, "rewritten": "x"}')


def test_parse_batch_response_wrapped_array_object():
    """A JSON object wrapping the array must raise ValueError."""
    with pytest.raises(ValueError, match="Expected a JSON array response."):
        parse_batch_response('{"rewrites": [{"id": 1, "rewritten": "x"}]}')


def test_parse_batch_response_list_of_non_dicts():
    """A list containing non-dict items must raise ValueError."""
    with pytest.raises(ValueError, match="Expected every item to be a JSON object."):
        parse_batch_response('[1, 2]')


def test_parse_batch_response_missing_id_key():
    """A dict item missing the 'id' key must raise ValueError."""
    with pytest.raises(ValueError, match="'id' and 'rewritten'"):
        parse_batch_response('[{"rewritten": "x"}]')


def test_parse_batch_response_missing_rewritten_key():
    """A dict item missing the 'rewritten' key must raise ValueError."""
    with pytest.raises(ValueError, match="'id' and 'rewritten'"):
        parse_batch_response('[{"id": 1}]')