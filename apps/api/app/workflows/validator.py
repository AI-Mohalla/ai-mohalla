"""Workflow graph validation, reachability, loop safety, and cost estimation."""
from collections import defaultdict, deque

from app.config import settings
from app.domain.models import ModelSpec
from app.workflows.expressions import SUPPORTED_OPERATORS, extract_template_references
from app.workflows.schemas import (
    ValidationIssue,
    WorkflowGraph,
    WorkflowNodeSpec,
    WorkflowNodeType,
    WorkflowValidationResult,
)


def estimate_workflow_credits(
    graph: WorkflowGraph, models_by_id: dict[str, ModelSpec] | None = None
) -> tuple[int, int, int]:
    """Estimate credit range based on AI Agent nodes and bounded feedback loops."""
    models_by_id = models_by_id or {}
    base = 0
    for node in graph.nodes:
        if node.node_type != WorkflowNodeType.AI_AGENT:
            continue
        model_ref = str(node.config.get("model_registry_id") or "")
        spec = models_by_id.get(model_ref)
        if spec:
            base += max(1, spec.cost_tier)
        else:
            base += 2

    max_loop = 1
    for node in graph.nodes:
        if node.node_type in {WorkflowNodeType.CONDITIONAL, WorkflowNodeType.ROUTER}:
            raw = node.config.get("max_iterations", 1)
            if isinstance(raw, int) and raw > 1:
                max_loop = max(max_loop, min(raw, settings.workflow_max_iterations))

    min_est = base
    max_est = base * max_loop
    expected = base if max_loop == 1 else max(base, (min_est + max_est) // 2)
    return expected, min_est, max_est


def validate_workflow_graph(
    graph: WorkflowGraph, models_by_id: dict[str, ModelSpec] | None = None
) -> WorkflowValidationResult:
    issues: list[ValidationIssue] = []

    if not graph.nodes:
        issues.append(ValidationIssue(message="Workflow must contain at least one node."))
        return WorkflowValidationResult(valid=False, issues=issues)

    nodes_by_key: dict[str, WorkflowNodeSpec] = {}
    for node in graph.nodes:
        if node.node_key in nodes_by_key:
            issues.append(
                ValidationIssue(node_key=node.node_key, message=f"Duplicate node key '{node.node_key}'.")
            )
        nodes_by_key[node.node_key] = node

    edge_keys: set[str] = set()
    outgoing: dict[str, list[str]] = defaultdict(list)
    incoming: dict[str, list[str]] = defaultdict(list)

    for edge in graph.edges:
        if edge.edge_key in edge_keys:
            issues.append(ValidationIssue(message=f"Duplicate edge key '{edge.edge_key}'."))
        edge_keys.add(edge.edge_key)

        if edge.source_node_key not in nodes_by_key:
            issues.append(
                ValidationIssue(message=f"Edge '{edge.edge_key}' references unknown source '{edge.source_node_key}'.")
            )
            continue
        if edge.target_node_key not in nodes_by_key:
            issues.append(
                ValidationIssue(message=f"Edge '{edge.edge_key}' references unknown target '{edge.target_node_key}'.")
            )
            continue
        if edge.source_node_key == edge.target_node_key:
            issues.append(
                ValidationIssue(
                    node_key=edge.source_node_key,
                    message=f"Node '{edge.source_node_key}' cannot connect directly to itself.",
                )
            )
            continue

        outgoing[edge.source_node_key].append(edge.target_node_key)
        incoming[edge.target_node_key].append(edge.source_node_key)

    inputs = [n for n in graph.nodes if n.node_type == WorkflowNodeType.INPUT]
    outputs = [n for n in graph.nodes if n.node_type == WorkflowNodeType.OUTPUT]

    if not inputs:
        issues.append(ValidationIssue(message="Workflow requires at least one Input node."))
    if len(inputs) > 1:
        issues.append(ValidationIssue(message="Workflow currently supports a single Input entry node."))
    if not outputs:
        issues.append(ValidationIssue(message="Workflow requires at least one Output node."))

    # Reachability from Input nodes
    if inputs:
        visited: set[str] = set()
        queue = deque([n.node_key for n in inputs])
        while queue:
            curr = queue.popleft()
            if curr in visited:
                continue
            visited.add(curr)
            for nxt in outgoing.get(curr, []):
                if nxt not in visited:
                    queue.append(nxt)
        for node in graph.nodes:
            if node.node_key not in visited:
                issues.append(
                    ValidationIssue(
                        node_key=node.node_key,
                        message=f"Node '{node.name}' ({node.node_key}) is unreachable from Input.",
                    )
                )

    # Node-specific configuration validation & variable reference validation
    for node in graph.nodes:
        cfg = node.config
        if node.node_type == WorkflowNodeType.AI_AGENT:
            if not str(cfg.get("role") or "").strip():
                issues.append(
                    ValidationIssue(node_key=node.node_key, message=f"AI Agent '{node.name}' requires a role.")
                )
            temp = cfg.get("temperature", 0.3)
            if not isinstance(temp, (int, float)) or not (0.0 <= float(temp) <= 2.0):
                issues.append(
                    ValidationIssue(node_key=node.node_key, message=f"AI Agent '{node.name}' temperature must be 0.0–2.0.")
                )
            max_tok = cfg.get("max_output_tokens", 2048)
            if not isinstance(max_tok, int) or not (1 <= max_tok <= 8192):
                issues.append(
                    ValidationIssue(node_key=node.node_key, message=f"AI Agent '{node.name}' max_output_tokens must be 1–8192.")
                )
            retries = cfg.get("max_retries", 1)
            if not isinstance(retries, int) or not (0 <= retries <= 3):
                issues.append(
                    ValidationIssue(node_key=node.node_key, message=f"AI Agent '{node.name}' max_retries must be 0–3.")
                )
            for text_field in ("system_instructions", "prompt_template"):
                for ref in extract_template_references(str(cfg.get(text_field) or "")):
                    root = ref.split(".")[0]
                    if root != "input" and root not in nodes_by_key:
                        issues.append(
                            ValidationIssue(
                                node_key=node.node_key,
                                message=f"AI Agent '{node.name}' references unknown node '{{{{{ref}}}}}'.",
                            )
                        )

        elif node.node_type == WorkflowNodeType.CONDITIONAL:
            op = str(cfg.get("operator") or "equals")
            if op not in SUPPORTED_OPERATORS:
                issues.append(
                    ValidationIssue(
                        node_key=node.node_key,
                        message=f"Conditional '{node.name}' has unsupported operator '{op}'.",
                    )
                )
            max_iter = cfg.get("max_iterations", 2)
            if not isinstance(max_iter, int) or not (1 <= max_iter <= settings.workflow_max_iterations):
                issues.append(
                    ValidationIssue(
                        node_key=node.node_key,
                        message=f"Conditional '{node.name}' max_iterations must be 1–{settings.workflow_max_iterations}.",
                    )
                )

        elif node.node_type == WorkflowNodeType.ROUTER:
            routes = cfg.get("routes") or []
            if not isinstance(routes, list) or not routes:
                issues.append(
                    ValidationIssue(
                        node_key=node.node_key,
                        message=f"Router '{node.name}' must define at least one route rule.",
                    )
                )

        elif node.node_type == WorkflowNodeType.TOOL:
            tool_name = str(cfg.get("tool_name") or "")
            if tool_name not in {"calculator", "json_validator", "document_parser", "http_fetch"}:
                issues.append(
                    ValidationIssue(
                        node_key=node.node_key,
                        message=f"Tool '{node.name}' uses unsupported tool '{tool_name}'.",
                    )
                )

    # Cycle detection: cycles are valid ONLY if guarded by a Conditional/Router node with bounded iterations.
    if inputs:
        color: dict[str, int] = {k: 0 for k in nodes_by_key}
        stack: list[str] = []

        def dfs(curr: str) -> None:
            color[curr] = 1
            stack.append(curr)
            for nxt in outgoing.get(curr, []):
                if color[nxt] == 1:
                    cycle_nodes = stack[stack.index(nxt) :]
                    has_guard = any(
                        nodes_by_key[k].node_type in {WorkflowNodeType.CONDITIONAL, WorkflowNodeType.ROUTER}
                        for k in cycle_nodes
                    )
                    if not has_guard:
                        issues.append(
                            ValidationIssue(
                                node_key=curr,
                                message=(
                                    f"Unguarded cycle detected ({' -> '.join(cycle_nodes + [nxt])}). "
                                    "Feedback loops must pass through a Conditional or Router node."
                                ),
                            )
                        )
                elif color[nxt] == 0:
                    dfs(nxt)
            stack.pop()
            color[curr] = 2

        for inp in inputs:
            if color[inp.node_key] == 0:
                dfs(inp.node_key)

    exp, min_c, max_c = estimate_workflow_credits(graph, models_by_id)
    has_errors = any(i.level == "error" for i in issues)
    return WorkflowValidationResult(
        valid=not has_errors,
        issues=issues,
        estimated_credits=exp,
        estimated_min_credits=min_c,
        estimated_max_credits=max_c,
    )
