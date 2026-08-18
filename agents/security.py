"""SecurityAgent: evaluates policies to ALLOW/DENY/REQUIRES_APPROVAL/SAFE_STOP.

Must never bypass a DENY (contracts/runtime-adapter.md §5-§6, Constitution XII).
"""
from __future__ import annotations

from agents.base import EngineeringAgent
from orchestrator.domain import PolicyOutcome, Task
from runtimes.base import AgentContext, AgentResult
from tools.policy import PolicyEvaluator


class SecurityAgent(EngineeringAgent):
    name = "security"
    capabilities = ["evaluate_policy"]
    autonomy_level = "LOW"

    def __init__(self, evaluator: PolicyEvaluator | None = None) -> None:
        super().__init__()
        self.evaluator = evaluator or PolicyEvaluator()

    def execute(self, context: AgentContext, task: Task) -> AgentResult:
        action = context.shared.get("security_action", "generate_analysis")
        decision = self.evaluator.evaluate(action, {"autonomy_level": self.autonomy_level})
        context.shared["security_decision"] = decision.outcome.value
        status = "succeeded" if decision.outcome != PolicyOutcome.DENY else "failed"
        if decision.outcome == PolicyOutcome.REQUIRES_APPROVAL:
            status = "needs_approval"
        return AgentResult(
            task_id=task.id,
            status=status,
            decisions=[self._decision("evaluate_policy", f"{action} -> {decision.outcome.value}")],
            payload={"outcome": decision.outcome.value, "rule": decision.rule},
        )
