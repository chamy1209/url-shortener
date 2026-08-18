"""EngineeringAgent base, AgentResult handling, least-privilege allowed_tools.

contracts/runtime-adapter.md §4-§5, Constitution XVII/XVIII, ORCH-012. Each agent
declares an autonomy_level; the base maps levels to a default tool posture so
capabilities are constrained by the agent's configured level.
"""
from __future__ import annotations

from orchestrator.domain import Decision, Task
from runtimes.base import AgentContext, AgentResult

# Default tool posture per autonomy level (aligns with config.yaml autonomy_levels).
AUTONOMY_TOOLS: dict[str, list[str]] = {
    "LOW": ["read_spec", "inspect_repo", "generate_analysis", "run_tests"],
    "MEDIUM": ["read_spec", "inspect_repo", "generate_analysis", "run_tests", "create_file", "modify_code"],
    "HIGH": ["read_spec", "inspect_repo", "generate_analysis", "run_tests", "create_file", "modify_code", "execute_command"],
}


class EngineeringAgent:
    name: str = "agent"
    capabilities: list[str] = []
    allowed_tools: list[str] = []
    autonomy_level: str = "LOW"

    def __init__(self) -> None:
        # Constrain declared tools to those permitted by the autonomy level.
        permitted = set(AUTONOMY_TOOLS.get(self.autonomy_level, []))
        if self.allowed_tools:
            self.allowed_tools = [t for t in self.allowed_tools if t in permitted]
        else:
            self.allowed_tools = list(AUTONOMY_TOOLS.get(self.autonomy_level, []))

    def execute(self, context: AgentContext, task: Task) -> AgentResult:  # pragma: no cover
        raise NotImplementedError

    def build_prompt(self, context: AgentContext, task: Task) -> str:
        """Prompt for a live runtime (ADK). Overridable; a sane default is provided."""
        spec = context.shared.get("spec")
        requirement = getattr(spec, "normalized_requirement", context.shared.get("requirement_text", ""))
        return (
            f"You are the '{self.name}' engineering agent with capabilities {self.capabilities}.\n"
            f"Scenario: {context.scenario}\n"
            f"Requirement: {requirement}\n"
            f"Task: {task.title} ({task.task_type.value}) owned by {task.owner_agent}.\n"
            f"Workspace: {context.workspace_root}\n"
            "Respond ONLY with JSON: {\"status\": \"succeeded|failed|needs_approval\", "
            "\"action\": str, \"rationale\": str, \"risks\": [str], \"confidence\": float}."
        )

    def parse_result(self, task: Task, data: dict) -> AgentResult:
        """Map a structured model response (dict) back into an AgentResult."""
        status = str(data.get("status", "succeeded"))
        action = str(data.get("action", self.name))
        rationale = str(data.get("rationale", ""))
        return AgentResult(
            task_id=task.id,
            status=status,
            decisions=[self._decision(action, rationale)],
            payload={"model": {k: data.get(k) for k in ("risks", "confidence", "action", "rationale")}},
        )

    def _decision(self, action: str, rationale: str) -> Decision:
        return Decision(actor=self.name, action=action, rationale=rationale)

    def _ok(self, task: Task, action: str, rationale: str, **payload) -> AgentResult:
        return AgentResult(
            task_id=task.id,
            status="succeeded",
            decisions=[self._decision(action, rationale)],
            payload=payload,
        )
