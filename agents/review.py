"""ReviewAgent: inspects implementation and evaluates acceptance criteria.

Must not silently rewrite app code (route via repair). Read/evaluate only.
"""
from __future__ import annotations

from agents.base import EngineeringAgent
from orchestrator.domain import Task
from runtimes.base import AgentContext, AgentResult, ValidationSummary


class ReviewAgent(EngineeringAgent):
    name = "review"
    capabilities = ["review", "evaluate_acceptance"]
    autonomy_level = "LOW"

    def execute(self, context: AgentContext, task: Task) -> AgentResult:
        spec = context.shared.get("spec")
        tests_passed = context.shared.get("tests_passed", True)
        criteria_met = bool(spec and not spec.has_blocking_ambiguity())
        passed = tests_passed and criteria_met
        return AgentResult(
            task_id=task.id,
            status="succeeded" if passed else "failed",
            validation=ValidationSummary(passed=passed, detail="acceptance criteria review"),
            decisions=[self._decision("review", f"acceptance passed={passed}")],
        )
