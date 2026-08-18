"""Metrics computation tests (OBS-002, T054 support)."""
from __future__ import annotations

from orchestrator.metrics import compute_metrics


def test_compute_metrics_success_run():
    events = [
        {"event_type": "workflow_started", "duration_ms": None},
        {"event_type": "task_completed", "status": "succeeded", "duration_ms": None},
        {"event_type": "task_completed", "status": "succeeded", "duration_ms": None},
        {"event_type": "approval_granted", "duration_ms": 0.0},
        {"event_type": "workflow_completed", "status": "succeeded", "duration_ms": 12.5},
    ]
    m = compute_metrics(events)
    assert m.workflow_success_rate == 1.0
    assert m.task_success_rate == 1.0
    assert m.e2e_latency_ms == 12.5
    assert m.human_wait_ms == 0.0


def test_compute_metrics_counts_retry_rollback_and_mttr():
    events = [
        {"event_type": "task_completed", "status": "failed", "duration_ms": None},
        {"event_type": "task_retry", "duration_ms": None},
        {"event_type": "rollback", "duration_ms": None},
        {"event_type": "recovery", "duration_ms": 40.0},
        {"event_type": "workflow_completed", "status": "safe_stopped", "duration_ms": 50.0},
    ]
    m = compute_metrics(events)
    assert m.retry_count == 1
    assert m.rollback_count == 1
    assert m.mttr_ms == 40.0
    assert m.workflow_success_rate == 0.0
