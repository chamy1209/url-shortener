# Reliability Metrics & Audit Lineage

The system emits an immutable append-only JSONL audit event stream per run (OBS-001) and
computes reliability metrics from it (OBS-002). No agent depends on a specific
observability backend (Constitution XIII) — metrics are derived from the event log, so a
future OpenTelemetry/centralized backend is a drop-in extension (Constitution XXI).

## Audit lineage

Each run writes `audit/runs/<run_id>.jsonl`. Every event records:
`event_id, run_id, requirement_id, task_id, event_type, actor, status, input_refs,
output_refs, duration_ms, timestamp, metadata`. Secret-like keys are redacted
(Constitution X). Events are append-only and never mutated (Constitution VI/XX).

Reconstruct the decision lineage for a run:

```bash
$ python cli.py replay --run <run_id>
=== Lineage for run <run_id> ===
2026-08-17T…  workflow_started        engine
2026-08-17T…  task_completed          requirement    succeeded
2026-08-17T…  task_completed          planner        succeeded
2026-08-17T…  approval_granted        auto           approved
2026-08-17T…  task_completed          implementation succeeded
2026-08-17T…  task_completed          testing        succeeded
2026-08-17T…  task_completed          release        succeeded
2026-08-17T…  workflow_completed      engine         succeeded
```

Show raw events (optionally just the tail):

```bash
$ python cli.py audit --run <run_id> --tail 5
{"event_id": "…", "event_type": "task_completed", "actor": "testing", "status": "succeeded", …}
```

## Reliability metrics

```bash
$ python cli.py metrics --run <run_id>
{
  "workflow_success_rate": 1.0,
  "task_success_rate": 1.0,
  "retry_count": 0,
  "retry_frequency": 0.0,
  "rollback_count": 0,
  "rollback_frequency": 0.0,
  "mttr_ms": 0.0,
  "e2e_latency_ms": 12.4,
  "human_wait_ms": 0.0
}
```

Metric definitions (computed by `orchestrator/metrics.py`):

| Metric | Meaning |
|--------|---------|
| `workflow_success_rate` | 1.0 if the run completed `succeeded`, else 0.0 |
| `task_success_rate` | succeeded task_completed events / all task_completed events |
| `retry_count` / `retry_frequency` | `task_retry` events, absolute and per task |
| `rollback_count` / `rollback_frequency` | `rollback` events, absolute and per task |
| `mttr_ms` | mean duration of `recovery` events (mean time to recovery) |
| `e2e_latency_ms` | end-to-end run duration from `workflow_completed` |
| `human_wait_ms` | cumulative approval wait time |

A failed/safe-stopped run surfaces the `fallback`, `rollback`, and `safe_stop` events in
the same stream, so reliability behavior is fully traceable and reproducible.
