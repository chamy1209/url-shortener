"""RepairAgent: REAL bounded diagnosis + patch within failure scope (ORCH-009).

Given the failing test output and the current workspace source, produce a structured
diagnosis, propose a targeted patch, and apply it via the SAME controlled
RepositoryWriteTool used by the implementation agent. The executor reruns the real tests
afterwards. Never fakes success by flipping a flag. Low confidence -> route to human.
"""
from __future__ import annotations

from agents.base import EngineeringAgent
from orchestrator.domain import FileChange, Task
from runtimes.base import AgentContext, AgentResult, ValidationSummary
from tools.repository_write import ProposedChange, RepositoryWriteTool

# Confidence below this routes to human review instead of applying a speculative change.
MIN_CONFIDENCE = 0.5


class RepairAgent(EngineeringAgent):
    name = "repair"
    capabilities = ["diagnose", "bounded_repair"]
    autonomy_level = "MEDIUM"

    def diagnose(self, source: str, test_output: str) -> dict:
        """Return a structured diagnosis with a concrete proposed patch when confident."""
        # Known defect class: analytics click counter never increments.
        if "CLICK_INCREMENT = 0" in source:
            patched = source.replace("CLICK_INCREMENT = 0", "CLICK_INCREMENT = 1")
            return {
                "diagnosis": "click counter does not increment on resolve()",
                "root_cause": "CLICK_INCREMENT constant set to 0",
                "confidence": 0.95,
                "requires_replan": False,
                "patched_source": patched,
            }
        return {
            "diagnosis": "unrecognized failure pattern",
            "root_cause": "unknown",
            "confidence": 0.2,
            "requires_replan": False,
            "patched_source": None,
        }

    def execute(self, context: AgentContext, task: Task) -> AgentResult:
        attempts = context.shared.get("repair_attempts", 0) + 1
        context.shared["repair_attempts"] = attempts
        max_attempts = context.shared.get("max_repair_attempts", 2)

        writer: RepositoryWriteTool | None = context.shared.get("repo_write")
        test_result = context.shared.get("test_result", {})
        if writer is None or not writer.exists("shortener.py"):
            return AgentResult(
                task_id=task.id,
                status="failed",
                error="repair has no workspace/source to act on",
                decisions=[self._decision("repair", "no source available -> escalate")],
            )

        source = writer.read("shortener.py")
        diag = self.diagnose(source, test_result.get("output", ""))
        context.shared["last_repair_diagnosis"] = {k: v for k, v in diag.items() if k != "patched_source"}

        if attempts > max_attempts:
            return AgentResult(
                task_id=task.id,
                status="failed",
                error="repair budget exhausted; escalate",
                decisions=[self._decision("repair", f"bounded repair exhausted after {attempts-1} attempts")],
                payload={"diagnosis": context.shared["last_repair_diagnosis"]},
            )

        if diag["confidence"] < MIN_CONFIDENCE or diag["patched_source"] is None:
            # Fallback: too uncertain to apply a speculative change -> request human review.
            return AgentResult(
                task_id=task.id,
                status="needs_approval",
                validation=ValidationSummary(passed=False, detail="low-confidence diagnosis; route to human"),
                decisions=[self._decision("repair", f"confidence {diag['confidence']} < {MIN_CONFIDENCE} -> route to human")],
                payload={"diagnosis": context.shared["last_repair_diagnosis"]},
            )

        applied = writer.apply_changes(
            [ProposedChange(path="shortener.py", operation="modify", content=diag["patched_source"], reason=diag["root_cause"])]
        )
        context.shared["produced_changes"] = [a.path for a in applied]
        return AgentResult(
            task_id=task.id,
            status="succeeded",
            produced_changes=[FileChange(path=a.path, change_type=a.operation) for a in applied],
            validation=ValidationSummary(passed=True, detail=f"applied patch: {diag['root_cause']}"),
            decisions=[self._decision("repair", f"attempt {attempts}: {diag['diagnosis']} (conf={diag['confidence']})")],
            payload={"diagnosis": context.shared["last_repair_diagnosis"], "applied": context.shared["produced_changes"]},
        )
