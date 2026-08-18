"""TaskExecutor: the async runner the Scheduler calls for every graph node.

For each task it enforces the real control plane (Constitution II/III/IV/XII/XVIII):
    entry gate -> policy evaluation -> human approval (if required) -> run agent via the
    runtime -> (testing: bounded real repair/retry) -> record decision lineage + audit +
    durable state -> exit gate.

The engine inspects the flags this executor sets (approval_rejected, tests_failed,
policy_denied, policy_safe_stop) to choose fallback / rollback / safe-stop afterwards.
"""
from __future__ import annotations

import time
from typing import Optional

from orchestrator.dependency_graph import DependencyGraph
from orchestrator.domain import (
    Approval,
    ApprovalDecision,
    EngineeringSpec,
    PolicyOutcome,
    RiskLevel,
    Task,
    TaskStatus,
    TaskType,
    WorkflowStatus,
)
from orchestrator.gates import entry_gate, exit_gate
from orchestrator.lineage import record_agent_result
from tools.approval import ApprovalRequest

# Map an owner agent to the policy action it performs (for policy evaluation).
_ACTION_FOR = {
    "implementation": "modify_code",
    "repair": "modify_code",
    "testing": "run_tests",
    "release": "release_transition",
    "architecture": "generate_analysis",
    "security": "generate_analysis",
    "codebase": "inspect_repo",
    "documentation": "generate_analysis",
    "review": "generate_analysis",
}


class TaskExecutor:
    def __init__(
        self,
        *,
        runtime,
        registry,
        context,
        audit,
        state,
        state_repo,
        policy,
        approval,
        lineage,
        config,
        graph: DependencyGraph,
        run_id: str,
    ) -> None:
        self.runtime = runtime
        self.registry = registry
        self.context = context
        self.audit = audit
        self.state = state
        self.state_repo = state_repo
        self.policy = policy
        self.approval = approval
        self.lineage = lineage
        self.config = config
        self.graph = graph
        self.run_id = run_id
        self.statuses: dict[str, TaskStatus] = {}  # bound to scheduler.statuses by engine

    # ---- helpers ----
    @property
    def spec(self) -> Optional[EngineeringSpec]:
        return self.context.shared.get("spec")

    def _set_status(self, task: Task, status: TaskStatus) -> None:
        prev = self.state.task_states.get(task.id)
        self.state.set_task_status(task.id, status)
        self.state_repo.record_transition(self.run_id, task.id, prev, status)

    def _agent_metadata(self, owner: str, result) -> dict:
        if owner == "codebase":
            return self.context.shared.get("impact", {})
        if owner in ("implementation", "repair"):
            return {"changes": self.context.shared.get("produced_changes", [])}
        return dict(result.payload) if result.payload else {}

    def _request_approval(self, task: Task, action: str, risk: str, reason: str, scope: list[str]) -> Approval:
        self.state.status = WorkflowStatus.WAITING_FOR_HUMAN
        self.state_repo.save(self.state)
        self.audit.append(
            "approval_requested", actor="engine", task_id=task.id,
            metadata={"action": action, "risk": risk, "scope": scope, "reason": reason},
        )
        started = time.perf_counter()
        approval = self.approval.request(
            ApprovalRequest(
                run_id=self.run_id, task_id=task.id, agent=task.owner_agent,
                action=action, risk_level=risk, scope=scope, policy_finding=reason, rationale=reason,
            )
        )
        waited_ms = (time.perf_counter() - started) * 1000
        self.state.approvals.append(approval)
        granted = approval.decision == ApprovalDecision.APPROVED
        self.audit.append(
            "approval_granted" if granted else "approval_rejected",
            actor=approval.actor, status=approval.decision.value, task_id=task.id, duration_ms=waited_ms,
        )
        self.state.status = WorkflowStatus.RUNNING
        return approval

    # ---- the scheduler runner ----
    async def run_task(self, task: Task) -> TaskStatus:
        owner = task.owner_agent
        self.audit.append("task_ready", actor="scheduler", task_id=task.id, metadata={"title": task.title, "owner": owner})
        self._set_status(task, TaskStatus.RUNNING)
        self.audit.append("task_started", actor="engine", task_id=task.id, metadata={"owner": owner})

        # 1. Entry gate (blocking ambiguity + dependency satisfaction).
        gate = entry_gate(task, self.spec, self.statuses) if self.spec else None
        if gate is not None and not gate.passed:
            self.audit.append("gate_blocked", actor="engine", status="blocked", task_id=task.id, metadata={"reason": gate.reason})
            self._set_status(task, TaskStatus.BLOCKED)
            return TaskStatus.BLOCKED

        # 2. Policy evaluation.
        agent = self.registry.get(owner)
        action = _ACTION_FOR.get(owner, "generate_analysis")
        decision = self.policy.evaluate(action, {"autonomy_level": agent.autonomy_level})
        self.audit.append(
            "policy_evaluated", actor="policy", status=decision.outcome.value, task_id=task.id,
            metadata={"action": action, "rule": decision.rule, "reason": decision.reason},
        )
        if decision.outcome == PolicyOutcome.DENY:
            self.context.shared["policy_denied"] = f"{owner}:{action}"
            self._set_status(task, TaskStatus.FAILED)
            self.audit.append("task_completed", actor=owner, status="failed", task_id=task.id, metadata={"reason": "policy DENY"})
            return TaskStatus.FAILED
        if decision.outcome == PolicyOutcome.SAFE_STOP:
            self.context.shared["policy_safe_stop"] = f"{owner}:{action}"
            self._set_status(task, TaskStatus.FAILED)
            self.audit.append("task_completed", actor=owner, status="failed", task_id=task.id, metadata={"reason": "policy SAFE_STOP"})
            return TaskStatus.FAILED

        # 3. Human approval when required (policy REQUIRES_APPROVAL, high-risk task, or release).
        needs_release_approval = owner == "release" and self.config.require_release_approval
        if decision.outcome == PolicyOutcome.REQUIRES_APPROVAL or task.requires_human_approval or needs_release_approval:
            scope = [self.context.shared.get("workspace", self.context.workspace_root)]
            approval = self._request_approval(task, action, task.risk_level.value, decision.reason or f"{action} requires approval", scope)
            if approval.decision != ApprovalDecision.APPROVED:
                if owner == "release":
                    self.context.shared["release_rejected"] = True
                else:
                    self.context.shared["approval_rejected"] = owner
                self._set_status(task, TaskStatus.FAILED)
                self.audit.append("task_completed", actor=owner, status="rejected", task_id=task.id)
                return TaskStatus.FAILED

        # 4. Execute (testing node runs a real bounded repair/retry loop).
        if owner == "testing":
            return await self._run_testing(task, agent)

        if owner == "implementation":
            self.audit.append("implementation_started", actor=owner, task_id=task.id)
        result = self.runtime.run(agent, self.context, task)

        if owner == "implementation":
            for ch in result.produced_changes:
                self.audit.append(
                    "file_created" if ch.change_type == "create" else "file_modified",
                    actor=owner, task_id=task.id, metadata={"path": ch.path, "operation": ch.change_type},
                )

        record_agent_result(
            lineage=self.lineage, audit=self.audit, state=self.state, run_id=self.run_id,
            agent=owner, result=result, spec_version=getattr(self.spec, "version", 1), graph_version=self.graph.version,
        )
        status = TaskStatus.SUCCEEDED if result.status == "succeeded" else TaskStatus.FAILED
        exit_result = exit_gate(task, status, validation_failing=(result.validation is not None and not result.validation.passed and result.status != "succeeded"))
        final = TaskStatus.SUCCEEDED if exit_result.passed else TaskStatus.FAILED
        self._set_status(task, final)
        self.audit.append("task_completed", actor=owner, status=result.status, task_id=task.id, metadata=self._agent_metadata(owner, result))
        self.state_repo.save(self.state)
        return final

    async def _run_testing(self, task: Task, testing_agent) -> TaskStatus:
        self.audit.append("test_started", actor="testing", task_id=task.id)
        result = self.runtime.run(testing_agent, self.context, task)
        self.audit.append("test_passed" if result.status == "succeeded" else "test_failed", actor="testing", status=result.status, task_id=task.id, metadata=self.context.shared.get("test_result", {}))
        record_agent_result(lineage=self.lineage, audit=self.audit, state=self.state, run_id=self.run_id, agent="testing", result=result, spec_version=getattr(self.spec, "version", 1), graph_version=self.graph.version)

        attempts = 0
        max_attempts = self.config.max_retry_attempts
        while result.status == "failed" and attempts < max_attempts:
            attempts += 1
            self.state.status = WorkflowStatus.RETRYING
            self.state.retry_counts[task.id] = attempts
            self.state_repo.save(self.state)
            self.audit.append("failure_analyzed", actor="repair", task_id=task.id, metadata=self.context.shared.get("test_result", {}))
            self.audit.append("retry_started", actor="engine", task_id=task.id, metadata={"attempt": attempts})
            self.audit.append("task_retry", actor="engine", task_id=task.id, metadata={"attempt": attempts})  # metrics back-compat

            repair_task = Task(title="repair", task_type=TaskType.CODE, owner_agent="repair", risk_level=RiskLevel.MEDIUM)
            repair_agent = self.registry.get("repair")
            repair_result = self.runtime.run(repair_agent, self.context, repair_task)
            record_agent_result(lineage=self.lineage, audit=self.audit, state=self.state, run_id=self.run_id, agent="repair", result=repair_result, spec_version=getattr(self.spec, "version", 1), graph_version=self.graph.version)

            if repair_result.status == "needs_approval":
                # Low-confidence diagnosis -> route to human instead of speculative change.
                self.audit.append("fallback", actor="engine", status="route_to_human", task_id=task.id, metadata={"reason": "low-confidence repair"})
                break
            if repair_result.status != "succeeded":
                self.audit.append("repair_applied", actor="repair", status="failed", task_id=task.id)
                break
            self.audit.append("repair_applied", actor="repair", status="succeeded", task_id=task.id, metadata={"diagnosis": self.context.shared.get("last_repair_diagnosis", {})})

            self.audit.append("test_started", actor="testing", task_id=task.id, metadata={"retry": attempts})
            result = self.runtime.run(testing_agent, self.context, task)
            self.audit.append("test_passed" if result.status == "succeeded" else "test_failed", actor="testing", status=result.status, task_id=task.id, metadata=self.context.shared.get("test_result", {}))

        self.state.status = WorkflowStatus.RUNNING
        if result.status != "succeeded":
            self.context.shared["tests_failed"] = True
            self._set_status(task, TaskStatus.FAILED)
            self.audit.append("task_completed", actor="testing", status="failed", task_id=task.id)
            self.state_repo.save(self.state)
            return TaskStatus.FAILED
        self._set_status(task, TaskStatus.SUCCEEDED)
        self.audit.append("task_completed", actor="testing", status="succeeded", task_id=task.id, metadata={"retries": attempts})
        self.state_repo.save(self.state)
        return TaskStatus.SUCCEEDED
