"""
Safe JSON parsing from LLM responses.
"""
import json
import logging
import re
from typing import Any, Dict, List, Union

logger = logging.getLogger(__name__)

CODE_BLOCK_PATTERN = re.compile(r"```(?:json|sql)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)


def _try_load_json(text: str):
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


def _extract_balanced_json(text: str) -> str:
    """Return the first balanced JSON array/object substring."""
    start_index = None
    opening_char = ""
    closing_char = ""
    depth = 0
    in_string = False
    escape = False

    for index, char in enumerate(text):
        if start_index is None:
            if char in "[{":
                start_index = index
                opening_char = char
                closing_char = "]" if char == "[" else "}"
                depth = 1
            continue

        if escape:
            escape = False
            continue

        if char == "\\":
            escape = True
            continue

        if char == '"':
            in_string = not in_string
            continue

        if in_string:
            continue

        if char == opening_char:
            depth += 1
        elif char == closing_char:
            depth -= 1
            if depth == 0:
                return text[start_index:index + 1]

    return ""


def safe_parse_json(response: str, default: Any = None) -> Union[Dict, List, Any]:
    """
    Safely parse JSON from LLM response with fallback.
    """
    default_value = [] if default == [] else (default or {})
    if not response:
        return default_value

    response = response.strip()

    direct = _try_load_json(response)
    if direct is not None:
        return direct

    for match in CODE_BLOCK_PATTERN.finditer(response):
        candidate = match.group(1).strip()
        parsed = _try_load_json(candidate)
        if parsed is not None:
            return parsed

    balanced = _extract_balanced_json(response)
    if balanced:
        parsed = _try_load_json(balanced)
        if parsed is not None:
            return parsed

    logger.warning("Failed to parse JSON from: %s", response[:200])
    return default_value


def extract_kpis_from_response(response: str) -> List[Dict]:
    """Extract KPI definitions from LLM response."""
    data = safe_parse_json(response, [])

    if isinstance(data, dict):
        return [data]
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]

    logger.warning("Unexpected KPI response type: %s", type(data))
    return []


def extract_insights_from_response(response: str) -> List[Dict]:
    """Extract insight definitions from LLM response."""
    return extract_kpis_from_response(response)
