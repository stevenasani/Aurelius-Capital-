"""Agent framework for AURELIUS CAPITAL (backend/app/agents/base.py).

Self-contained: standard library only, so it works even if the other
backend modules (quant, risk, registry, core, connectors) are not ready
yet. No LLM, no invented prices or news: agents only reason over the
evidence dicts they are given.

Conventions (contract):
- AgentTask statuses: idle, queued, researching, validating, meeting,
  completed, error.
- TaskQueue.next_task picks the queued task with the lowest ``priority``
  number (priority 1 = highest), FIFO on ties. It is a pure selection:
  it does not mutate the task status.
- Analysis.confidence is None (= N/D) unless a rule computes a real
  value; probabilities are never invented.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

VALID_STATUSES = (
    "idle",
    "queued",
    "researching",
    "validating",
    "meeting",
    "completed",
    "error",
)


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class AgentTask:
    """One unit of work for an agent."""

    task_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    priority: int = 3
    assignee: str = ""
    status: str = "queued"
    deadline: datetime | None = None
    input_data: dict = field(default_factory=dict)
    output_data: dict | None = None
    sources: list[str] = field(default_factory=list)
    version: str = "1.0"

    def __post_init__(self) -> None:
        if self.status not in VALID_STATUSES:
            raise ValueError(
                f"invalid task status {self.status!r}; "
                f"allowed: {', '.join(VALID_STATUSES)}"
            )


class TaskQueue:
    """In-memory FIFO/priority queue of AgentTask objects."""

    def __init__(self) -> None:
        self._tasks: list[AgentTask] = []
        self._seq: dict[str, int] = {}
        self._counter: int = 0

    def submit(self, task: AgentTask) -> AgentTask:
        """Enqueue ``task`` (in submission order) and return it."""
        self._tasks.append(task)
        self._seq[task.task_id] = self._counter
        self._counter += 1
        return task

    def next_task(self, assignee: str | None = None) -> AgentTask | None:
        """Return the queued task with the highest priority.

        Priority 1 is the highest; on ties the earliest submitted task
        wins (FIFO). Returns None when no queued task matches. Does not
        mutate the task: the caller owns the status transition.
        """
        queued = [
            t
            for t in self._tasks
            if t.status == "queued" and (assignee is None or t.assignee == assignee)
        ]
        if not queued:
            return None
        return min(queued, key=lambda t: (t.priority, self._seq[t.task_id]))

    def _find(self, task_id: str) -> AgentTask:
        for task in self._tasks:
            if task.task_id == task_id:
                return task
        raise KeyError(f"unknown task_id: {task_id!r}")

    def complete(self, task_id: str, output_data: dict | None) -> AgentTask:
        """Mark the task completed and store its output."""
        task = self._find(task_id)
        task.output_data = output_data
        task.status = "completed"
        return task

    def fail(self, task_id: str, error: str) -> AgentTask:
        """Mark the task as errored, recording the error message."""
        task = self._find(task_id)
        task.output_data = {"error": error}
        task.status = "error"
        return task

    def list_tasks(self, status: str | None = None) -> list[AgentTask]:
        """Return all tasks, optionally filtered by status."""
        if status is None:
            return list(self._tasks)
        return [t for t in self._tasks if t.status == status]


@dataclass
class Analysis:
    """One agent's judgement over the evidence it was given."""

    agent: str
    judgement: str
    confidence: float | None  # None = N/D
    evidence: list[dict]
    dissent: str | None
    sources: list[str]
    created_at_utc: datetime = field(default_factory=_now_utc)


class BaseAgent:
    """Base class for all AURELIUS agents. Rule-based only."""

    def __init__(self, role: str, name: str) -> None:
        self.role = role
        self.name = name

    def analyze(self, evidence: list[dict]) -> Analysis:
        """Base implementation: no rule applies -> insufficient data."""
        return Analysis(
            agent=self.name,
            judgement="insufficient data",
            confidence=None,
            evidence=list(evidence),
            dissent=None,
            sources=_collect_sources(evidence),
            created_at_utc=_now_utc(),
        )


def _collect_sources(evidence: list[dict]) -> list[str]:
    """Collect distinct ``source`` values from evidence dicts."""
    sources: list[str] = []
    for item in evidence:
        if isinstance(item, dict):
            src = item.get("source")
            if isinstance(src, str) and src and src not in sources:
                sources.append(src)
    return sources
