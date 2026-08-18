"""ReleaseAgent: verifies gates and produces readiness status + engineering summary.

Must not override failed mandatory validation (VAL-004, Constitution XVIII).
"""
from __future__ import annotations

from agents.base import EngineeringAgent
from orchestrator.domain import Task
from runtimes.base import AgentContext, AgentResult, ValidationSummary


class ReleaseAgent(EngineeringAgent):
    name = "release"
    capabilities = ["release_readiness", "summary"]
    autonomy_level = "LOW"

    def build_summary(self, context: AgentContext) -> dict:
        spec = context.shared.get("spec")
        return {
            "requirement": getattr(spec, "normalized_requirement", ""),
            "spec_version": getattr(spec, "version", 1),
            "plan_validation": context.shared.get("plan_validation"),
            "tests_passed": context.shared.get("tests_passed"),
            "impact": context.shared.get("impact"),
            "assumptions": getattr(spec, "assumptions", []),
            "risks": [r.description for r in getattr(spec, "risks", [])],
        }

    def execute(self, context: AgentContext, task: Task) -> AgentResult:
        tests_passed = context.shared.get("tests_passed", True)
        review_passed = context.shared.get("review_passed", True)
        plan_val = context.shared.get("plan_validation", {"passed": True})
        ready = bool(tests_passed and review_passed and plan_val.get("passed", True))
        summary = self.build_summary(context)
        context.shared["engineering_summary"] = summary
        context.shared["release_ready"] = ready
        return AgentResult(
            task_id=task.id,
            status="succeeded" if ready else "failed",
            validation=ValidationSummary(passed=ready, detail="release readiness"),
            decisions=[self._decision("release_readiness", f"ready={ready}")],
            payload={"release_ready": ready, "summary": summary},
        )
