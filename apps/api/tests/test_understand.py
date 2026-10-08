from app.domain.models import TaskType
from app.orchestration.understand import understand_task


def test_summarize_keywords() -> None:
    assert understand_task("Summarize this paper").task_type == TaskType.SUMMARIZE


def test_code_keywords() -> None:
    assert understand_task("Implement a python function").task_type == TaskType.CODE


def test_explain_keywords() -> None:
    assert understand_task("Explain this research paper").task_type == TaskType.EXPLAIN
