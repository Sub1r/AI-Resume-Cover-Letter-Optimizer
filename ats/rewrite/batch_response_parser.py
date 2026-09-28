import json


def parse_batch_response(
    response: str,
) -> dict[int, str]:

    try:
        data = json.loads(response)
    except json.JSONDecodeError as exc:
        raise ValueError("Invalid JSON response.") from exc

    if not isinstance(data, list):
        raise ValueError("Expected a JSON array response.")

    rewrites = {}

    for item in data:
        if not isinstance(item, dict):
            raise ValueError("Expected every item to be a JSON object.")
        if "id" not in item or "rewritten" not in item:
            raise ValueError(
                "Each item must contain 'id' and 'rewritten' keys."
            )
        rewrites[item["id"]] = item["rewritten"]

    return rewrites