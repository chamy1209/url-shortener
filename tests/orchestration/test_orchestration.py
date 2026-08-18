"""Orchestration tests: graph, gates, scheduler, bounded retry, fallback (ORCH-008),
VAL-002 plan-validation gate, replan, rollback, and safe-stop (T030)."""
from __future__ import annotations

import pytest

from agents.planner import PlannerAgent
from orchestrator.dependency_graph import CycleError, DependencyGraph
from orchestrator.domain import RiskLevel, Task, TaskStatus, TaskType, WorkflowStatus
from orchestrator.engine import EngineConfig, WorkflowEngine
from orchestrator.gates import entry_gate, exit_gate
from orchestrator.replan import replan
from orchestrator.scheduler import Scheduler
from orchestrator.domain import EngineeringSpec
from runtimes.mock_runtime import MockRuntime
from tools.approval import AutoApprovalProvider
from orchestrator.domain import ApprovalDecision


def _task(title, deps=None, **kw):
    kw.setdefault("owner_agent", "x")
    return Task(title=title, task_type=TaskType.CODE, dependencies=deps or [], **kw)


def test_graph_detects_cycle():
    g = DependencyGraph()
    a = _task("a")
    b = _task("b", deps=[a.id])
    a.dependencies.append(b.id)
    g.add_task(a)
    g.add_task(b)
    with pytest.raises(CycleError):
        g.validate()


def test_graph_ready_tasks_and_topo_order():
    g = DependencyGraph()
    a = _task("a")
    b = _task("b", deps=[a.id])
    g.add_task(a)
    g.add_task(b)
    statuses = {a.id: TaskStatus.PENDING, b.id: TaskStatus.PENDING}
    ready = g.ready_tasks(statuses)
    assert [t.id for t in ready] == [a.id]
    order = [t.id for t in g.topological_order()]
    assert order.index(a.id) < order.index(b.id)


def test_entry_and_exit_gates():
    spec = EngineeringSpec(requirement_id="r", normalized_requirement="ok")
    a = _task("a")
    b = _task("b", deps=[a.id])
    assert entry_gate(a, spec, {}).passed
    assert not entry_gate(b, spec, {a.id: TaskStatus.PENDING}).passed
    assert exit_gate(a, TaskStatus.SUCCEEDED).passed
    assert not exit_gate(a, TaskStatus.SUCCEEDED, validation_failing=True).passed


@pytest.mark.asyncio
async def test_scheduler_runs_in_dependency_order_with_parallel():
    g = DependencyGraph()
    a = _task("a")
    b = _task("b")
    c = _task("c", deps=[a.id, b.id])
    for t in (a, b, c):
        g.add_task(t)
    order: list[str] = []

    async def runner(task):
        order.append(task.title)
        return TaskStatus.SUCCEEDED

    sched = Scheduler(g)
    final = await sched.run(runner)
    assert all(s == TaskStatus.SUCCEEDED for s in final.values())
    assert order.index("c") > order.index("a")
    assert order.index("c") > order.index("b")


@pytest.mark.asyncio
async def test_scheduler_bounded_retry():
    g = DependencyGraph()
    a = _task("a")
    g.add_task(a)
    calls = {"n": 0}

    async def runner(task):
        calls["n"] += 1
        return TaskStatus.SUCCEEDED if calls["n"] > 2 else TaskStatus.FAILED

    sched = Scheduler(g, max_retry=2)
    final = await sched.run(runner)
    assert final[a.id] == TaskStatus.SUCCEEDED
    assert calls["n"] == 3  # 1 initial + 2 retries


@pytest.mark.asyncio
async def test_scheduler_marks_blocked_on_deadlock():
    g = DependencyGraph()
    a = _task("a")
    b = _task("b", deps=[a.id])
    for t in (a, b):
        g.add_task(t)

    async def runner(task):
        return TaskStatus.FAILED

    sched = Scheduler(g, max_retry=0)
    final = await sched.run(runner)
    assert final[a.id] == TaskStatus.FAILED
    assert final[b.id] == TaskStatus.BLOCKED


def test_replan_marks_downstream_stale_and_bumps_version():
    g = DependencyGraph()
    a = _task("a")
    b = _task("b", deps=[a.id])
    for t in (a, b):
        g.add_task(t)
    statuses = {a.id: TaskStatus.SUCCEEDED, b.id: TaskStatus.SUCCEEDED}
    result = replan(g, statuses, stale_task_ids=[a.id])
    assert result.new_version == 2
    assert a.id in result.stale and b.id in result.stale
    assert statuses[b.id] == TaskStatus.PENDING


def test_val002_plan_validation_detects_self_dependency():
    planner = PlannerAgent()
    t = _task("self")
    t.dependencies.append(t.id)
    result = planner.validate_plan([t])
    assert result["passed"] is False
    assert result["no_cycles"] is False


def test_val002_plan_validation_passes_for_valid_graph():
    planner = PlannerAgent()
    a = _task("a", owner_agent="architecture", risk_level=RiskLevel.HIGH, requires_human_approval=True)
    b = _task("b", deps=[a.id], owner_agent="implementation")
    result = planner.validate_plan([a, b])
    assert result["passed"] is True
    assert result["high_risk_flagged"] == [a.id]
    assert result["approvals_identified"] == [a.id]


def _engine(approval=None, test_runner=None, max_retry=2):
    return WorkflowEngine(
        runtime=MockRuntime(),
        config=EngineConfig(max_retry_attempts=max_retry, require_release_approval=False, workflow_db="./test_workflow.db"),
        approval_provider=approval or AutoApprovalProvider(),
    )


def test_greenfield_run_succeeds():
    result = _engine().run_scenario("greenfield", "Build a URL shortener with create, redirect, analytics.")
    assert result.status == WorkflowStatus.SUCCEEDED
    assert result.exit_code == 0
    assert any(e["event_type"] == "workflow_completed" for e in result.events)


def test_rejected_approval_triggers_rollback_and_safe_stop():
    approval = AutoApprovalProvider(decision=ApprovalDecision.REJECTED)
    result = _engine(approval=approval).run_scenario("greenfield", "Build a URL shortener.")
    assert result.status == WorkflowStatus.SAFE_STOPPED
    assert result.exit_code == 4
    assert any(e["event_type"] == "rollback" for e in result.events)


class _FailingRunner:
    def run(self, target=None):
        from tools.test_runner import TestResult

        return TestResult(passed=False, returncode=1, summary="1 failed", output="fail")


def test_fallback_and_safe_stop_when_tests_keep_failing():
    # Force the repair loop not to fix by exhausting attempts via a failing runner.
    engine = WorkflowEngine(
        runtime=MockRuntime(),
        config=EngineConfig(max_retry_attempts=0, require_release_approval=False, workflow_db="./test_workflow.db"),
        approval_provider=AutoApprovalProvider(),
        test_runner=_FailingRunner(),
    )
    result = engine.run_scenario("greenfield", "Build a URL shortener.")
    assert result.status == WorkflowStatus.SAFE_STOPPED
    assert result.exit_code == 3
    assert any(e["event_type"] == "fallback" for e in result.events)
    assert any(e["event_type"] == "rollback" for e in result.events)


def test_ambiguous_scenario_blocks_then_replans():
    approval = AutoApprovalProvider(decision=ApprovalDecision.APPROVED)
    result = _engine(approval=approval).run_scenario("ambiguous", "Make popular URLs faster.")
    assert any(e["event_type"] == "clarification_requested" for e in result.events)
    assert any(e["event_type"] == "replan" for e in result.events)
    assert result.status == WorkflowStatus.SUCCEEDED


def test_ambiguous_scenario_safe_stops_when_clarification_rejected():
    approval = AutoApprovalProvider(decision=ApprovalDecision.REJECTED)
    result = _engine(approval=approval).run_scenario("ambiguous", "Make popular URLs faster.")
    assert result.status == WorkflowStatus.SAFE_STOPPED
    assert result.exit_code == 2
