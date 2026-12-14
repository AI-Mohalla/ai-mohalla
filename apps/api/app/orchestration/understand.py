"""Structured task classification and complexity assessment."""
import re

from app.domain.models import ComplexityLevel, TaskType, TaskUnderstanding

# Weighted lexical + structural signals per task category.
_INTENT_VERBS: dict[TaskType, tuple[str, ...]] = {
    TaskType.SUMMARIZE: ("summarize", "summarise", "condense", "tl;dr", "tldr", "sum up", "recap"),
    TaskType.EXPLAIN: ("explain", "clarify", "teach", "describe how", "what is", "what are", "why does", "how does", "how do"),
    TaskType.RESEARCH: ("research", "investigate", "survey", "find competitors", "market analysis", "benchmark", "compare alternatives"),
    TaskType.ARCHITECTURE: ("architect", "design system", "design a system", "system design"),
    TaskType.CODE: ("implement", "code", "debug", "refactor", "fix bug", "write a function", "script", "unit test"),
    TaskType.ANALYSIS: ("analyze", "analyse", "audit", "evaluate", "assess", "diagnose", "root cause"),
    TaskType.WRITING: ("write", "draft", "compose", "rewrite", "copywrite"),
}

_DOMAIN_SIGNALS: dict[TaskType, tuple[tuple[str, float], ...]] = {
    TaskType.RESEARCH: (
        ("competitor", 2.0),
        ("market", 1.5),
        ("sources", 1.5),
        ("landscape", 1.5),
        ("compare", 1.2),
        ("trends", 1.2),
        ("user expectations", 1.5),
        ("requirements", 1.2),
    ),
    TaskType.ARCHITECTURE: (
        ("architecture", 2.4),
        ("implementation plan", 2.2),
        ("technical specification", 2.2),
        ("database", 1.6),
        ("schema", 1.6),
        ("microservice", 1.8),
        ("api design", 1.8),
        ("scalability", 1.5),
        ("portal", 1.2),
        ("system", 0.9),
    ),
    TaskType.CODE: (
        ("function", 1.8),
        ("python", 1.6),
        ("typescript", 1.6),
        ("javascript", 1.5),
        ("sql", 1.5),
        ("bug", 1.6),
        ("traceback", 2.0),
        ("exception", 1.6),
        ("algorithm", 1.6),
        ("class ", 1.4),
        ("def ", 1.8),
        ("```", 2.0),
        ("build a ", 1.1),
    ),
    TaskType.ANALYSIS: (
        ("dataset", 1.8),
        ("metrics", 1.6),
        ("pros and cons", 1.6),
        ("risks", 1.4),
        ("performance", 1.2),
        ("security", 1.2),
        ("breakdown", 1.4),
        ("findings", 1.3),
    ),
    TaskType.WRITING: (
        ("audience", 1.6),
        ("tone", 1.5),
        ("article", 1.6),
        ("essay", 1.6),
        ("newsletter", 1.6),
        ("announcement", 1.5),
        ("story", 1.4),
        ("message", 1.1),
    ),
    TaskType.SUMMARIZE: (
        ("key takeaways", 2.0),
        ("bullet points", 1.4),
        ("executive summary", 2.0),
        ("highlights", 1.4),
        ("digest", 1.5),
    ),
    TaskType.EXPLAIN: (
        ("analogy", 1.8),
        ("beginner", 1.4),
        ("intuition", 1.6),
        ("step by step", 1.2),
        ("simply", 1.2),
        ("concept", 1.3),
    ),
}

_COMPLEXITY_AMPLIFIERS = (
    "complete",
    "comprehensive",
    "end-to-end",
    "end to end",
    "production",
    "implementation plan",
    "technical specification",
    "database schema",
    "system design",
    "multi-step",
    "detailed",
    "full stack",
    "architecture",
    "architect",
    "microservice",
    "scalable",
    "scalability",
    "competitors",
    "security",
    "roadmap",
)


def understand_task(goal: str, context_messages: list[str] | None = None) -> TaskUnderstanding:
    """Analyze intent, secondary capabilities, and structural complexity of a goal."""
    cleaned = goal.strip()
    text = cleaned.lower()
    head = text[:80]

    scores: dict[TaskType, float] = {
        TaskType.RESEARCH: 0.0,
        TaskType.ARCHITECTURE: 0.0,
        TaskType.CODE: 0.0,
        TaskType.ANALYSIS: 0.0,
        TaskType.WRITING: 0.0,
        TaskType.SUMMARIZE: 0.0,
        TaskType.EXPLAIN: 0.0,
    }

    matched_signals: list[str] = []

    for task_type, verbs in _INTENT_VERBS.items():
        for verb in verbs:
            if re.search(rf"(?:^|\b){re.escape(verb)}\b", head):
                # Leading intent verbs carry strongest weight (e.g., "Explain this research paper").
                weight = 5.5 if head.startswith(verb) else 2.8
                scores[task_type] += weight
                matched_signals.append(f"lead:{task_type.value}:{verb}")
            elif re.search(rf"\b{re.escape(verb)}\b", text):
                scores[task_type] += 1.6
                matched_signals.append(f"verb:{task_type.value}:{verb}")

    # Disambiguate "write a <code artifact>" from general prose writing.
    if re.search(r"\bwrite\s+(?:a\s+|an\s+)?(?:[\w-]+\s+)?(?:function|script|class|code|query|test|module|api)\b", text):
        scores[TaskType.CODE] += 4.0
        scores[TaskType.WRITING] = 0.0
        matched_signals.append("lead:code:write_code_artifact")

    for task_type, signals in _DOMAIN_SIGNALS.items():
        for signal, weight in signals:
            if signal in text:
                scores[task_type] += weight
                matched_signals.append(f"sig:{task_type.value}:{signal.strip()}")

    ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0].value))
    best_type, best_score = ranked[0]

    if best_score < 1.0:
        primary = TaskType.OTHER
        secondary: list[TaskType] = []
        confidence = 0.6
    else:
        primary = best_type
        secondary = [t for t, s in ranked[1:] if s >= 2.2]
        total_score = sum(s for _, s in ranked if s > 0)
        confidence = min(0.98, round(0.55 + (best_score / max(total_score, 1.0)) * 0.4, 2))

    # Complexity assessment based on cross-domain breadth, structural clauses, and scope.
    complexity_points = 0
    word_count = len(cleaned.split())
    if word_count >= 18:
        complexity_points += 1
    if word_count >= 45 or len(cleaned) >= 400:
        complexity_points += 1

    clause_breaks = len(re.findall(r"\b(?:and|then|also|additionally|including|with)\b|[;\n]", text))
    if clause_breaks >= 2:
        complexity_points += 1

    if len(secondary) >= 1:
        complexity_points += 2
    if len(secondary) >= 2:
        complexity_points += 1

    amplifier_hits = sum(1 for marker in _COMPLEXITY_AMPLIFIERS if marker in text)
    if amplifier_hits >= 1:
        complexity_points += 2 if primary == TaskType.ARCHITECTURE else 1
    if amplifier_hits >= 2:
        complexity_points += 2

    if context_messages and len(context_messages) >= 4:
        complexity_points += 1

    if complexity_points >= 4 or (len(secondary) >= 1 and amplifier_hits >= 1):
        complexity = ComplexityLevel.COMPLEX
    elif complexity_points >= 2:
        complexity = ComplexityLevel.MODERATE
    else:
        complexity = ComplexityLevel.SIMPLE

    requires_multi_step = complexity == ComplexityLevel.COMPLEX and primary in {
        TaskType.RESEARCH,
        TaskType.ARCHITECTURE,
        TaskType.CODE,
        TaskType.ANALYSIS,
        TaskType.WRITING,
    }

    note_parts = [
        f"primary={primary.value}",
        f"complexity={complexity.value}",
        f"multi_step={str(requires_multi_step).lower()}",
    ]
    if secondary:
        note_parts.append("secondary=" + ",".join(t.value for t in secondary[:3]))
    if matched_signals:
        note_parts.append("signals=" + ";".join(matched_signals[:4]))

    return TaskUnderstanding(
        task_type=primary,
        complexity=complexity,
        requires_multi_step=requires_multi_step,
        secondary_tasks=secondary[:3],
        confidence=confidence,
        notes=" | ".join(note_parts),
    )
