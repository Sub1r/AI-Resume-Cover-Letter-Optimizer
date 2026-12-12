import json
import re


_CODE_FENCE_RE = re.compile(
    r"^\s*```(?:json)?\s*\n?(.*?)\n?\s*```\s*$",
    re.DOTALL | re.IGNORECASE,
)


def _strip_code_fence(response: str) -> str:
    stripped = response.strip()
    match = _CODE_FENCE_RE.match(stripped)
    if match:
        return match.group(1).strip()
    return stripped


def parse_batch_response(
    response: str,
) -> dict[int, str]:

    cleaned = _strip_code_fence(response)

    try:
        data = json.loads(cleaned)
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
