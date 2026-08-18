"""Entry/exit gate evaluation (ORCH-002).

Entry gate: may a task start? (deps satisfied, no blocking ambiguity, policy allows)
Exit gate: did a task complete acceptably? (result succeeded, validation not failing)
"""
from __future__ import annotations

from dataclasses import dataclass

from orchestrator.domain import EngineeringSpec, Task, TaskStatus


@dataclass
class GateResult:
    passed: bool
    reason: str = ""


def entry_gate(task: Task, spec: EngineeringSpec, dep_statuses: dict[str, TaskStatus]) -> GateResult:
    if spec.has_blocking_ambiguity():
        return GateResult(False, "blocking ambiguity unresolved")
    for dep in task.dependencies:
        if dep_statuses.get(dep) != TaskStatus.SUCCEEDED:
            return GateResult(False, f"dependency {dep} not satisfied")
    return GateResult(True, "entry criteria satisfied")


def exit_gate(task: Task, result_status: TaskStatus, validation_failing: bool = False) -> GateResult:
    if result_status != TaskStatus.SUCCEEDED:
        return GateResult(False, f"task ended in status {result_status.value}")
    if validation_failing:
        return GateResult(False, "mandatory validation failing")
    return GateResult(True, "exit criteria satisfied")
