"""RequirementAgent: normalizes requirements and detects blocking ambiguity for vague
terms (VAL-001, Constitution I; SCN-003 "popular"/"faster").
"""
from __future__ import annotations

from agents.base import EngineeringAgent
from orchestrator.domain import (
    AcceptanceCriterion,
    Ambiguity,
    EngineeringSpec,
    SpecStatus,
    Task,
)
from runtimes.base import AgentContext, AgentResult

# Vague terms that lack measurable definitions and must block until clarified.
VAGUE_TERMS = ["popular", "faster", "fast", "scalable", "secure", "intuitive", "robust", "better"]


class RequirementAgent(EngineeringAgent):
    name = "requirement"
    capabilities = ["normalize", "detect_ambiguity"]
    autonomy_level = "LOW"

    def detect_ambiguities(self, text: str) -> list[Ambiguity]:
        found: list[Ambiguity] = []
        lowered = text.lower()
        for term in VAGUE_TERMS:
            if term in lowered.split() or f" {term} " in f" {lowered} ":
                found.append(
                    Ambiguity(
                        question=f"How is '{term}' measured? Provide a concrete, measurable definition.",
                        reason=f"The term '{term}' is not measurable as stated.",
                        blocking=True,
                    )
                )
        return found

    def execute(self, context: AgentContext, task: Task) -> AgentResult:
        raw = context.shared.get("requirement_text", "")
        ambiguities = self.detect_ambiguities(raw)
        spec = EngineeringSpec(
            requirement_id=context.requirement_id,
            normalized_requirement=raw.strip(),
            goals=[raw.strip()] if raw else [],
            ambiguities=ambiguities,
            status=SpecStatus.BLOCKED if ambiguities else SpecStatus.APPROVED,
        )
        if not ambiguities:
            spec.acceptance_criteria = [
                AcceptanceCriterion(text="Requirement is measurable and implementable.")
            ]
        context.shared["spec"] = spec
        if spec.has_blocking_ambiguity():
            result = AgentResult(
                task_id=task.id,
                status="blocked",
                decisions=[self._decision("block", "blocking ambiguity detected")],
                payload={"ambiguities": [a.question for a in ambiguities]},
            )
            return result
        return self._ok(task, "normalize", "requirement normalized; no blocking ambiguity")
