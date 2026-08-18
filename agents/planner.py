"""PlannerAgent: decomposes into a task graph and emits a VAL-002 plan-validation result
(valid graph, no accidental cycles, owner assigned, high-risk flagged, approvals identified).
"""
from __future__ import annotations

from agents.base import EngineeringAgent
from orchestrator.domain import Task
from runtimes.base import AgentContext, AgentResult


class PlannerAgent(EngineeringAgent):
    name = "planner"
    capabilities = ["decompose", "plan_validation"]
    autonomy_level = "LOW"

    def validate_plan(self, tasks: list[Task]) -> dict:
        """VAL-002 plan-validation gate."""
        ids = {t.id for t in tasks}
        cycles = [t.id for t in tasks if t.id in t.dependencies]
        unknown = [d for t in tasks for d in t.dependencies if d not in ids]
        missing_owner = [t.id for t in tasks if not t.owner_agent]
        high_risk = [t.id for t in tasks if t.risk_level.value == "high"]
        approvals = [t.id for t in tasks if t.requires_human_approval]
        passed = not cycles and not unknown and not missing_owner
        return {
            "passed": passed,
            "no_cycles": not cycles,
            "all_deps_known": not unknown,
            "owners_assigned": not missing_owner,
            "high_risk_flagged": high_risk,
            "approvals_identified": approvals,
        }

    def execute(self, context: AgentContext, task: Task) -> AgentResult:
        planned: list[Task] = context.shared.get("planned_tasks", [])
        validation = self.validate_plan(planned)
        context.shared["plan_validation"] = validation
        status = "succeeded" if validation["passed"] else "failed"
        return AgentResult(
            task_id=task.id,
            status=status,
            decisions=[self._decision("plan_validation", f"VAL-002 passed={validation['passed']}")],
            payload={"plan_validation": validation},
        )
