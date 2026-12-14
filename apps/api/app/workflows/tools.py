"""Real, safe backend tools for Workflow Tool Nodes (no arbitrary code execution)."""
import ast
import ipaddress
import json
import math
import operator
import socket
from typing import Any
from urllib.parse import urlsplit

import httpx

from app.config import settings

_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}
_MATH_FUNCS = {
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
    "sqrt": math.sqrt,
    "ceil": math.ceil,
    "floor": math.floor,
}


def _eval_math_ast(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval_math_ast(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return float(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        left = _eval_math_ast(node.left)
        right = _eval_math_ast(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 100:
            raise ValueError("Exponent too large.")
        return float(_BIN_OPS[type(node.op)](left, right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return float(_UNARY_OPS[type(node.op)](_eval_math_ast(node.operand)))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _MATH_FUNCS:
        args = [_eval_math_ast(a) for a in node.args]
        return float(_MATH_FUNCS[node.func.id](*args))
    raise ValueError("Unsupported mathematical expression.")


def run_calculator(expression: str) -> dict[str, Any]:
    cleaned = expression.strip()
    if not cleaned or len(cleaned) > 256:
        raise ValueError("Calculator expression must be 1–256 characters.")
    tree = ast.parse(cleaned, mode="eval")
    value = _eval_math_ast(tree)
    return {"output": str(value), "value": value, "expression": cleaned}


def run_json_validator(raw_text: str) -> dict[str, Any]:
    try:
        parsed = json.loads(raw_text)
    except (ValueError, TypeError) as exc:
        return {"valid": False, "error": str(exc), "output": f"Invalid JSON: {exc}"}
    keys = list(parsed.keys()) if isinstance(parsed, dict) else []
    return {
        "valid": True,
        "parsed": parsed,
        "keys": keys,
        "output": json.dumps(parsed, indent=2, ensure_ascii=False),
    }


def run_document_parser(text: str) -> dict[str, Any]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    headings = [line.lstrip("#").strip() for line in lines if line.startswith("#")]
    words = text.split()
    summary = {
        "char_count": len(text),
        "word_count": len(words),
        "line_count": len(lines),
        "headings": headings[:25],
        "excerpt": text[:1500],
    }
    return {
        **summary,
        "output": json.dumps(summary, indent=2, ensure_ascii=False),
    }


def _assert_safe_public_url(url: str) -> None:
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("Only public HTTPS URLs are permitted.")
    if parsed.username or parsed.password:
        raise ValueError("URLs with embedded credentials are not allowed.")
    host = parsed.hostname.lower()
    if host in {"localhost", "127.0.0.1", "::1"} or host.endswith(".local"):
        raise ValueError("Private/local hosts are not allowed.")
    try:
        infos = socket.getaddrinfo(host, None)
        for info in infos:
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
                raise ValueError("Target resolves to a non-public IP address.")
    except socket.gaierror as exc:
        raise ValueError("Could not resolve target hostname.") from exc


async def run_http_fetch(url: str) -> dict[str, Any]:
    cleaned = url.strip()
    if settings.provider_mode == "mock":
        return {
            "is_mock": True,
            "url": cleaned,
            "status_code": 200,
            "output": (
                f"[mock tool · http_fetch] Simulated fetch for {cleaned}. "
                "Set PROVIDER_MODE=live for real HTTPS retrieval."
            ),
        }
    _assert_safe_public_url(cleaned)
    async with httpx.AsyncClient(timeout=5.0, follow_redirects=False) as client:
        resp = await client.get(cleaned, headers={"User-Agent": "AIMohalla-WorkflowTool/1.0"})
        resp.raise_for_status()
        body = resp.text[:50_000]
        return {
            "is_mock": False,
            "url": cleaned,
            "status_code": resp.status_code,
            "output": body,
        }


async def execute_tool(tool_name: str, tool_input: str) -> dict[str, Any]:
    if tool_name == "calculator":
        return run_calculator(tool_input)
    if tool_name == "json_validator":
        return run_json_validator(tool_input)
    if tool_name == "document_parser":
        return run_document_parser(tool_input)
    if tool_name == "http_fetch":
        return await run_http_fetch(tool_input)
    raise ValueError(f"Unsupported tool: {tool_name}")
