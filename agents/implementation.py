"""ImplementationAgent: generates and applies REAL file changes into the run workspace.

Flow (Constitution X/XV/XVIII):
    generate proposed changes -> scope validation -> (approval handled by executor) ->
    apply via RepositoryWriteTool -> record exactly what was created/modified/deleted.

The tool confines writes to the approved workspace and prevents path traversal; the agent
never touches the filesystem directly. The write tool is injected via context.shared.
"""
from __future__ import annotations

from agents.base import EngineeringAgent
from agents.workspace_templates import (
    SHORTENER_BUGGY,
    SHORTENER_CORRECT,
    SHORTENER_WITH_EXPIRY,
    TEST_BROWNFIELD,
    TEST_GREENFIELD,
)
from orchestrator.domain import FileChange, Task
from runtimes.base import AgentContext, AgentResult, ValidationSummary
from tools.repository_write import ProposedChange, RepositoryWriteTool, ScopeViolation


class ImplementationAgent(EngineeringAgent):
    name = "implementation"
    capabilities = ["generate_code", "apply_changes"]
    autonomy_level = "MEDIUM"

    def propose_changes(self, scenario: str, inject_bug: bool = False) -> list[ProposedChange]:
        if scenario == "brownfield":
            # MODIFY the pre-seeded shortener to add optional expiration enforcement.
            return [
                ProposedChange(
                    path="shortener.py",
                    operation="modify",
                    content=SHORTENER_WITH_EXPIRY,
                    reason="add optional expiration enforcement to resolve() (SCN-002)",
                ),
                ProposedChange(
                    path="test_shortener.py",
                    operation="modify",
                    content=TEST_BROWNFIELD,
                    reason="add expiration regression tests",
                ),
            ]
        # Greenfield: CREATE the shortener core + acceptance tests.
        core = SHORTENER_BUGGY if inject_bug else SHORTENER_CORRECT
        return [
            ProposedChange(path="shortener.py", operation="create", content=core, reason="create shortener core (SCN-001)"),
            ProposedChange(path="test_shortener.py", operation="create", content=TEST_GREENFIELD, reason="create acceptance tests"),
        ]

    def execute(self, context: AgentContext, task: Task) -> AgentResult:
        writer: RepositoryWriteTool | None = context.shared.get("repo_write")
        if writer is None:
            return AgentResult(task_id=task.id, status="failed", error="no repository write tool available")
        inject_bug = bool(context.shared.get("inject_bug", False))
        changes = self.propose_changes(context.scenario, inject_bug=inject_bug)
        try:
            applied = writer.apply_changes(changes)
        except (ScopeViolation, ValueError) as exc:
            return AgentResult(task_id=task.id, status="failed", error=f"scope validation failed: {exc}")

        file_changes = [FileChange(path=a.path, change_type=a.operation) for a in applied]
        context.shared["produced_changes"] = [a.path for a in applied]
        context.shared["applied_changes"] = [
            {"path": a.path, "operation": a.operation, "reason": a.reason, "bytes": a.bytes_written}
            for a in applied
        ]
        return AgentResult(
            task_id=task.id,
            status="succeeded",
            produced_changes=file_changes,
            validation=ValidationSummary(passed=True, detail=f"applied {len(applied)} changes on disk"),
            decisions=[self._decision("apply_changes", f"{context.scenario}: {[a.path for a in applied]}")],
            payload={"applied": context.shared["applied_changes"]},
        )
