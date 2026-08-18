# Phase 1 Data Model: Agentic Software Engineering System — URL Shortener

**Feature**: `001-url-shortener` | **Date**: 2026-08-17

Derived from spec §6 (orchestration domain), §11 (audit), and §14 (URL shortener), aligned with constitution Principles VI, XI, XVI, XX. Field types use language-neutral notation; Python maps them to `pydantic`/`dataclass` models. Persistence: SQLite (records + workflow state), append-only JSONL (audit).

## A. URL Shortener Domain (Engineering Workload — kept separate per Constitution XI)

### A1. UrlRecord

| Field | Type | Rules |
|-------|------|-------|
| `id` | string (UUID) | PK, generated. |
| `short_code` | string | Unique (DB constraint); Base62 `[A-Za-z0-9]`, length ≥ 6; custom alias also stored here and must be unique. |
| `original_url` | string | Required; must pass `UrlPolicy.validate_creation` (well-formed http/https, not pointing back into the shortener). |
| `created_at` | timestamp | Set on creation. |
| `expires_at` | timestamp \| null | Optional; when set and in the past, record is expired and must not redirect (URL-006). |
| `active` | boolean | Default true; soft-delete sets false (URL-004). |
| `click_count` | integer | Default 0; incremented on successful redirect. |
| `last_accessed_at` | timestamp \| null | Updated on successful redirect. |
| `metadata` | map \| null | Extensible analytics dimensions (must not break redirect contract). |

**Uniqueness / identity**: `short_code` is the external identity. Duplicate `original_url` submissions (no alias) intentionally create distinct records (D4/Q4, Constitution URL Creation Behavior default).

**State transitions**:
```
(create) -> active=true
active + redirect -> click_count++, last_accessed_at=now
active + DELETE -> active=false (soft delete; analytics retained)
any + now >= expires_at -> expired (redirect denied; still readable for analytics)
```

**Validation rules** (from §13/§14):
- Reject malformed URLs (URL-001).
- Reject `original_url` that resolves back into the shortener host (loop prevention).
- Custom alias: reject if already used, reserved, or contains disallowed characters.
- Expired or inactive codes → non-redirect response (URL-002/006).

## B. Orchestration Domain (Control Plane)

### B1. Requirement (§6.1)
`id`, `raw_text`, `type` ∈ {greenfield, brownfield, ambiguous, test, documentation}, `source`, `priority` ∈ {low, medium, high}, `submitted_at`.

### B2. EngineeringSpec (§6.2)
`requirement_id`, `normalized_requirement`, `goals[]`, `non_goals[]`, `assumptions[]`, `constraints[]`, `ambiguities[Ambiguity]`, `acceptance_criteria[AcceptanceCriterion]`, `risks[Risk]`, `status` ∈ {draft, blocked, approved, superseded}, `version`.

### B3. Ambiguity (§6.3)
`id`, `question`, `reason`, `blocking:boolean`, `resolution:string|null`, `resolved_by` ∈ {agent, human, policy, null}.
**Rule**: a `blocking=true` ambiguity with null resolution prevents implementation (VAL-001, Constitution I).

### B4. Task (§6.4)
`id`, `requirement_id`, `title`, `description`, `task_type` ∈ {analysis, design, code, test, documentation, validation, review, release}, `dependencies[task_id]`, `status` ∈ {pending, ready, running, blocked, succeeded, failed, skipped, rolled_back}, `risk_level` ∈ {low, medium, high}, `requires_human_approval:boolean`, `retry_policy`, `inputs[ArtifactRef]`, `outputs[ArtifactRef]`, `owner_agent`.

**State transitions**:
```
pending -> ready (all deps succeeded & entry gate passes)
ready -> running (scheduler dispatch)
running -> succeeded (exit gate passes) | failed (exit gate fails)
failed -> ready (bounded retry, retry_count < max) | rolled_back (fallback)
any -> blocked (blocking ambiguity or unmet policy)
any -> skipped (replan removes need)
```

### B5. DependencyGraph (§6.5)
`nodes[Task]`, `edges[{from, to, relationship: depends_on}]`, `version:int`.
**Rules**: task runs only when mandatory deps satisfy exit gates; independent ready tasks run in parallel; cycles rejected unless an explicitly bounded retry loop; replan bumps `version` (audited, Constitution XVI).

### B6. WorkflowState (§6.6)
`run_id`, `requirement_id`, `spec_version`, `graph_version`, `current_phase`, `status` ∈ {running, waiting_for_human, succeeded, failed, rolled_back, safe_stopped}, `task_states:map`, `decisions[Decision]`, `approvals[Approval]`, `retry_counts:map`, `artifacts[ArtifactRef]`, `metrics:WorkflowMetrics`, `created_at`, `updated_at`.
Authoritative runtime view; persisted in SQLite.

### B7. Approval
`id`, `run_id`, `task_id`, `requested_at`, `decided_at:null|timestamp`, `decision` ∈ {approved, rejected, pending}, `actor` (human identity/type), `reason`.
Captured via blocking CLI prompt (D5); each state change emits an audit event (Constitution III/XIX).

### B8. AuditEvent (§11 OBS-001) — append-only JSONL
`event_id`, `run_id`, `requirement_id`, `task_id:null`, `event_type`, `actor`, `input_refs[]`, `output_refs[]`, `status`, `timestamp`, `duration_ms:null`, `metadata:map`.
Immutable by normal workflow operations (append only, Constitution VI/XX).

### B9. WorkflowMetrics (§11 OBS-002)
Derived, not authored: `workflow_success_rate`, `task_success_rate`, `retry_count`, `retry_frequency`, `rollback_count`, `rollback_frequency`, `mttr_ms`, `e2e_latency_ms`, `human_wait_ms`. Computed from AuditEvents per the OBS-002 definitions (Constitution XIII).

## C. Repository / Provider Interfaces (persistence abstraction, §14/§19.8, Constitution VII/XXI)

```
UrlRepository:        create, find_by_code, update, deactivate, list
WorkflowStateRepo:    save(state), load(run_id), record_transition
AuditWriter:          append(event)        # JSONL, append-only
ShortCodeGenerator:   generate() -> str    # replaceable (D7)
AnalyticsRecorder:    record_redirect(code), get_analytics(code)
UrlPolicy:            validate_creation(req), validate_redirect(record)
ApprovalProvider:     request(action, context) -> Approval  # CLI now, REST later
PolicyEvaluator:      evaluate(action, context) -> {ALLOW|DENY|REQUIRES_APPROVAL|SAFE_STOP}
Runtime:              run(agent, context, task) -> AgentResult  # ADK | mock
```

## D. Entity Relationships

```
Requirement 1─1 EngineeringSpec 1─* Ambiguity
EngineeringSpec 1─* Task ──(edges)── DependencyGraph
WorkflowState 1─* Task(states) , 1─* Approval , 1─* Decision , 1─* AuditEvent
UrlRecord (engineering workload output; independent of orchestration domain — Constitution XI)
```
