"""Dynamic replanning: graph version bump and stale-task marking (spec §6.5 / ORCH-005)."""
from __future__ import annotations

from dataclasses import dataclass

from orchestrator.dependency_graph import DependencyGraph
from orchestrator.domain import Task, TaskStatus


@dataclass
class ReplanResult:
    new_version: int
    added: list[str]
    stale: list[str]


def replan(
    graph: DependencyGraph,
    statuses: dict[str, TaskStatus],
    new_tasks: list[Task] | None = None,
    stale_task_ids: list[str] | None = None,
) -> ReplanResult:
    """Add new tasks and/or mark downstream work stale, then bump the graph version.

    Marking a task stale resets it (and its not-yet-succeeded dependents) to PENDING
    so the scheduler re-executes only the affected work (Constitution XVI).
    """
    new_tasks = new_tasks or []
    stale_task_ids = stale_task_ids or []

    added: list[str] = []
    for t in new_tasks:
        graph.add_task(t)
        statuses[t.id] = TaskStatus.PENDING
        added.append(t.id)

    stale: list[str] = []
    frontier = list(stale_task_ids)
    while frontier:
        tid = frontier.pop()
        if tid not in graph.nodes or tid in stale:
            continue
        statuses[tid] = TaskStatus.PENDING
        stale.append(tid)
        for other in graph.nodes.values():
            if tid in other.dependencies and other.id not in stale:
                frontier.append(other.id)

    graph.validate()
    version = graph.bump_version()
    return ReplanResult(new_version=version, added=added, stale=stale)
