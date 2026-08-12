import json


def parse_batch_response(
    response: str,
) -> dict[int, str]:

    try:
        data = json.loads(response)
    except json.JSONDecodeError as exc:
        raise ValueError("Invalid JSON response.") from exc

    rewrites = {}

    for item in data:
        rewrites[item["id"]] = item["rewritten"]

    return rewrites