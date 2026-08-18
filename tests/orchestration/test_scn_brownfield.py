"""Integration test for the brownfield scenario (SCN-002, T043)."""
from __future__ import annotations

from orchestrator.domain import WorkflowStatus
from orchestrator.engine import EngineConfig, WorkflowEngine
from runtimes.mock_runtime import MockRuntime
from tools.approval import AutoApprovalProvider


def _engine():
    return WorkflowEngine(
        runtime=MockRuntime(),
        config=EngineConfig(require_release_approval=False, workflow_db="./test_workflow.db"),
        approval_provider=AutoApprovalProvider(),
    )


def test_brownfield_impact_analysis_precedes_mutation():
    result = _engine().run_scenario("brownfield", "Add optional URL expiration without breaking redirect.")
    assert result.status == WorkflowStatus.SUCCEEDED
    types = [e["event_type"] for e in result.events]
    # Impact classification event occurs, and approval precedes implementation.
    impact_events = [e for e in result.events if e["actor"] == "codebase"]
    assert impact_events, "expected a codebase impact-analysis event"
    impact_meta = impact_events[0]["metadata"]
    assert "impacted" in impact_meta and "review_only" in impact_meta
    assert types.index("approval_granted") < types.index("workflow_completed")
