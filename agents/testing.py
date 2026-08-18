"""TestingAgent: executes the REAL configured test command against the workspace.

Fail-closed (Constitution XVIII, VAL-003): if no test runner is available the stage
FAILS — it must never default to "tests passed". Captures exit code, output, summary,
and (where parseable) test counts into shared state for audit/metrics.
"""
from __future__ import annotations

import re

from agents.base import EngineeringAgent
from orchestrator.domain import Task
from runtimes.base import AgentContext, AgentResult, ValidationSummary

_COUNT_RE = re.compile(r"(\d+) (passed|failed|error|errors)")


def _parse_counts(output: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for num, label in _COUNT_RE.findall(output or ""):
        counts[label] = counts.get(label, 0) + int(num)
    return counts


class TestingAgent(EngineeringAgent):
    name = "testing"
    capabilities = ["generate_tests", "run_tests"]
    autonomy_level = "MEDIUM"

    def __init__(self, test_runner=None, target: str | None = None) -> None:
        super().__init__()
        self.test_runner = test_runner
        self.target = target

    def execute(self, context: AgentContext, task: Task) -> AgentResult:
        runner = self.test_runner or context.shared.get("test_runner")
        if runner is None:
            # Fail-closed: never claim success without a real validation command.
            context.shared["tests_passed"] = False
            return AgentResult(
                task_id=task.id,
                status="failed",
                validation=ValidationSummary(passed=False, detail="no test runner configured (fail-closed)"),
                decisions=[self._decision("run_tests", "no runner -> fail-closed")],
            )
        result = runner.run(self.target)
        counts = _parse_counts(getattr(result, "output", "") or getattr(result, "summary", ""))
        context.shared["tests_passed"] = result.passed
        context.shared["test_result"] = {
            "passed": result.passed,
            "returncode": result.returncode,
            "summary": result.summary,
            "counts": counts,
            "output": (getattr(result, "output", "") or "")[-4000:],
        }
        return AgentResult(
            task_id=task.id,
            status="succeeded" if result.passed else "failed",
            validation=ValidationSummary(passed=result.passed, detail=result.summary),
            decisions=[self._decision("run_tests", f"exit={result.returncode} passed={result.passed} counts={counts}")],
            payload={"test_result": context.shared["test_result"]},
        )
