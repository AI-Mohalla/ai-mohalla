"""Safe template variable interpolation and declarative condition evaluation (never eval/exec)."""
import json
import re
from typing import Any

_TEMPLATE_RE = re.compile(r"\{\{\s*([a-zA-Z0-9_.-]+)\s*\}\}")


def resolve_path(context: dict[str, Any], path: str) -> Any:
    """Resolve dot-separated paths like 'researcher.output' or 'reviewer.json.status'."""
    parts = [p for p in path.split(".") if p]
    current: Any = context
    for part in parts:
        if isinstance(current, dict):
            if part in current:
                current = current[part]
            else:
                return None
        elif isinstance(current, list) and part.isdigit():
            idx = int(part)
            current = current[idx] if 0 <= idx < len(current) else None
        else:
            return None
    return current


def render_template(template: str, context: dict[str, Any]) -> str:
    """Substitute {{node_key.field}} references cleanly with stringified values."""
    if not template:
        return ""

    def _replace(match: re.Match[str]) -> str:
        val = resolve_path(context, match.group(1))
        if val is None:
            return ""
        if isinstance(val, (dict, list)):
            return json.dumps(val, ensure_ascii=False)
        return str(val)

    return _TEMPLATE_RE.sub(_replace, template)


def extract_template_references(text: str) -> list[str]:
    if not text:
        return []
    return [m.group(1) for m in _TEMPLATE_RE.finditer(text)]


def parse_json_payload(text: str) -> dict[str, Any] | list[Any] | None:
    """Best-effort extraction of structured JSON from markdown code fences or raw JSON."""
    if not isinstance(text, str) or not text.strip():
        return None
    stripped = text.strip()
    try:
        parsed = json.loads(stripped)
        if isinstance(parsed, (dict, list)):
            return parsed
    except (ValueError, TypeError):
        pass
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", stripped, re.IGNORECASE)
    if fence_match:
        try:
            parsed = json.loads(fence_match.group(1).strip())
            if isinstance(parsed, (dict, list)):
                return parsed
        except (ValueError, TypeError):
            pass
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start != -1 and end > start:
        try:
            parsed = json.loads(stripped[start : end + 1])
            if isinstance(parsed, (dict, list)):
                return parsed
        except (ValueError, TypeError):
            pass
    return None


SUPPORTED_OPERATORS = {
    "equals",
    "not_equals",
    "contains",
    "not_contains",
    "starts_with",
    "gt",
    "gte",
    "lt",
    "lte",
    "regex_match",
    "is_empty",
    "not_empty",
}


def evaluate_condition(rule: dict[str, Any], context: dict[str, Any]) -> bool:
    """Evaluate a declarative condition rule without dynamic code execution."""
    if not rule:
        return True

    field = str(rule.get("field") or "").strip()
    operator = str(rule.get("operator") or "equals").strip()
    expected = rule.get("value")
    case_sensitive = bool(rule.get("case_sensitive", False))

    if operator not in SUPPORTED_OPERATORS:
        raise ValueError(f"Unsupported condition operator: {operator}")

    raw_actual = resolve_path(context, field) if field else None

    if operator == "is_empty":
        return raw_actual is None or (isinstance(raw_actual, (str, list, dict)) and len(raw_actual) == 0)
    if operator == "not_empty":
        return raw_actual is not None and not (isinstance(raw_actual, (str, list, dict)) and len(raw_actual) == 0)

    if operator in {"gt", "gte", "lt", "lte"}:
        try:
            actual_num = float(raw_actual)
            expected_num = float(expected)
        except (TypeError, ValueError):
            return False
        if operator == "gt":
            return actual_num > expected_num
        if operator == "gte":
            return actual_num >= expected_num
        if operator == "lt":
            return actual_num < expected_num
        return actual_num <= expected_num

    actual_str = "" if raw_actual is None else str(raw_actual)
    expected_str = "" if expected is None else str(expected)
    if not case_sensitive:
        actual_cmp = actual_str.casefold()
        expected_cmp = expected_str.casefold()
    else:
        actual_cmp = actual_str
        expected_cmp = expected_str

    if operator == "equals":
        return actual_cmp == expected_cmp
    if operator == "not_equals":
        return actual_cmp != expected_cmp
    if operator == "contains":
        return expected_cmp in actual_cmp
    if operator == "not_contains":
        return expected_cmp not in actual_cmp
    if operator == "starts_with":
        return actual_cmp.startswith(expected_cmp)
    if operator == "regex_match":
        if len(expected_str) > 200:
            raise ValueError("Condition regex exceeds maximum length.")
        flags = 0 if case_sensitive else re.IGNORECASE
        try:
            return bool(re.search(expected_str, actual_str, flags))
        except re.error as exc:
            raise ValueError("Invalid condition regex pattern.") from exc

    return False
