"""Executable system workflow templates catalog, separated from user workflows."""
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.persistence.models import (
    WorkflowEdgeRow,
    WorkflowNodeRow,
    WorkflowTemplateRow,
    WorkflowVersionRow,
)
from app.workflows.schemas import WorkflowGraph


def _agent(
    node_key: str,
    name: str,
    role: str,
    model_registry_id: str,
    provider_key: str,
    model_id: str,
    x: int,
    y: int,
    system_instructions: str,
    prompt_template: str,
    *,
    temperature: float = 0.3,
    output_format: str = "text",
) -> dict:
    return {
        "node_key": node_key,
        "node_type": "ai_agent",
        "name": name,
        "position": {"x": x, "y": y},
        "config": {
            "role": role,
            "model_registry_id": model_registry_id,
            "provider_key": provider_key,
            "model_id": model_id,
            "temperature": temperature,
            "max_output_tokens": 2048,
            "timeout_seconds": 60,
            "max_retries": 1,
            "output_format": output_format,
            "system_instructions": system_instructions,
            "prompt_template": prompt_template,
        },
        "input_mapping": {},
        "output_mapping": {},
    }


def ai_research_graph() -> dict:
    return {
        "nodes": [
            {
                "node_key": "input",
                "node_type": "input",
                "name": "Research Topic",
                "position": {"x": 40, "y": 150},
                "config": {
                    "default_prompt": "Research the competitive landscape and technical differentiators for vertical AI developer platforms.",
                    "variables": ["prompt"],
                },
                "input_mapping": {},
                "output_mapping": {},
            },
            _agent(
                "researcher",
                "Researcher",
                "Researcher",
                "gemini-2.5-pro",
                "gemini",
                "gemini-2.5-pro",
                320,
                150,
                "You are an exhaustive domain researcher. Gather landscape trends, competitor comparisons, key evidence, and open questions.",
                "Topic:\n{{input.prompt}}\n\nProduce structured initial research findings.",
            ),
            _agent(
                "fact_checker",
                "Fact Checker",
                "Critic",
                "anthropic-claude-sonnet",
                "anthropic",
                "claude-3-5-sonnet-latest",
                620,
                150,
                "You are a rigorous fact checker and methodological critic. Identify unverified claims, missing perspectives, and edge cases.",
                "Original topic:\n{{input.prompt}}\n\nInitial research:\n{{researcher.output}}\n\nAudit assumptions and surface gaps.",
                temperature=0.1,
            ),
            _agent(
                "synthesizer",
                "Synthesizer",
                "Content Writer",
                "openai-gpt-4o",
                "openai_compatible",
                "gpt-4o",
                920,
                150,
                "Synthesize verified findings and critique into a crisp executive research brief with clear recommendations.",
                "Topic:\n{{input.prompt}}\n\nResearch:\n{{researcher.output}}\n\nFact Check:\n{{fact_checker.output}}\n\nWrite the final synthesis.",
            ),
            {
                "node_key": "output",
                "node_type": "output",
                "name": "Research Brief",
                "position": {"x": 1210, "y": 150},
                "config": {"output_template": "{{synthesizer.output}}"},
                "input_mapping": {},
                "output_mapping": {},
            },
        ],
        "edges": [
            {"edge_key": "e1", "source_node_key": "input", "target_node_key": "researcher"},
            {"edge_key": "e2", "source_node_key": "researcher", "target_node_key": "fact_checker"},
            {"edge_key": "e3", "source_node_key": "fact_checker", "target_node_key": "synthesizer"},
            {"edge_key": "e4", "source_node_key": "synthesizer", "target_node_key": "output"},
        ],
    }


def software_development_graph() -> dict:
    return {
        "nodes": [
            {
                "node_key": "input",
                "node_type": "input",
                "name": "Feature Brief",
                "position": {"x": 40, "y": 150},
                "config": {
                    "default_prompt": "Design and implement a webhook delivery service with exponential backoff and dead-letter tracking.",
                    "variables": ["prompt"],
                },
                "input_mapping": {},
                "output_mapping": {},
            },
            _agent(
                "requirements",
                "Requirements Analyst",
                "Planner",
                "gemini-2.5-pro",
                "gemini",
                "gemini-2.5-pro",
                310,
                150,
                "Extract functional requirements, non-functional SLAs, failure modes, and acceptance criteria.",
                "Feature request:\n{{input.prompt}}\n\nProduce clear engineering requirements.",
            ),
            _agent(
                "architect",
                "Architect",
                "Architect",
                "anthropic-claude-sonnet",
                "anthropic",
                "claude-3-5-sonnet-latest",
                590,
                150,
                "Design clean module boundaries, database tables, and API contracts from the requirements.",
                "Requirements:\n{{requirements.output}}\n\nProduce the system architecture.",
                temperature=0.2,
            ),
            _agent(
                "developer",
                "Developer",
                "Developer",
                "openai-gpt-4o",
                "openai_compatible",
                "gpt-4o",
                870,
                150,
                "Produce modular implementation code and integration guidance matching the architecture.",
                "Architecture:\n{{architect.output}}\n\nImplement the core modules cleanly.",
                temperature=0.2,
            ),
            _agent(
                "reviewer",
                "Code Reviewer",
                "Code Reviewer",
                "anthropic-claude-sonnet",
                "anthropic",
                "claude-3-5-sonnet-latest",
                1150,
                150,
                "Review the implementation for concurrency hazards, security issues, and missing tests.",
                "Architecture:\n{{architect.output}}\n\nImplementation:\n{{developer.output}}\n\nProvide review sign-off.",
                temperature=0.1,
            ),
            {
                "node_key": "output",
                "node_type": "output",
                "name": "Final Package",
                "position": {"x": 1430, "y": 150},
                "config": {
                    "output_template": "# Software Delivery Package\n\n## Architecture\n{{architect.output}}\n\n## Implementation\n{{developer.output}}\n\n## Code Review\n{{reviewer.output}}"
                },
                "input_mapping": {},
                "output_mapping": {},
            },
        ],
        "edges": [
            {"edge_key": "e1", "source_node_key": "input", "target_node_key": "requirements"},
            {"edge_key": "e2", "source_node_key": "requirements", "target_node_key": "architect"},
            {"edge_key": "e3", "source_node_key": "architect", "target_node_key": "developer"},
            {"edge_key": "e4", "source_node_key": "developer", "target_node_key": "reviewer"},
            {"edge_key": "e5", "source_node_key": "reviewer", "target_node_key": "output"},
        ],
    }


def code_review_graph() -> dict:
    return {
        "nodes": [
            {
                "node_key": "input",
                "node_type": "input",
                "name": "Code Input",
                "position": {"x": 40, "y": 150},
                "config": {
                    "default_prompt": "def transfer(src, dst, amount):\n    src.balance -= amount\n    dst.balance += amount\n    return True",
                    "variables": ["prompt"],
                },
                "input_mapping": {},
                "output_mapping": {},
            },
            _agent(
                "analyzer",
                "Logic Analyzer",
                "Code Reviewer",
                "openai-gpt-4o",
                "openai_compatible",
                "gpt-4o",
                320,
                150,
                "Inspect control flow, edge cases, types, and complexity in the submitted code.",
                "Code under review:\n{{input.prompt}}\n\nIdentify correctness bugs and edge cases.",
                temperature=0.1,
            ),
            _agent(
                "security",
                "Security Reviewer",
                "Critic",
                "anthropic-claude-sonnet",
                "anthropic",
                "claude-3-5-sonnet-latest",
                620,
                150,
                "Audit the code for injection, auth bypass, race conditions, and resource exhaustion.",
                "Code:\n{{input.prompt}}\n\nLogic findings:\n{{analyzer.output}}\n\nPerform security audit.",
                temperature=0.1,
            ),
            _agent(
                "improvements",
                "Improvement Advisor",
                "Developer",
                "openai-gpt-4o",
                "openai_compatible",
                "gpt-4o",
                920,
                150,
                "Provide concrete refactored code and actionable fix recommendations.",
                "Code:\n{{input.prompt}}\n\nLogic:\n{{analyzer.output}}\n\nSecurity:\n{{security.output}}\n\nProvide refactored patch.",
                temperature=0.2,
            ),
            {
                "node_key": "output",
                "node_type": "output",
                "name": "Review Report",
                "position": {"x": 1220, "y": 150},
                "config": {
                    "output_template": "# Code Review Report\n\n## Logic Analysis\n{{analyzer.output}}\n\n## Security Audit\n{{security.output}}\n\n## Recommended Fixes\n{{improvements.output}}"
                },
                "input_mapping": {},
                "output_mapping": {},
            },
        ],
        "edges": [
            {"edge_key": "e1", "source_node_key": "input", "target_node_key": "analyzer"},
            {"edge_key": "e2", "source_node_key": "analyzer", "target_node_key": "security"},
            {"edge_key": "e3", "source_node_key": "security", "target_node_key": "improvements"},
            {"edge_key": "e4", "source_node_key": "improvements", "target_node_key": "output"},
        ],
    }


def content_creation_graph() -> dict:
    return {
        "nodes": [
            {
                "node_key": "input",
                "node_type": "input",
                "name": "Content Brief",
                "position": {"x": 40, "y": 150},
                "config": {
                    "default_prompt": "Write an engineering blog post explaining why multi-agent orchestration beats single-model prompting for complex tasks.",
                    "variables": ["prompt"],
                },
                "input_mapping": {},
                "output_mapping": {},
            },
            _agent(
                "researcher",
                "Topic Researcher",
                "Researcher",
                "gemini-2.5-flash",
                "gemini",
                "gemini-2.5-flash",
                310,
                150,
                "Gather core themes, concrete examples, and reader takeaways for the content brief.",
                "Brief:\n{{input.prompt}}\n\nCollect key talking points.",
            ),
            _agent(
                "outliner",
                "Outliner",
                "Planner",
                "openai-gpt-4o-mini",
                "openai_compatible",
                "gpt-4o-mini",
                590,
                150,
                "Create a structured section-by-section outline with clear narrative progression.",
                "Brief:\n{{input.prompt}}\n\nPoints:\n{{researcher.output}}\n\nDraft outline.",
            ),
            _agent(
                "writer",
                "Writer",
                "Content Writer",
                "anthropic-claude-sonnet",
                "anthropic",
                "claude-3-5-sonnet-latest",
                870,
                150,
                "Write engaging, clear, authoritative prose following the outline.",
                "Outline:\n{{outliner.output}}\n\nResearch:\n{{researcher.output}}\n\nWrite full draft.",
                temperature=0.5,
            ),
            _agent(
                "editor",
                "Editor",
                "Critic",
                "openai-gpt-4o",
                "openai_compatible",
                "gpt-4o",
                1150,
                150,
                "Tighten clarity, fix flow, and produce the publication-ready final draft.",
                "Draft:\n{{writer.output}}\n\nPolish into final publishable content.",
                temperature=0.2,
            ),
            {
                "node_key": "output",
                "node_type": "output",
                "name": "Final Content",
                "position": {"x": 1430, "y": 150},
                "config": {"output_template": "{{editor.output}}"},
                "input_mapping": {},
                "output_mapping": {},
            },
        ],
        "edges": [
            {"edge_key": "e1", "source_node_key": "input", "target_node_key": "researcher"},
            {"edge_key": "e2", "source_node_key": "researcher", "target_node_key": "outliner"},
            {"edge_key": "e3", "source_node_key": "outliner", "target_node_key": "writer"},
            {"edge_key": "e4", "source_node_key": "writer", "target_node_key": "editor"},
            {"edge_key": "e5", "source_node_key": "editor", "target_node_key": "output"},
        ],
    }


def document_analysis_graph() -> dict:
    return {
        "nodes": [
            {
                "node_key": "input",
                "node_type": "input",
                "name": "Document Input",
                "position": {"x": 40, "y": 150},
                "config": {
                    "default_prompt": "# Q4 Platform Review\nLatency dropped 32% after caching. Billing disputes fell to 0.2%. Action item: add multi-region failover.",
                    "variables": ["prompt"],
                },
                "input_mapping": {},
                "output_mapping": {},
            },
            {
                "node_key": "extractor",
                "node_type": "tool",
                "name": "Structure Extractor",
                "position": {"x": 320, "y": 150},
                "config": {"tool_name": "document_parser", "tool_input": "{{input.prompt}}"},
                "input_mapping": {},
                "output_mapping": {},
            },
            _agent(
                "analyst",
                "Document Analyst",
                "Data Analyst",
                "gemini-2.5-pro",
                "gemini",
                "gemini-2.5-pro",
                620,
                150,
                "Analyze extracted document structure, key claims, risks, and action items.",
                "Document stats:\n{{extractor.output}}\n\nFull text:\n{{input.prompt}}\n\nProvide deep analysis.",
            ),
            _agent(
                "summarizer",
                "Executive Summarizer",
                "Summarizer",
                "openai-gpt-4o-mini",
                "openai_compatible",
                "gpt-4o-mini",
                920,
                150,
                "Condense the analysis into executive takeaways and prioritized next steps.",
                "Analysis:\n{{analyst.output}}\n\nProduce executive summary.",
            ),
            {
                "node_key": "output",
                "node_type": "output",
                "name": "Document Brief",
                "position": {"x": 1220, "y": 150},
                "config": {"output_template": "{{summarizer.output}}"},
                "input_mapping": {},
                "output_mapping": {},
            },
        ],
        "edges": [
            {"edge_key": "e1", "source_node_key": "input", "target_node_key": "extractor"},
            {"edge_key": "e2", "source_node_key": "extractor", "target_node_key": "analyst"},
            {"edge_key": "e3", "source_node_key": "analyst", "target_node_key": "summarizer"},
            {"edge_key": "e4", "source_node_key": "summarizer", "target_node_key": "output"},
        ],
    }


def data_analysis_graph() -> dict:
    return {
        "nodes": [
            {
                "node_key": "input",
                "node_type": "input",
                "name": "Data Input",
                "position": {"x": 40, "y": 150},
                "config": {
                    "default_prompt": "month,signups,paid_conversions,churn_pct\nJan,1200,72,3.4\nFeb,1480,96,2.9\nMar,1950,148,2.1",
                    "variables": ["prompt"],
                },
                "input_mapping": {},
                "output_mapping": {},
            },
            {
                "node_key": "inspector",
                "node_type": "tool",
                "name": "Data Inspector",
                "position": {"x": 320, "y": 150},
                "config": {"tool_name": "document_parser", "tool_input": "{{input.prompt}}"},
                "input_mapping": {},
                "output_mapping": {},
            },
            _agent(
                "analyst",
                "Quantitative Analyst",
                "Data Analyst",
                "gemini-2.5-pro",
                "gemini",
                "gemini-2.5-pro",
                620,
                150,
                "Examine metrics, trends, conversion rates, anomalies, and data quality observations.",
                "Dataset:\n{{input.prompt}}\n\nInspection summary:\n{{inspector.output}}\n\nAnalyze trends and metrics.",
            ),
            _agent(
                "insights",
                "Insight Synthesizer",
                "Summarizer",
                "openai-gpt-4o",
                "openai_compatible",
                "gpt-4o",
                920,
                150,
                "Turn quantitative findings into clear strategic insights and actionable recommendations.",
                "Analysis:\n{{analyst.output}}\n\nProduce the structured executive report.",
            ),
            {
                "node_key": "output",
                "node_type": "output",
                "name": "Analytics Report",
                "position": {"x": 1220, "y": 150},
                "config": {"output_template": "{{insights.output}}"},
                "input_mapping": {},
                "output_mapping": {},
            },
        ],
        "edges": [
            {"edge_key": "e1", "source_node_key": "input", "target_node_key": "inspector"},
            {"edge_key": "e2", "source_node_key": "inspector", "target_node_key": "analyst"},
            {"edge_key": "e3", "source_node_key": "analyst", "target_node_key": "insights"},
            {"edge_key": "e4", "source_node_key": "insights", "target_node_key": "output"},
        ],
    }


def marriage_portal_graph() -> dict:
    return {
        "nodes": [
            {
                "node_key": "input",
                "node_type": "input",
                "name": "Portal Brief",
                "position": {"x": 40, "y": 190},
                "config": {
                    "default_prompt": (
                        "Build a marriage portal with verified user profiles, partner preference matching, "
                        "privacy-preserving messaging, and admin moderation."
                    ),
                    "variables": ["prompt"],
                },
                "input_mapping": {},
                "output_mapping": {},
            },
            _agent(
                "researcher",
                "Researcher",
                "Researcher",
                "gemini-2.5-pro",
                "gemini",
                "gemini-2.5-pro",
                320,
                80,
                "You are a senior product researcher. Analyze domain requirements, user expectations, trust & safety concerns, and competitive differentiators.",
                "Product brief:\n{{input.prompt}}\n\nDeliver structured product & domain research.",
            ),
            _agent(
                "architect",
                "Architect",
                "Architect",
                "anthropic-claude-sonnet",
                "anthropic",
                "claude-3-5-sonnet-latest",
                620,
                80,
                "You are a Principal Systems Architect. Convert product research into a concrete technical specification: PostgreSQL schema, API contracts, frontend modules, and security boundaries.",
                "Original brief:\n{{input.prompt}}\n\nResearch findings:\n{{researcher.output}}\n\nProduce the complete technical architecture.",
                temperature=0.2,
            ),
            _agent(
                "developer",
                "Developer",
                "Developer",
                "openai-gpt-4o",
                "openai_compatible",
                "gpt-4o",
                620,
                320,
                "You are a Senior Full-Stack Developer. Produce a concrete implementation plan and module/code artifacts from the architecture. If Reviewer feedback is present, address every issue explicitly.",
                "Technical architecture:\n{{architect.output}}\n\nPrior reviewer feedback (if any):\n{{reviewer.output}}\n\nDeliver the implementation plan and starter module specifications.",
                temperature=0.2,
            ),
            _agent(
                "reviewer",
                "Reviewer",
                "Reviewer",
                "anthropic-claude-sonnet",
                "anthropic",
                "claude-3-5-sonnet-latest",
                920,
                190,
                'You are a strict Security & Code Reviewer. Evaluate the developer output against the architecture. Return JSON with keys: status ("approved" or "rejected"), issues (list), and feedback (string).',
                "Architecture:\n{{architect.output}}\n\nDeveloper implementation:\n{{developer.output}}\n\nReturn your structured JSON review.",
                temperature=0.1,
                output_format="json",
            ),
            {
                "node_key": "conditional",
                "node_type": "conditional",
                "name": "Approval Gate",
                "position": {"x": 1220, "y": 190},
                "config": {
                    "field": "reviewer.status",
                    "operator": "equals",
                    "value": "approved",
                    "max_iterations": 2,
                    "on_max_iterations": "fail",
                },
                "input_mapping": {},
                "output_mapping": {},
            },
            {
                "node_key": "output",
                "node_type": "output",
                "name": "Final Deliverable",
                "position": {"x": 1520, "y": 190},
                "config": {
                    "output_template": (
                        "# Marriage Portal Implementation Package\n\n"
                        "## 1. Research Findings\n{{researcher.output}}\n\n"
                        "## 2. Technical Architecture\n{{architect.output}}\n\n"
                        "## 3. Implementation Plan & Modules\n{{developer.output}}\n\n"
                        "## 4. Final Review Sign-Off\n{{reviewer.output}}"
                    )
                },
                "input_mapping": {},
                "output_mapping": {},
            },
        ],
        "edges": [
            {"edge_key": "e-in-res", "source_node_key": "input", "target_node_key": "researcher"},
            {"edge_key": "e-res-arch", "source_node_key": "researcher", "target_node_key": "architect"},
            {"edge_key": "e-arch-dev", "source_node_key": "architect", "target_node_key": "developer"},
            {"edge_key": "e-dev-rev", "source_node_key": "developer", "target_node_key": "reviewer"},
            {"edge_key": "e-rev-cond", "source_node_key": "reviewer", "target_node_key": "conditional"},
            {
                "edge_key": "e-cond-out",
                "source_node_key": "conditional",
                "target_node_key": "output",
                "source_handle": "true",
                "label": "approved",
            },
            {
                "edge_key": "e-cond-dev",
                "source_node_key": "conditional",
                "target_node_key": "developer",
                "source_handle": "false",
                "label": "rejected (revise)",
            },
        ],
        "settings": {"demo": True},
    }


SYSTEM_TEMPLATE_DEFINITIONS: tuple[dict, ...] = (
    {
        "slug": "ai-research",
        "name": "AI Research Pipeline",
        "category": "Research",
        "description": "Multi-stage research pipeline: discovery, critical fact-checking, and executive synthesis.",
        "use_case": "Investigate markets, technical domains, or startup competitors with cross-model verification.",
        "complexity": "medium",
        "expected_output": "Verified executive research brief with findings, limitations, and recommendations.",
        "graph_fn": ai_research_graph,
    },
    {
        "slug": "software-development",
        "name": "Software Development Pipeline",
        "category": "Engineering",
        "description": "Full SDLC orchestration from product requirements through architecture, coding, and peer review.",
        "use_case": "Turn feature requirements into technical architecture, module implementations, and review notes.",
        "complexity": "high",
        "expected_output": "Requirements breakdown, architecture spec, implementation code, and code review summary.",
        "graph_fn": software_development_graph,
    },
    {
        "slug": "code-review",
        "name": "Code Review Pipeline",
        "category": "Code Quality",
        "description": "Multi-lens code review combining logic verification, security audit, and refactoring guidance.",
        "use_case": "Audit snippets, diffs, or functions for correctness bugs, security risks, and cleaner rewrites.",
        "complexity": "medium",
        "expected_output": "Structured review report with logic bugs, security vulnerabilities, and refactored patch.",
        "graph_fn": code_review_graph,
    },
    {
        "slug": "content-creation",
        "name": "Content Creation Pipeline",
        "category": "Content",
        "description": "Editorial workflow moving from topic research and outlining to long-form drafting and editing.",
        "use_case": "Produce structured blog posts, technical essays, or launch announcements with consistent voice.",
        "complexity": "low",
        "expected_output": "Polished, publication-ready article or technical post.",
        "graph_fn": content_creation_graph,
    },
    {
        "slug": "document-analysis",
        "name": "Document Analysis Pipeline",
        "category": "Documents",
        "description": "Deterministic structural parsing paired with deep analytical reasoning and executive summarization.",
        "use_case": "Extract headings, metrics, risks, and action items from reports, memos, or specifications.",
        "complexity": "medium",
        "expected_output": "Executive summary highlighting key findings, risks, and prioritized next steps.",
        "graph_fn": document_analysis_graph,
    },
    {
        "slug": "data-analysis",
        "name": "Data Analysis Pipeline",
        "category": "Data",
        "description": "Inspect structured CSV/JSON data shapes, compute quantitative trends, and synthesize strategic insights.",
        "use_case": "Analyze product funnels, financial CSVs, or operational metrics into clear executive reports.",
        "complexity": "medium",
        "expected_output": "Quantitative trend breakdown and strategic recommendations report.",
        "graph_fn": data_analysis_graph,
    },
    {
        "slug": "marriage-portal",
        "name": "Marriage Portal Development Pipeline",
        "category": "Product Blueprint",
        "description": (
            "End-to-end multi-agent pipeline with iterative feedback loop: Input -> Researcher -> Architect "
            "-> Developer -> Reviewer -> Conditional Gate -> Output."
        ),
        "use_case": "Demonstrate cross-model collaboration with automated security review rejection and revision loops.",
        "complexity": "high",
        "expected_output": "Complete implementation package approved through iterative Developer-Reviewer feedback.",
        "graph_fn": marriage_portal_graph,
    },
)


def _derive_metadata_from_graph(graph: dict) -> tuple[list[dict], list[dict]]:
    required_inputs = []
    recommended_models = []
    for node in graph.get("nodes", []):
        if node.get("node_type") == "input":
            cfg = node.get("config") or {}
            required_inputs.append(
                {
                    "name": "prompt",
                    "type": "string",
                    "description": f"Input for {node.get('name', 'Workflow')}",
                    "default_value": cfg.get("default_prompt", ""),
                }
            )
        elif node.get("node_type") == "ai_agent":
            cfg = node.get("config") or {}
            recommended_models.append(
                {
                    "node_name": node.get("name"),
                    "role": cfg.get("role", "Agent"),
                    "model_registry_id": cfg.get("model_registry_id", ""),
                    "provider_key": cfg.get("provider_key", ""),
                    "model_id": cfg.get("model_id", ""),
                }
            )
    return required_inputs, recommended_models


def persist_graph_version(
    db: Session, workflow_id: str, version_number: int, graph_dict: dict
) -> WorkflowVersionRow:
    graph = WorkflowGraph.model_validate(graph_dict)
    version = WorkflowVersionRow(
        id=str(uuid4()),
        workflow_id=workflow_id,
        version_number=version_number,
        graph_json=graph.model_dump(mode="json"),
    )
    db.add(version)
    db.flush()

    for node in graph.nodes:
        db.add(
            WorkflowNodeRow(
                id=str(uuid4()),
                version_id=version.id,
                node_key=node.node_key,
                node_type=node.node_type.value,
                name=node.name,
                config=node.config,
                input_mapping=node.input_mapping,
                output_mapping=node.output_mapping,
                position=node.position.model_dump(),
            )
        )
    for edge in graph.edges:
        db.add(
            WorkflowEdgeRow(
                id=str(uuid4()),
                version_id=version.id,
                edge_key=edge.edge_key,
                source_node_key=edge.source_node_key,
                target_node_key=edge.target_node_key,
                source_handle=edge.source_handle,
                target_handle=edge.target_handle,
                condition=edge.condition,
                label=edge.label,
            )
        )
    return version


def seed_workflow_templates(db: Session) -> list[WorkflowTemplateRow]:
    """Idempotently ensure all 7 executable system templates exist in workflow_templates."""
    existing_slugs = set(
        db.scalars(select(WorkflowTemplateRow.slug)).all()
    )
    now = datetime.now(timezone.utc)
    changed = False
    for spec in SYSTEM_TEMPLATE_DEFINITIONS:
        if spec["slug"] in existing_slugs:
            continue
        graph_dict = spec["graph_fn"]()
        req_inputs, rec_models = _derive_metadata_from_graph(graph_dict)
        db.add(
            WorkflowTemplateRow(
                id=str(uuid4()),
                slug=spec["slug"],
                owner_user_id=None,
                name=spec["name"],
                description=spec["description"],
                category=spec["category"],
                use_case=spec["use_case"],
                complexity=spec["complexity"],
                version=1,
                visibility="system",
                required_inputs=req_inputs,
                recommended_models=rec_models,
                expected_output=spec["expected_output"],
                graph_json=graph_dict,
                is_active=True,
                created_at=now,
                updated_at=now,
            )
        )
        changed = True
    if changed:
        db.commit()

    return list(
        db.scalars(
            select(WorkflowTemplateRow)
            .where(WorkflowTemplateRow.is_active == True)  # noqa: E712
            .order_by(WorkflowTemplateRow.created_at.asc(), WorkflowTemplateRow.name.asc())
        ).all()
    )
