"""Integration test for the ambiguous scenario (SCN-003, T050).

Blocked -> clarify -> replan -> proceed; no implementation while blocking ambiguity remains.
"""
from __future__ import annotations

from orchestrator.domain import ApprovalDecision, WorkflowStatus
from orchestrator.engine import EngineConfig, WorkflowEngine
from runtimes.mock_runtime import MockRuntime
from tools.approval import AutoApprovalProvider


def _engine(decision):
    return WorkflowEngine(
        runtime=MockRuntime(),
        config=EngineConfig(require_release_approval=False, workflow_db="./test_workflow.db"),
        approval_provider=AutoApprovalProvider(decision=decision),
    )


def test_ambiguous_blocks_then_clarifies_and_replans():
    result = _engine(ApprovalDecision.APPROVED).run_scenario("ambiguous", "Make popular URLs faster.")
    types = [e["event_type"] for e in result.events]
    assert "clarification_requested" in types
    assert "replan" in types
    # Implementation only happens after clarification + replan.
    assert types.index("clarification_requested") < types.index("replan")
    impl_events = [i for i, e in enumerate(result.events) if e["actor"] == "implementation"]
    assert impl_events and impl_events[0] > types.index("replan")
    assert result.status == WorkflowStatus.SUCCEEDED


def test_ambiguous_safe_stops_if_not_clarified():
    result = _engine(ApprovalDecision.REJECTED).run_scenario("ambiguous", "Make popular URLs faster.")
    types = [e["event_type"] for e in result.events]
    assert "clarification_requested" in types
    # No implementation while blocking ambiguity remains unresolved.
    assert not any(e["actor"] == "implementation" for e in result.events)
    assert result.status == WorkflowStatus.SAFE_STOPPED
