# Phase 0 Research: Agentic Software Engineering System — URL Shortener

**Feature**: `001-url-shortener` | **Date**: 2026-08-17

This document consolidates the technical decisions for the plan. All Technical Context items are resolved; there are no remaining `NEEDS CLARIFICATION` markers (the five spec clarifications from Session 2026-08-17 removed the blocking unknowns, and the ratified constitution's Current Technical Defaults confirm them). The one intentionally-open item — URL-shortener performance targets — is deferred by design per SCN-003, not unresolved.

## D1. Implementation Language

- **Decision**: Python 3.11+.
- **Rationale**: Every code sample, interface, and the suggested project tree in the spec (§6, §14, §20) are Python; richest ecosystem for LLM/agent runtimes (ADK) within a bounded prototype effort. Confirmed by clarification Q1.
- **Alternatives considered**: TypeScript/Node (weaker ADK story), Go (more boilerplate for rapid agent prototyping). Rejected to avoid rewriting spec examples.
- **Constitution tie**: IX (simplicity), VII (extensibility).

## D2. Agent Runtime Strategy

- **Decision**: A `Runtime` adapter interface with two bindings — `adk_runtime` (default, live LLM via Google ADK) and `mock_runtime` (deterministic, used by automated tests). Selected via `config.yaml` (`runtime.provider`).
- **Rationale**: Clarification Q2 + Constitution VIII set live ADK as default while keeping determinism for tests; framework-agnosticism (VII) requires runtime independence. A single interface satisfies both without branching agent logic.
- **Alternatives considered**: Hard-coding ADK (violates VII, blocks offline tests); mock-only default (contradicts Q2/VIII and weakens the demo's realism).
- **Notes**: Live runs read credentials from local environment variables only; none committed (Constitution X, §10, §22).

## D3. Persistence

- **Decision**: SQLite for `UrlRecord` and workflow/run state; append-only JSONL files (under `audit/runs/`) for audit events. All access behind `UrlRepository`, a workflow-state repository, and an audit-writer abstraction.
- **Rationale**: Clarification Q3 + Constitution Current Technical Defaults. SQLite gives real uniqueness/index guarantees for short codes and queryable analytics; JSONL matches the append-only immutable audit requirement (OBS-001, Constitution VI/XIII). Repository abstractions preserve the substitution path (Postgres/event store) per Constitution XXI / §19.8.
- **Alternatives considered**: In-memory only (state lost on restart, fails DoD "run locally" durability expectation); SQLite for audit too (loses simple append-only immutability and easy human inspection).

## D4. Duplicate-URL / Idempotency Behavior

- **Decision**: Create always mints a new short code; identical long URLs (without custom alias) may map to multiple codes, each with independent analytics. Optional client-supplied idempotency keys are a future extension.
- **Rationale**: Clarification Q4 + Constitution Current Technical Defaults (URL Creation Behavior). Analytics are per-short-code (§13 URL-003); distinct campaigns need distinct links; simplest create contract. Documented explicitly under URL-007.
- **Alternatives considered**: Deduplicate identical URLs (couples analytics, surprises callers); flag-based reuse (adds contract surface prematurely).

## D5. Human Approval Mechanism

- **Decision**: Blocking interactive CLI prompt. The orchestrator pauses at high-impact gates, prompts approve/reject, records decision + actor + timestamp as audit events (`approval_requested`/`approval_granted`), then resumes or safe-stops.
- **Rationale**: Clarification Q5 + Constitution III/XIX. No UI is in scope (§3.2); CLI is the simplest reproducible local channel and integrates with append-only audit and the safe-stop path. Behind an approval-provider interface for future REST/web (XXI).
- **Alternatives considered**: File/config polling (higher latency, race-prone), local REST endpoint (extra server surface for no UI benefit).

## D6. URL Shortener Web Framework

- **Decision**: FastAPI + Uvicorn for the local HTTP service; `pydantic` request/response models.
- **Rationale**: Matches the suggested HTTP contracts in §13 (POST/GET/DELETE), gives automatic validation and OpenAPI generation (feeds `contracts/`), minimal boilerplate for a Python prototype.
- **Alternatives considered**: Flask (manual schema/OpenAPI), stdlib `http.server` (too low-level for reliable validation/analytics tests).

## D7. Short-Code Generation

- **Decision**: Pluggable `ShortCodeGenerator`; default emits a 6+ character Base62 (`[A-Za-z0-9]`) code (matching the `aB3x91` example), with collision detection retrying generation and a uniqueness constraint enforced at the SQLite layer.
- **Rationale**: §13 URL-001 example + §14 "short-code generation must be replaceable" + §13 URL-007 collision handling. Constitution VII (replaceable component).
- **Alternatives considered**: Monotonic counter + Base62 (predictable/enumerable), hashing the URL (collides with Q4's "always new code" and leaks equality).

## D8. Dependency Graph & Scheduling

- **Decision**: In-house typed DAG (`dependency_graph.py`) with topological readiness derivation, parallel dispatch of independent ready tasks via asyncio, synchronization barriers before dependent branches, cycle rejection (except explicitly bounded retry loops), and graph versioning on replan.
- **Rationale**: §6.5, §8 ORCH-001, Constitution II/XVI. Keeps orchestration semantics independent of any agent framework (VII) rather than delegating to an external workflow engine.
- **Alternatives considered**: LangGraph/other engine as the core (couples orchestration to a framework, violating VII; still allowed as a future runtime adapter per §19.2).

## D9. Rollback / Safe-Stop

- **Decision**: Git-checkpoint tool creates commits at safe points; rollback restores the last validated checkpoint. Safe-stop halts the run in `safe_stopped` state and emits `safe_stop` audit event awaiting human intervention.
- **Rationale**: §5 flow, §25 assumption 5 (git checkpoints as rollback mechanism), §8 bounded-retry → fallback/rollback → validate → safe-stop path. Constitution IV/XIV/XV.
- **Alternatives considered**: Custom snapshotting of the workspace (reinvents VCS), no rollback (violates DoD item 9).

## D10. Observability & Metrics

- **Decision**: Append-only JSONL audit events (schema per OBS-001) with correlation IDs; `metrics.py` computes workflow success rate, retry/rollback frequency, MTTR, and end-to-end latency per the OBS-002 definitions, separating human-wait time where practical.
- **Rationale**: OBS-001/002/003, Constitution VI/XIII; keeps agent logic independent of the observability backend (OpenTelemetry is a future swap per XXI).
- **Alternatives considered**: Structured logging only (harder to compute metrics/traceability), external telemetry backend now (out of scope, adds infra).

## D11. Testing Strategy

- **Decision**: `pytest` across three suites — `tests/orchestration/` (graph, scheduler, gates, retry, replan, rollback, safe-stop), `tests/agents/` (agent contract tests on the mock runtime), `tests/application/` (URL shortener API + reliability/failure cases). `httpx`/FastAPI test client for the app; `pytest-asyncio` for the scheduler.
- **Rationale**: §21, Constitution V/VIII; determinism from the mock runtime makes the full workflow and reliability metrics reproducible in CI without secrets.
- **Alternatives considered**: Live-LLM integration tests as the default gate (non-deterministic, needs credentials, slow) — kept as an optional, non-gating manual check.

## D12. Deferred — URL Shortener Performance Targets

- **Decision**: Do not hard-code p95 latency/throughput targets. They are supplied by the human during the SCN-003 ambiguous-requirement demo and then encoded as measurable acceptance criteria for that run.
- **Rationale**: §16 SCN-003 explicitly treats "faster"/"popular" as ambiguous terms whose measurable definitions come from the human; hard-coding would defeat the demonstration. Baseline orchestration latency is still measured and reported (OBS-002).
- **Status**: Intentionally deferred (not blocking). Revisit during `/speckit-tasks` only to add the measurement/reporting task, not a fixed threshold.
