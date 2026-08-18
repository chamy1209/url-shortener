"""ArchitectureAgent: produces design reasoning artifacts (does not mutate code)."""
from __future__ import annotations

from agents.base import EngineeringAgent
from orchestrator.domain import Task
from runtimes.base import AgentContext, AgentResult


class ArchitectureAgent(EngineeringAgent):
    name = "architecture"
    capabilities = ["design"]
    autonomy_level = "LOW"

    def execute(self, context: AgentContext, task: Task) -> AgentResult:
        design = {
            "components": ["models", "generator", "repository", "analytics", "policy", "service", "api"],
            "persistence": "sqlite",
            "notes": "control-plane/workload separation preserved (Constitution XI)",
        }
        context.shared["design"] = design
        return self._ok(task, "design", "architecture design produced", design=design)
