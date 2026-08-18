"""Workflow engine: graph-driven orchestration of the real agentic lifecycle.

Requirement normalization + ambiguity handling and plan validation run first; the planner
then builds an explicit DependencyGraph which the Scheduler executes wave-by-wave through
the TaskExecutor (entry/exit gates, policy, approval, real agent side-effects, bounded
repair/retry, decision lineage, audit, durable state). After the graph settles the engine
decides the terminal outcome: success, fallback+rollback+safe-stop, or safe-stop.

Recovery behaviors (ORCH-008/009/010): fallback escalates without weakening mandatory
validation; rollback restores a git checkpoint; safe-stop halts in a durable state.
"""
from __future__ import annotations

import asyncio
import os
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Optional

from agents.requirement import RequirementAgent
from agents.planner import PlannerAgent
from agents.workspace_templates import SHORTENER_CORRECT, TEST_GREENFIELD
from orchestrator.agent_registry import AgentRegistry
from orchestrator.dependency_graph import DependencyGraph
from orchestrator.executor import TaskExecutor
from orchestrator.lineage import DecisionLineageRepo, record_agent_result
from orchestrator.metrics import compute_metrics
from orchestrator.scheduler import Scheduler
from orchestrator.domain import (
    RetryPolicy,
    RiskLevel,
    SpecStatus,
    Task,
    TaskStatus,
    TaskType,
    WorkflowStatus,
)
from orchestrator.state import WorkflowState, WorkflowStateRepo
from runtimes.base import AgentContext, AgentResult
from tools.approval import ApprovalRequest, AutoApprovalProvider
from tools.audit import AuditWriter
from tools.git_checkpoint import GitCheckpointTool
from tools.policy import PolicyEvaluator
from tools.repository_write import ProposedChange, RepositoryWriteTool
from tools.test_runner import TestRunner


@dataclass
class EngineConfig:
    max_retry_attempts: int = 2
    require_release_approval: bool = True
    audit_dir: str = "./audit/runs"
    workflow_db: str = "./workflow.db"
    repo_root: str = "."
    policies_dir: str = "./policies"
    runs_dir: str = "./.runs"
    parallel_execution: bool = True
    init_workspace_git: bool = True
    inject_bug: bool = False  # test-only: emit a buggy implementation to exercise real repair
    autonomy_levels: dict[str, Any] = field(default_factory=dict)


@dataclass
class RunResult:
    run_id: str
    status: WorkflowStatus
    exit_code: int
    summary: dict[str, Any] = field(default_factory=dict)
    events: list[dict[str, Any]] = field(default_factory=list)


class WorkflowEngine:
    def __init__(
        self,
        runtime,
        config: Optional[EngineConfig] = None,
        approval_provider=None,
        state_repo: Optional[WorkflowStateRepo] = None,
        test_runner=None,
        policy_evaluator: Optional[PolicyEvaluator] = None,
    ) -> None:
        self.runtime = runtime
        self.config = config or EngineConfig()
        self.approval = approval_provider or AutoApprovalProvider()
        self.state_repo = state_repo or WorkflowStateRepo(self.config.workflow_db)
        self.lineage = DecisionLineageRepo(self.config.workflow_db)
        self.test_runner = test_runner
        self.policy = policy_evaluator or self._load_policy()

    def _load_policy(self) -> PolicyEvaluator:
        try:
            return PolicyEvaluator.load(self.config.policies_dir, autonomy_levels=self.config.autonomy_levels)
        except Exception:
            return PolicyEvaluator(autonomy_levels=self.config.autonomy_levels)

    def _run_agent(self, agent, context: AgentContext, task: Task) -> AgentResult:
        return self.runtime.run(agent, context, task)

    # ------------------------------------------------------------------
    def run_scenario(self, scenario: str, requirement_text: str, kind: str | None = None) -> RunResult:
        run_id = str(uuid.uuid4())
        audit = AuditWriter(run_id, self.config.audit_dir)
        state = WorkflowState(run_id=run_id, requirement_id=run_id)
        started = time.perf_counter()
        # "mode" drives brownfield-vs-greenfield engineering behavior independently of the
        # scenario label, so free-form ("custom") requirements route through the same graph.
        mode = kind or ("brownfield" if scenario == "brownfield" else "greenfield")
        context = AgentContext(
            run_id=run_id,
            requirement_id=run_id,
            scenario=scenario,
            shared={
                "requirement_text": requirement_text,
                "mode": mode,
                "max_repair_attempts": self.config.max_retry_attempts,
                "inject_bug": self.config.inject_bug,
            },
        )
        audit.append("workflow_started", actor="engine", metadata={"scenario": scenario, "mode": mode})
        audit.append("requirement_received", actor="engine", metadata={"text": requirement_text})

        # --- Phase 1: requirement normalization + ambiguity ---
        state.current_phase = "requirement"
        self.state_repo.save(state)
        req_task = Task(title="normalize", task_type=TaskType.ANALYSIS, owner_agent="requirement")
        req_result = self._run_agent(RequirementAgent(), context, req_task)
        record_agent_result(lineage=self.lineage, audit=audit, state=state, run_id=run_id, agent="requirement", result=req_result, spec_version=1, graph_version=1)

        if req_result.status == "blocked":
            audit.append("ambiguity_detected", actor="requirement", metadata={"ambiguities": req_result.payload.get("ambiguities", [])})
            if not self._clarify_and_replan(context, audit, req_result, state):
                return self._finalize(run_id, state, audit, WorkflowStatus.SAFE_STOPPED, 2, started, context)
        audit.append("requirement_normalized", actor="requirement", status="succeeded")
        spec = context.shared.get("spec")
        audit.append("spec_approved", actor="engine", metadata={"spec_version": getattr(spec, "version", 1)})

        # --- Phase 2: planner builds the real dependency graph + VAL-002 gate ---
        state.current_phase = "planning"
        graph = self._build_graph(scenario, context)
        context.shared["planned_tasks"] = list(graph.nodes.values())
        plan_result = self._run_agent(PlannerAgent(), context, Task(title="plan", task_type=TaskType.VALIDATION, owner_agent="planner"))
        record_agent_result(lineage=self.lineage, audit=audit, state=state, run_id=run_id, agent="planner", result=plan_result, spec_version=getattr(spec, "version", 1), graph_version=graph.version)
        audit.append("task_completed", actor="planner", status=plan_result.status, metadata=context.shared.get("plan_validation", {}))
        if plan_result.status != "succeeded":
            return self._finalize(run_id, state, audit, WorkflowStatus.SAFE_STOPPED, 2, started, context)
        state.graph_version = graph.version
        audit.append("graph_created", actor="engine", metadata={"nodes": [t.owner_agent for t in graph.nodes.values()], "edges": len(graph.edges)})

        # --- Phase 3: engineering workspace + real write tool + checkpoint ---
        checkpoint = self._prepare_workspace(scenario, context, audit)

        # --- Phase 4: scheduler executes the graph through the real control plane ---
        state.current_phase = "execution"
        self.state_repo.save(state)
        final_statuses = self._execute_graph(graph, context, audit, state, run_id)
        for tid, st in final_statuses.items():
            state.set_task_status(tid, st)

        # --- Phase 5: terminal outcome decision ---
        return self._decide_outcome(scenario, context, audit, state, run_id, started, checkpoint, final_statuses)

    # ------------------------------------------------------------------
    def _build_graph(self, scenario: str, context: AgentContext) -> DependencyGraph:
        g = DependencyGraph()
        arch = Task(title="architecture design", task_type=TaskType.DESIGN, owner_agent="architecture")
        sec = Task(title="security policy evaluation", task_type=TaskType.REVIEW, owner_agent="security")
        g.add_task(arch)
        g.add_task(sec)
        pre_impl = [arch.id, sec.id]
        if context.shared.get("mode") == "brownfield":
            context.shared["brownfield_feature"] = "expiration"
            cb = Task(title="brownfield impact analysis", task_type=TaskType.ANALYSIS, owner_agent="codebase")
            g.add_task(cb)
            pre_impl.append(cb.id)
        impl = Task(
            title="implementation", task_type=TaskType.CODE, owner_agent="implementation",
            risk_level=RiskLevel.HIGH, requires_human_approval=True, dependencies=pre_impl,
            retry_policy=RetryPolicy(retryable=False),
        )
        g.add_task(impl)
        testing = Task(title="testing", task_type=TaskType.TEST, owner_agent="testing", dependencies=[impl.id], retry_policy=RetryPolicy(retryable=False))
        docs = Task(title="documentation", task_type=TaskType.DOCUMENTATION, owner_agent="documentation", dependencies=[impl.id])
        g.add_task(testing)
        g.add_task(docs)
        review = Task(title="review", task_type=TaskType.REVIEW, owner_agent="review", dependencies=[testing.id, docs.id])
        g.add_task(review)
        release = Task(title="release", task_type=TaskType.RELEASE, owner_agent="release", dependencies=[review.id])
        g.add_task(release)
        g.validate()
        return g

    def _prepare_workspace(self, scenario: str, context: AgentContext, audit: AuditWriter):
        workspace = os.path.abspath(os.path.join(self.config.runs_dir, context.run_id, "workspace"))
        writer = RepositoryWriteTool(workspace)
        context.shared["workspace"] = workspace
        context.shared["repo_write"] = writer
        # Brownfield: seed the pre-existing application so implementation performs a real modify.
        if context.shared.get("mode") == "brownfield":
            writer.apply_changes([
                ProposedChange(path="shortener.py", operation="create", content=SHORTENER_CORRECT, reason="seed existing app"),
                ProposedChange(path="test_shortener.py", operation="create", content=TEST_GREENFIELD, reason="seed existing tests"),
            ])
            audit.append("workspace_seeded", actor="engine", metadata={"files": ["shortener.py", "test_shortener.py"]})
        # Real test runner bound to the workspace (never a default-pass stub).
        if self.test_runner is None:
            context.shared["test_runner"] = TestRunner(repo_root=workspace)
        else:
            context.shared["test_runner"] = self.test_runner
        # Git checkpoint on the isolated workspace (init allowed for ephemeral runs only).
        git = GitCheckpointTool(repo_root=workspace)
        if self.config.init_workspace_git:
            git.init_repo()
        checkpoint = git.checkpoint(f"pre-mutation-{context.run_id[:8]}")
        context.shared["git"] = git
        audit.append("checkpoint_created", actor="engine", status="committed" if checkpoint.committed else "recorded", metadata={"label": checkpoint.label})
        return checkpoint

    def _execute_graph(self, graph, context, audit, state, run_id) -> dict[str, TaskStatus]:
        registry = AgentRegistry(
            test_runner=context.shared.get("test_runner"),
            test_target="test_shortener.py",
            policy_evaluator=self.policy,
        )

        executor = TaskExecutor(
            runtime=self.runtime, registry=registry, context=context, audit=audit,
            state=state, state_repo=self.state_repo, policy=self.policy, approval=self.approval,
            lineage=self.lineage, config=self.config, graph=graph, run_id=run_id,
        )

        def on_wave_start(ready):
            if len(ready) > 1:
                audit.append("parallel_group_started", actor="scheduler", metadata={"tasks": [t.owner_agent for t in ready]})

        def on_wave_end(ready):
            if len(ready) > 1:
                audit.append("parallel_group_synchronized", actor="scheduler", metadata={"tasks": [t.owner_agent for t in ready]})

        scheduler = Scheduler(
            graph, parallel=self.config.parallel_execution, max_retry=0,
            on_wave_start=on_wave_start, on_wave_end=on_wave_end,
        )
        executor.statuses = scheduler.statuses
        return asyncio.run(scheduler.run(executor.run_task))

    def _decide_outcome(self, scenario, context, audit, state, run_id, started, checkpoint, statuses) -> RunResult:
        # Rejected implementation approval -> rollback + safe-stop (exit 4).
        if context.shared.get("approval_rejected"):
            self._rollback(context, audit, "implementation approval rejected")
            return self._finalize(run_id, state, audit, WorkflowStatus.SAFE_STOPPED, 4, started, context)
        # Policy DENY prevented implementation -> safe-stop (exit 2).
        if context.shared.get("policy_denied"):
            audit.append("safe_stop", actor="engine", status="policy_denied", metadata={"action": context.shared["policy_denied"]})
            return self._finalize(run_id, state, audit, WorkflowStatus.SAFE_STOPPED, 2, started, context)
        if context.shared.get("policy_safe_stop"):
            audit.append("safe_stop", actor="engine", status="policy_safe_stop", metadata={"action": context.shared["policy_safe_stop"]})
            return self._finalize(run_id, state, audit, WorkflowStatus.SAFE_STOPPED, 2, started, context)
        # Tests failed after bounded repair/retry -> fallback + rollback + safe-stop (exit 3).
        if context.shared.get("tests_failed"):
            audit.append("fallback", actor="engine", status="route_to_human", metadata={"reason": "tests failing after bounded retry"})
            recovered_at = time.perf_counter()
            self._rollback(context, audit, "tests failing after fallback")
            audit.append("recovery", actor="engine", duration_ms=(time.perf_counter() - recovered_at) * 1000)
            return self._finalize(run_id, state, audit, WorkflowStatus.SAFE_STOPPED, 3, started, context)
        # Release approval rejected -> safe-stop (exit 4).
        if context.shared.get("release_rejected"):
            audit.append("safe_stop", actor="engine", status="release_rejected")
            return self._finalize(run_id, state, audit, WorkflowStatus.SAFE_STOPPED, 4, started, context)
        # Any blocked/failed task without a specific reason -> safe-stop (exit 2).
        if any(s in (TaskStatus.FAILED, TaskStatus.BLOCKED) for s in statuses.values()):
            audit.append("safe_stop", actor="engine", status="incomplete_graph", metadata={"statuses": {k: v.value for k, v in statuses.items()}})
            return self._finalize(run_id, state, audit, WorkflowStatus.SAFE_STOPPED, 2, started, context)
        # Release readiness gate (VAL-004).
        if context.shared.get("release_ready"):
            audit.append("release_ready", actor="release", status="succeeded")
            return self._finalize(run_id, state, audit, WorkflowStatus.SUCCEEDED, 0, started, context)
        return self._finalize(run_id, state, audit, WorkflowStatus.SAFE_STOPPED, 2, started, context)

    # ---- recovery helpers ----
    def _rollback(self, context, audit: AuditWriter, reason: str) -> None:
        state_git = context.shared.get("git")
        audit.append("rollback_started", actor="engine", metadata={"reason": reason})
        did = False
        if state_git is not None:
            cp = state_git.last_good()
            did = state_git.rollback(cp) if cp else False
        audit.append("rollback", actor="engine", status="restored" if did else "recorded", metadata={"reason": reason})
        audit.append("rollback_completed", actor="engine", status="restored" if did else "unavailable")

    def _clarify_and_replan(self, context, audit: AuditWriter, req_result: AgentResult, state) -> bool:
        """SCN-003: request human clarification, apply measurable definitions, replan."""
        questions = req_result.payload.get("ambiguities", [])
        audit.append("clarification_requested", actor="engine", metadata={"questions": questions})
        state.status = WorkflowStatus.WAITING_FOR_HUMAN
        self.state_repo.save(state)
        approval = self.approval.request(
            ApprovalRequest(run_id=context.run_id, task_id="clarify", agent="requirement", action="resolve_ambiguity", risk_level="medium", rationale="; ".join(questions))
        )
        if approval.decision.value != "approved":
            audit.append("approval_rejected", actor=approval.actor, status="rejected", task_id="clarify")
            return False
        audit.append("human_clarification_received", actor=approval.actor, status="approved")
        state.status = WorkflowStatus.REPLANNING
        self.state_repo.save(state)
        spec = context.shared.get("spec")
        if spec is not None:
            for amb in spec.ambiguities:
                amb.resolution = context.shared.get("resolution", "measurable definition supplied by human")
                amb.resolved_by = "human"
            spec.status = SpecStatus.APPROVED
            spec.version += 1
            state.spec_version = spec.version
        audit.append("replan", actor="engine", metadata={"spec_version": getattr(spec, "version", 1)})
        state.status = WorkflowStatus.RUNNING
        return True

    def _finalize(self, run_id, state, audit, status, exit_code, started, context) -> RunResult:
        if status == WorkflowStatus.SAFE_STOPPED:
            audit.append("safe_stop", actor="engine", status="safe_stopped")
        state.status = status
        state.current_phase = "completed" if status == WorkflowStatus.SUCCEEDED else "halted"
        audit.append(
            "workflow_completed", actor="engine",
            status="succeeded" if status == WorkflowStatus.SUCCEEDED else status.value,
            duration_ms=(time.perf_counter() - started) * 1000,
        )
        # Metrics derived from the real audit event stream.
        events = audit.read_all()
        state.metrics = compute_metrics(events)
        state.metrics.e2e_latency_ms = (time.perf_counter() - started) * 1000
        self.state_repo.save(state)
        return RunResult(
            run_id=run_id,
            status=status,
            exit_code=exit_code,
            summary=context.shared.get("engineering_summary", {}),
            events=events,
        )
