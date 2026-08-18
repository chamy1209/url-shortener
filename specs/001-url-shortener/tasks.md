---

description: "Task list for Agentic Software Engineering System — URL Shortener"
---

# Tasks: Agentic Software Engineering System — URL Shortener

**Input**: Design documents from `specs/001-url-shortener/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md, `.specify/memory/constitution.md` (v1.0.0)

**Tests**: INCLUDED — the spec mandates test coverage (§21 Testing Strategy, §23 acceptance, VAL-003) and the constitution requires deterministic testing (Principle V, VIII).

**Organization**: Tasks are grouped by user story. User stories map to the three required demonstration scenarios (§16), which are independently testable increments:

- **US1 = SCN-001 Greenfield (P1, MVP)** — build the base URL shortener via the agentic workflow.
- **US2 = SCN-002 Brownfield (P2)** — add optional expiration to the existing shortener via brownfield reasoning.
- **US3 = SCN-003 Ambiguous (P3)** — handle "make popular URLs faster" via ambiguity detection, clarification, and replanning.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: US1 / US2 / US3 (user-story phase tasks only)
- Exact file paths are included in each task.

## Path Conventions

Multi-package single repository (per plan.md): `orchestrator/`, `agents/`, `runtimes/`, `tools/`, `policies/`, `app/url_shortener/`, `specs/`, `audit/runs/`, `tests/`, plus `cli.py` and `config.yaml` at repo root.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and basic structure

- [X] T001 Create the multi-package repository structure per plan.md (`orchestrator/`, `agents/`, `runtimes/`, `tools/`, `policies/`, `app/url_shortener/`, `specs/{greenfield,brownfield,ambiguous}/`, `audit/runs/`, `tests/{orchestration,agents,application}/`)
- [X] T002 Initialize the Python 3.11 project in `pyproject.toml` with dependencies (fastapi, uvicorn, pydantic, pyyaml, google-adk) and dev dependencies (pytest, pytest-asyncio, httpx)
- [X] T003 [P] Configure linting/formatting (ruff + black) and pytest settings in `pyproject.toml`
- [X] T004 [P] Create `config.yaml` with `workflow` (max_retry_attempts, require_release_approval, parallel_execution_enabled), `runtime.provider: adk`, `models`, `workspace`, `audit`, `policies`, and `autonomy_levels` (LOW/MEDIUM/HIGH with `allowed` and `approval_required` actions) sections per spec §22 and ORCH-012
- [X] T005 [P] Add `.gitignore` excluding `audit/runs/` content, `.venv/`, `*.db`, and any local secret/env files (Constitution X)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: The reusable agentic control plane that ALL user stories exercise (Constitution II, VII, XI)

**⚠️ CRITICAL**: No user story (scenario) work can begin until this phase is complete

### Orchestration domain, graph & engine

- [X] T006 [P] Implement shared orchestration domain models and enums (Requirement, EngineeringSpec, Ambiguity, Task, Decision, Approval, ArtifactRef, WorkflowMetrics, AcceptanceCriterion, Risk, RetryPolicy) in `orchestrator/domain.py` per data-model.md §B and spec §6/§8
- [X] T007 [P] Implement the typed DependencyGraph (cycle detection, versioning, ready-task derivation) in `orchestrator/dependency_graph.py` per data-model.md §B5
- [X] T008 [P] Implement entry/exit gate evaluation in `orchestrator/gates.py` (ORCH-002)
- [X] T009 Implement WorkflowState and its SQLite persistence (WorkflowStateRepo: save/load/record_transition) in `orchestrator/state.py` (depends on T006)
- [X] T010 Implement the scheduler (parallel dispatch, synchronization barriers, bounded-retry hook) in `orchestrator/scheduler.py` (depends on T007, T008)
- [X] T011 Implement dynamic replanning (graph version bump, stale-task marking) in `orchestrator/replan.py` (depends on T007, T009)
- [X] T012 [P] Implement reliability metrics (success rate, retry/rollback frequency, MTTR, E2E latency, human-wait) in `orchestrator/metrics.py` per OBS-002 (depends on T006)
- [X] T013 Implement the workflow engine (run lifecycle, phase transitions, safe-stop) with an explicit **fallback** step distinct from rollback — on a non-recoverable primary action, apply the configured fallback (route-to-human review, or skip an optional/non-mandatory step while preserving mandatory validation) before escalating to rollback or safe-stop — in `orchestrator/engine.py` per ORCH-008/ORCH-009/ORCH-010 (depends on T009, T010, T011)

### Runtime adapter (Constitution VIII)

- [X] T014 [P] Define the Runtime interface plus AgentContext and AgentResult in `runtimes/base.py` per contracts/runtime-adapter.md §1–§3
- [X] T015 [P] Implement the deterministic mock runtime in `runtimes/mock_runtime.py` (depends on T014)
- [X] T016 [P] Implement the ADK live runtime adapter (env-var credentials only) in `runtimes/adk_runtime.py` (depends on T014)

### Tools & policies

- [X] T017 [P] Implement the tool registry in `tools/registry.py`
- [X] T018 [P] Implement the append-only JSONL AuditWriter in `tools/audit.py` per data-model.md §B8 (OBS-001)
- [X] T019 [P] Implement the blocking CLI ApprovalProvider in `tools/approval.py` per contracts/orchestrator-cli.md §2
- [X] T020 [P] Implement the git checkpoint/rollback tool in `tools/git_checkpoint.py` (Constitution XV)
- [X] T021 [P] Implement the test-runner tool in `tools/test_runner.py`
- [X] T022 [P] Implement the PolicyEvaluator (returns ALLOW/DENY/REQUIRES_APPROVAL/SAFE_STOP) loading `policies/*.yaml`, and enforce the configured `autonomy_levels` (LOW/MEDIUM/HIGH) from `config.yaml` so each agent action is checked against its permitted/approval-required set, in `tools/policy.py` per Constitution XII and ORCH-012
- [X] T023 [P] Author policy files (security, compliance, change-control, command-execution, approval, validation, autonomy) in `policies/*.yaml` per spec §10, including the autonomy-boundary rules referenced by ORCH-012

### Agents (Constitution XVII, XVIII)

- [X] T024 [P] Implement the EngineeringAgent base, AgentResult handling, and least-privilege `allowed_tools` — mapped to the `autonomy_levels` (LOW/MEDIUM/HIGH) so each agent's capabilities are constrained by its configured level — in `agents/base.py` per contracts/runtime-adapter.md §4–§5 and ORCH-012
- [X] T025 [P] Implement the requirement and planner agents in `agents/requirement.py` and `agents/planner.py`; the planner MUST emit a **VAL-002 plan-validation** result verifying the dependency graph is valid with no accidental cycles, every task has an assigned owner_agent, high-risk tasks are flagged, and required approvals are identified (depends on T024)
- [X] T026 [P] Implement the architecture and codebase agents in `agents/architecture.py` and `agents/codebase.py` (depends on T024)
- [X] T027 [P] Implement the security, review, and release agents in `agents/security.py`, `agents/review.py`, `agents/release.py` (depends on T024)
- [X] T028 [P] Implement the implementation, testing, repair, and documentation agents in `agents/implementation.py`, `agents/testing.py`, `agents/repair.py`, `agents/documentation.py` (depends on T024)

### CLI & foundational tests

- [X] T029 Implement the orchestrator CLI (`run`, `status`, `metrics`, `audit`, `replay`, `--runtime`) in `cli.py` per contracts/orchestrator-cli.md §1 (depends on T013, T017, T019)
- [X] T030 [P] Orchestration tests for graph, entry/exit gates, scheduler, bounded retry, **fallback (ORCH-008)**, **VAL-002 plan-validation gate**, replan, rollback, and safe-stop in `tests/orchestration/` using the mock runtime
- [X] T031 [P] Agent contract tests (structured outputs + least-privilege enforcement) in `tests/agents/` using the mock runtime

**Checkpoint**: Control plane ready — scenario user stories can now begin.

---

## Phase 3: User Story 1 — Greenfield: build the URL shortener (Priority: P1) 🎯 MVP

**Goal**: Drive the agentic workflow through SCN-001 to produce a working URL shortener with create, redirect, analytics, delete, and health (spec §13 URL-001..005, §16 SCN-001).

**Independent Test**: Run `python cli.py run --scenario greenfield --runtime mock`; observe normalization → acceptance criteria → decomposition → dependency graph → execution → tests → documentation → final summary; then exercise the running service per quickstart.md (create → redirect → analytics).

### Tests for User Story 1

- [X] T032 [P] [US1] Contract test for create/redirect/analytics/health against `contracts/url-shortener-openapi.yaml` in `tests/application/test_api_contract.py`
- [X] T033 [P] [US1] Integration test for the greenfield scenario run (decomposition + orchestration + validation) in `tests/orchestration/test_scn_greenfield.py`
- [X] T042 [P] [US1] Reliability tests (invalid URL rejected, duplicate URL → new code, short-code collision retry, persistence-failure handling) in `tests/application/test_reliability.py`

### Implementation for User Story 1

- [X] T034 [P] [US1] Implement UrlRecord plus request/response models in `app/url_shortener/models.py` per data-model.md §A1
- [X] T035 [P] [US1] Implement the Base62 ShortCodeGenerator with collision retry in `app/url_shortener/generator.py` per research.md D7
- [X] T036 [US1] Implement the SQLite UrlRepository (unique `short_code` constraint, create/find_by_code/update/deactivate/list) in `app/url_shortener/repository.py` (depends on T034)
- [X] T037 [US1] Implement the AnalyticsRecorder (record_redirect increments click_count/last_accessed_at; get_analytics) in `app/url_shortener/analytics.py` (depends on T036)
- [X] T038 [US1] Implement UrlPolicy (validate_creation: reject malformed and self-referential URLs; validate_redirect) in `app/url_shortener/policy.py` (depends on T034)
- [X] T039 [US1] Implement the application service wiring in `app/url_shortener/service.py` — create always mints a NEW short code per request (research.md D4) (depends on T036, T037, T038)
- [X] T040 [US1] Implement the FastAPI endpoints (POST /api/urls, GET /{short_code}, GET /api/urls/{short_code}/analytics, DELETE /api/urls/{short_code}, GET /health) in `app/url_shortener/api.py` (depends on T039)
- [X] T041 [US1] Add the greenfield requirement input and measurable acceptance criteria in `specs/greenfield/requirement.md` and register the scenario in `cli.py` (depends on T029)

**Checkpoint**: MVP — the URL shortener runs end-to-end and the greenfield scenario is demonstrable.

---

## Phase 4: User Story 2 — Brownfield: add optional expiration (Priority: P2)

**Goal**: Drive SCN-002 to add optional URL expiration to the existing shortener using brownfield reasoning (impact analysis, safe change plan, regression tests) per spec §13 URL-006, §15, §16 SCN-002.

**Independent Test**: Run `python cli.py run --scenario brownfield --runtime mock`; observe codebase impact classification (modify / review-only / unaffected) and a change plan before mutation; then verify an expired code returns a non-redirect (410) while analytics are retained.

### Tests for User Story 2

- [X] T043 [P] [US2] Integration test for the brownfield scenario (impact analysis + safe change plan + regression) in `tests/orchestration/test_scn_brownfield.py`
- [X] T044 [P] [US2] Regression and expiration tests (expired → non-redirect 410, analytics retained after expiry, non-expired still redirects) in `tests/application/test_expiration.py`

### Implementation for User Story 2

- [X] T045 [US2] Enforce expiration state logic on UrlRecord (`expires_at` evaluation, expired vs active) in `app/url_shortener/models.py`
- [X] T046 [US2] Add expiration enforcement to `validate_redirect` in `app/url_shortener/policy.py` (depends on T045)
- [X] T047 [US2] Return a non-redirect (410) for expired/inactive codes in `app/url_shortener/service.py` and `app/url_shortener/api.py` (depends on T046)
- [X] T048 [US2] Implement brownfield impact classification behavior (impacted modules/files/data flows, review-only vs unaffected) in `agents/codebase.py` and add the brownfield requirement input in `specs/brownfield/requirement.md`
- [X] T049 [US2] Wire change isolation for the brownfield run — git checkpoint before mutation and rollback on rejection — via `tools/git_checkpoint.py` in the engine flow (Constitution XV)

**Checkpoint**: US1 and US2 both work independently; expiration added without breaking core redirect.

---

## Phase 5: User Story 3 — Ambiguous: make popular URLs faster (Priority: P3)

**Goal**: Drive SCN-003 to detect that "popular" and "faster" lack measurable definitions, block the requirement, request human clarification, update the spec, replan, and only then implement per spec §16 SCN-003.

**Independent Test**: Run `python cli.py run --scenario ambiguous --runtime mock`; observe the requirement marked blocked, clarification questions generated, human-supplied measurable definitions, spec update, replan, and execution proceeding only when acceptance criteria are measurable.

### Tests for User Story 3

- [X] T050 [P] [US3] Integration test for the ambiguous scenario (blocked → clarify → replan → proceed; no implementation while blocking ambiguity remains) in `tests/orchestration/test_scn_ambiguous.py`

### Implementation for User Story 3

- [X] T051 [US3] Implement ambiguity detection for vague terms (e.g., "popular", "faster") with blocking behavior in `agents/requirement.py` (VAL-001, Constitution I)
- [X] T052 [US3] Wire human clarification through the CLI ApprovalProvider, apply the resolved definitions to the spec, and trigger replanning in `orchestrator/replan.py` / `orchestrator/engine.py` (depends on T051)
- [X] T053 [US3] Implement a caching layer behind an interface (no API contract change) in `app/url_shortener/cache.py` and integrate it in `app/url_shortener/service.py`
- [X] T054 [US3] Implement redirect-latency measurement and popularity metrics reporting (threshold values supplied by the human, not hard-coded) in `app/url_shortener/analytics.py` and `orchestrator/metrics.py` per research.md D12
- [X] T055 [US3] Add the ambiguous requirement input and captured measurable acceptance criteria in `specs/ambiguous/requirement.md`

**Checkpoint**: All three scenarios are independently demonstrable.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Improvements and deliverables spanning all user stories (spec §12, §18, §23)

- [X] T056 [P] Write `README.md` with architecture overview (components, orchestration model, control flow, key decisions), setup instructions, testing approach, and limitations/trade-offs
- [X] T057 [P] Implement the final engineering summary generator (plan, rationale, artifacts, risks, trade-offs, validation results, assumptions, limitations) in `agents/release.py` with audit output per spec §18
- [X] T058 [P] Security hardening pass — no committed secrets, env-var credentials, input validation, tool least-privilege, log redaction — per Constitution X and spec §10
- [X] T059 Run the `quickstart.md` end-to-end validation (full `pytest` suite, all three scenarios, and governance/observability checks) and record results
- [X] T060 [P] Add reliability-metrics and audit-lineage reporting docs with sample `cli.py metrics` / `cli.py audit` output in `docs/`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately.
- **Foundational (Phase 2)**: Depends on Setup — BLOCKS all user stories.
- **User Stories (Phase 3–5)**: All depend on Foundational completion.
  - US1 (P1) has no dependency on US2/US3.
  - US2 (P2) operates on the shortener produced in US1 (needs a baseline app to modify).
  - US3 (P3) operates on the shortener baseline (US1); independent of US2.
- **Polish (Phase 6)**: Depends on all targeted user stories being complete.

### User Story Dependencies

- **US1 (Greenfield, P1)**: Foundational only — the MVP.
- **US2 (Brownfield, P2)**: Requires the US1 application baseline to enhance; independently testable once present.
- **US3 (Ambiguous, P3)**: Requires the US1 application baseline; independent of US2; independently testable.

### Within Each User Story

- Tests are written first and expected to FAIL before implementation (Constitution V, VIII).
- Models → repository → services → endpoints → scenario wiring.
- Story complete and validated before moving to the next priority.

### Parallel Opportunities

- Setup: T003, T004, T005 in parallel.
- Foundational: T006/T007/T008/T012 in parallel; T014→(T015,T016) in parallel; tools T017–T023 in parallel; agents T024→(T025–T028) in parallel; tests T030/T031 in parallel.
- US1: tests T032/T033/T042 in parallel; models T034/T035 in parallel.
- US2: T043/T044 in parallel.
- Polish: T056/T057/T058/T060 in parallel.

---

## Parallel Example: User Story 1

```bash
# Launch all US1 tests together (expected to fail first):
Task: "Contract test in tests/application/test_api_contract.py"
Task: "Greenfield scenario integration test in tests/orchestration/test_scn_greenfield.py"
Task: "Reliability tests in tests/application/test_reliability.py"

# Launch independent US1 models together:
Task: "UrlRecord + models in app/url_shortener/models.py"
Task: "ShortCodeGenerator in app/url_shortener/generator.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 only)

1. Complete Phase 1 (Setup).
2. Complete Phase 2 (Foundational control plane) — CRITICAL, blocks all stories.
3. Complete Phase 3 (US1 Greenfield).
4. **STOP and VALIDATE**: run the greenfield scenario and exercise the live service per quickstart.md.
5. Demo the MVP.

### Incremental Delivery

1. Setup + Foundational → control plane ready.
2. US1 → validate → demo (MVP: working shortener produced by the agentic workflow).
3. US2 → validate brownfield expiration → demo.
4. US3 → validate ambiguous-requirement handling → demo.
5. Polish → README, final summary, security, quickstart validation.

### Parallel Team Strategy

Once Foundational is done, US1 must land first (it produces the app baseline). US2 and US3 can then proceed in parallel on that baseline by different developers, since each is independently testable and touches largely distinct concerns (expiration vs. caching/ambiguity).

---

## Notes

- [P] = different files, no dependency on incomplete tasks.
- [Story] labels (US1/US2/US3) map tasks to the required demonstration scenarios for traceability (Constitution VI, XX).
- Verify tests fail before implementing (Constitution V).
- Create a git checkpoint before high-impact mutation and commit after each task or logical group (Constitution XV).
- Every run carries a unique `run_id`; audit events are append-only (Constitution VI).
- Stop at any checkpoint to validate a story independently.

