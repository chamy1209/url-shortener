"""Integration test for the greenfield scenario run (SCN-001, T033)."""
from __future__ import annotations

from orchestrator.domain import WorkflowStatus
from orchestrator.engine import EngineConfig, WorkflowEngine
from runtimes.mock_runtime import MockRuntime
from tools.approval import AutoApprovalProvider


def _engine():
    return WorkflowEngine(
        runtime=MockRuntime(),
        config=EngineConfig(require_release_approval=True, workflow_db="./test_workflow.db"),
        approval_provider=AutoApprovalProvider(),
    )


def test_greenfield_scenario_full_flow():
    result = _engine().run_scenario("greenfield", "Build a URL shortener with create, redirect, analytics, delete, health.")
    assert result.status == WorkflowStatus.SUCCEEDED
    types = [e["event_type"] for e in result.events]
    # Decomposition/plan validation, implementation, testing, release lineage present.
    assert "workflow_started" in types
    assert "approval_granted" in types
    assert "workflow_completed" in types
    assert result.summary["plan_validation"]["passed"] is True
