"""Reliability metrics computed from audit events (OBS-002, data-model.md §B9).

All values are derived from the append-only audit event stream — never hard-coded.
"""
from __future__ import annotations

from typing import Any

from orchestrator.domain import WorkflowMetrics


def compute_metrics(events: list[dict[str, Any]]) -> WorkflowMetrics:
    def of(*types: str) -> list[dict[str, Any]]:
        return [e for e in events if e.get("event_type") in types]

    task_completions = of("task_completed")
    task_success = [e for e in task_completions if e.get("status") == "succeeded"]
    retries = of("retry_started") or of("task_retry")  # modern name, back-compat fallback
    rollbacks = of("rollback")
    recoveries = of("recovery")
    human_waits = of("approval_granted", "approval_rejected")
    workflow_end = of("workflow_completed")
    replans = of("replan")
    safe_stops = of("safe_stop")
    tests = of("test_passed", "test_failed")

    total_tasks = len(task_completions)
    m = WorkflowMetrics()
    m.task_success_rate = (len(task_success) / total_tasks) if total_tasks else 0.0
    m.workflow_success_rate = 1.0 if workflow_end and workflow_end[-1].get("status") == "succeeded" else 0.0
    m.retry_count = len(retries)
    m.retry_frequency = (m.retry_count / total_tasks) if total_tasks else 0.0
    m.rollback_count = len(rollbacks)
    m.rollback_frequency = (m.rollback_count / total_tasks) if total_tasks else 0.0

    recovery_durations = [float(e.get("duration_ms") or 0) for e in recoveries]
    m.mttr_ms = (sum(recovery_durations) / len(recovery_durations)) if recovery_durations else 0.0
    m.e2e_latency_ms = float(workflow_end[-1].get("duration_ms") or 0) if workflow_end else 0.0
    m.human_wait_ms = sum(float(e.get("duration_ms") or 0) for e in human_waits)
    m.replan_count = len(replans)
    m.safe_stop_count = len(safe_stops)
    if tests:
        m.validation_pass_rate = len([e for e in tests if e.get("event_type") == "test_passed"]) / len(tests)
    task_durations = [float(e.get("duration_ms") or 0) for e in task_completions if e.get("duration_ms")]
    m.avg_task_latency_ms = (sum(task_durations) / len(task_durations)) if task_durations else 0.0
    return m
