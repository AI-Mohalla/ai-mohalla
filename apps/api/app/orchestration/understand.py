from app.domain.models import TaskType, TaskUnderstanding

_EXPLAIN = ("explain", "what is", "what are", "why ", "how does", "how do")
_SUMMARIZE = ("summarize", "summary", "tldr", "tl;dr", "sum up")
_CODE = ("code", "function", "implement", "refactor", "bug", "python", "typescript", "sql")


def understand_task(goal: str) -> TaskUnderstanding:
    text = goal.lower().strip()
    if any(token in text for token in _SUMMARIZE):
        return TaskUnderstanding(task_type=TaskType.SUMMARIZE, notes="keyword:summarize")
    if any(token in text for token in _CODE):
        return TaskUnderstanding(task_type=TaskType.CODE, notes="keyword:code")
    if any(token in text for token in _EXPLAIN):
        return TaskUnderstanding(task_type=TaskType.EXPLAIN, notes="keyword:explain")
    return TaskUnderstanding(task_type=TaskType.OTHER, notes="heuristic:default")
