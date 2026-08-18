"""Typed dependency graph with cycle detection, versioning, ready-task derivation.

data-model.md §B5, spec §6.5 / ORCH-001.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from orchestrator.domain import Task, TaskStatus


class CycleError(ValueError):
    """Raised when the graph contains a non-bounded dependency cycle."""


@dataclass
class Edge:
    frm: str
    to: str
    relationship: str = "depends_on"


@dataclass
class DependencyGraph:
    nodes: dict[str, Task] = field(default_factory=dict)
    edges: list[Edge] = field(default_factory=list)
    version: int = 1

    def add_task(self, task: Task) -> Task:
        self.nodes[task.id] = task
        for dep in task.dependencies:
            self.edges.append(Edge(frm=dep, to=task.id))
        return task

    def validate(self) -> None:
        """Reject unknown dependencies and accidental cycles."""
        for task in self.nodes.values():
            for dep in task.dependencies:
                if dep not in self.nodes:
                    raise ValueError(f"Task {task.id} depends on unknown task {dep}")
        self._detect_cycles()

    def _detect_cycles(self) -> None:
        WHITE, GRAY, BLACK = 0, 1, 2
        color = {tid: WHITE for tid in self.nodes}

        def visit(tid: str, stack: list[str]) -> None:
            color[tid] = GRAY
            for dep in self.nodes[tid].dependencies:
                if color[dep] == GRAY:
                    cycle = " -> ".join(stack + [tid, dep])
                    raise CycleError(f"Dependency cycle detected: {cycle}")
                if color[dep] == WHITE:
                    visit(dep, stack + [tid])
            color[tid] = BLACK

        for tid in self.nodes:
            if color[tid] == WHITE:
                visit(tid, [])

    def ready_tasks(self, statuses: dict[str, TaskStatus]) -> list[Task]:
        """Tasks whose dependencies have all succeeded and are not yet run."""
        ready: list[Task] = []
        for tid, task in self.nodes.items():
            state = statuses.get(tid, task.status)
            if state not in (TaskStatus.PENDING, TaskStatus.READY):
                continue
            if all(
                statuses.get(dep, TaskStatus.PENDING) == TaskStatus.SUCCEEDED
                for dep in task.dependencies
            ):
                ready.append(task)
        return ready

    def topological_order(self) -> list[Task]:
        self.validate()
        visited: set[str] = set()
        order: list[Task] = []

        def visit(tid: str) -> None:
            if tid in visited:
                return
            for dep in self.nodes[tid].dependencies:
                visit(dep)
            visited.add(tid)
            order.append(self.nodes[tid])

        for tid in self.nodes:
            visit(tid)
        return order

    def bump_version(self) -> int:
        self.version += 1
        return self.version
