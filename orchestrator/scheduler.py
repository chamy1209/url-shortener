"""Scheduler: parallel dispatch, synchronization barriers, bounded-retry hook.

data-model.md §B5, spec §8 ORCH-003/ORCH-007. Uses asyncio for parallel dispatch
of independent ready tasks; a synchronization barrier waits for a wave to finish
before deriving the next wave.
"""
from __future__ import annotations

import asyncio
from typing import Awaitable, Callable, Optional

from orchestrator.dependency_graph import DependencyGraph
from orchestrator.domain import Task, TaskStatus

TaskRunner = Callable[[Task], Awaitable[TaskStatus]]
WaveHook = Callable[[list[Task]], None]


class Scheduler:
    def __init__(
        self,
        graph: DependencyGraph,
        parallel: bool = True,
        max_retry: int = 2,
        on_wave_start: Optional[WaveHook] = None,
        on_wave_end: Optional[WaveHook] = None,
    ) -> None:
        self.graph = graph
        self.parallel = parallel
        self.max_retry = max_retry
        self.on_wave_start = on_wave_start
        self.on_wave_end = on_wave_end
        self.statuses: dict[str, TaskStatus] = {tid: TaskStatus.PENDING for tid in graph.nodes}
        self.retry_counts: dict[str, int] = {tid: 0 for tid in graph.nodes}

    def _remaining(self) -> bool:
        return any(
            s in (TaskStatus.PENDING, TaskStatus.READY) for s in self.statuses.values()
        )

    def _deadlocked(self, ready: list[Task]) -> bool:
        return not ready and self._remaining()

    async def run(self, runner: TaskRunner) -> dict[str, TaskStatus]:
        """Execute the graph wave by wave until settled. Returns final statuses."""
        self.graph.validate()
        while self._remaining():
            ready = self.graph.ready_tasks(self.statuses)
            if self._deadlocked(ready):
                for tid, s in self.statuses.items():
                    if s in (TaskStatus.PENDING, TaskStatus.READY):
                        self.statuses[tid] = TaskStatus.BLOCKED
                break
            for t in ready:
                self.statuses[t.id] = TaskStatus.READY

            if self.on_wave_start:
                self.on_wave_start(ready)

            if self.parallel:
                results = await asyncio.gather(*(self._run_one(runner, t) for t in ready))
            else:
                results = [await self._run_one(runner, t) for t in ready]

            # Synchronization barrier: whole wave settled before next derivation.
            for task, status in zip(ready, results):
                self.statuses[task.id] = status
            if self.on_wave_end:
                self.on_wave_end(ready)
        return self.statuses

    async def _run_one(self, runner: TaskRunner, task: Task) -> TaskStatus:
        self.statuses[task.id] = TaskStatus.RUNNING
        status = await runner(task)
        # Bounded retry hook for recoverable failure.
        while (
            status == TaskStatus.FAILED
            and task.retry_policy.retryable
            and self.retry_counts[task.id] < min(self.max_retry, task.retry_policy.max_attempts)
        ):
            self.retry_counts[task.id] += 1
            status = await runner(task)
        return status
