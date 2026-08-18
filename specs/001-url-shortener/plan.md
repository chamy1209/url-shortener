# Implementation Plan: Agentic Software Engineering System — URL Shortener

**Branch**: `001-url-shortener` | **Date**: 2026-08-17 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/001-url-shortener/spec.md`

## Summary

Build a local, framework-agnostic **agentic software engineering system** that transforms a software requirement into a reviewable engineering outcome through a stateful, non-linear, governed orchestration model. The system is exercised against an engineering workload: a **URL shortener service** (create, redirect, analytics, expiration, deactivation, health) with reliability behaviors.

Technical approach (from clarifications + spec + constitution): implement in **Python**, with the orchestrator driving an explicit dependency graph of typed tasks executed by specialized agents. Agents run through a **runtime adapter** whose default binding is a **live LLM via Google ADK**, with a **deterministic mock runtime** used for automated tests. Durable state uses **SQLite** (URL records + workflow state) and **append-only JSONL** (audit events), all behind repository abstractions. Human approval of high-impact actions is captured via a **blocking interactive CLI prompt** and recorded in the audit lineage. The URL shortener is exposed as a local HTTP service and kept fully independent from the orchestration engine (control-plane vs. workload separation).

## Technical Context

**Language/Version**: Python 3.11+

**Primary Dependencies**:
- Orchestrator: standard library (asyncio, dataclasses), an in-house graph model, `pyyaml` (policies/config), `pydantic` (typed models/validation).
- Runtime adapter: Google ADK SDK (default live binding) behind a `Runtime` interface; a bundled deterministic mock runtime for tests.
- URL shortener service: FastAPI + Uvicorn (local HTTP), `pydantic` request/response models.
- Persistence: `sqlite3` (stdlib) behind repository interfaces; JSONL via stdlib for audit.
- Git checkpoints: local `git` invoked as a tool for rollback.

**Storage**: SQLite database for `UrlRecord` and workflow/run state; append-only JSONL files under `audit/runs/` for audit events. All access via repository abstractions (swappable to Postgres/event store later per Constitution XXI).

**Testing**: `pytest` (+ `pytest-asyncio`, `httpx` test client). Deterministic mock runtime enables full-workflow orchestration tests without network/secrets (Constitution VIII).

**Target Platform**: Local developer machine (Windows/macOS/Linux). CLI entry point drives orchestration; URL shortener runs as a local HTTP server (default `http://localhost:8000`).

**Project Type**: Multi-package single repository — (1) `orchestrator/` engine, (2) `agents/` + `runtimes/` + `tools/` + `policies/`, (3) `app/url_shortener/` engineering workload. No frontend/UI.

**Performance Goals**: Intentionally deferred for the URL shortener (per SCN-003 the concrete p95 latency/throughput target is supplied by the human during the ambiguous-requirement demo, not hard-coded). Prototype baseline: local redirect responds well under human-perceptible latency; orchestration latency is measured and reported, not gated.

**Constraints**: Runs fully locally end-to-end; no secrets committed (live-LLM credentials supplied via local env only); achievable within a bounded prototype effort; fail-closed on uncertain/unsafe operations; append-only immutable audit.

**Scale/Scope**: Prototype scale — single-user local execution, three required demonstration scenarios (greenfield, brownfield, ambiguous), ~12 specialized agents, single-node SQLite/JSONL state.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

The project constitution `.specify/memory/constitution.md` is **ratified (v1.0.0, 2026-08-17)**. This plan is evaluated against its Core Principles (I–X, mandatory now) and Enterprise Principles (XI–XXI, extension-oriented). Per Principle IX (Engineering Simplicity), enterprise principles are satisfied via abstractions/extension points, **not** by building production infrastructure now.

### Initial Gate (pre-Phase 0)

| Constitution Principle | Plan compliance |
|------------------------|-----------------|
| I. Specification-Driven Development | Work derives from approved `spec.md`; ambiguities resolved via clarifications; measurable acceptance criteria in §23; spec versioned in-repo. |
| II. Explicit Agentic Orchestration | `dependency_graph.py` + `scheduler.py` + `gates.py` + `replan.py`; engine separate from agents; state/dependency-driven. |
| III. Controlled Agent Autonomy | `tools/approval.py` blocking CLI gate for high-impact actions; per-agent permissions (see contracts + §XVIII mapping). |
| IV. Safe Failure Handling | Bounded retry (`retry_policy`, config `max_retry_attempts`), fallback/rollback/safe-stop paths; no infinite retry. |
| V. Validation Before Completion | VAL-001..004 enforced; release-ready blocked while mandatory validation fails (`agents/release.py`). |
| VI. Traceability & Decision Lineage | Append-only JSONL audit (`tools/audit.py`) with run/correlation IDs; decisions record actor/action/rationale/timestamp/refs. |
| VII. Modular & Extensible Architecture | Runtime, repository, approval, audit, tool-registry, policy-evaluator interfaces; no coupling to one vendor/store. |
| VIII. Live Runtime + Deterministic Testing | `runtimes/base.py` with `adk_runtime` (default) + `mock_runtime` (tests); shared contract. |
| IX. Engineering Simplicity | Local process, SQLite, JSONL, CLI approval; no Kafka/K8s/Redis/cloud. |
| X. Secure Engineering | No committed secrets (env-only creds); URL/input validation (`app/url_shortener/policy.py`); least-privilege tools; policy failures fail-closed. |

**Enterprise principles (architecture must support future extension):** XI (control-plane/workload split — `app/` isolated from `orchestrator/`), XII (policies as YAML in `policies/`), XIII (observability via `metrics.py`, backend-agnostic), XIV (per-dependency failure strategy), XV (git-checkpoint change isolation), XVI (spec/graph versioning), XVII (agent contracts in `contracts/runtime-adapter.md`), XVIII (least-privilege agent matrix), XIX (human accountability recorded), XX (reproducibility via audit), XXI (extension points documented, not built).

**Initial Gate Result**: PASS — no violations; Complexity Tracking not required.

### Post-Design Re-check (after Phase 1)

Re-evaluated after generating `data-model.md`, `contracts/`, and `quickstart.md`:

- Data model keeps URL workload (`UrlRecord`) separate from orchestration domain (XI). ✅
- Contracts define the runtime adapter, CLI/approval, and URL HTTP surface behind interfaces (VII, VIII, XVII). ✅
- No production infrastructure introduced to satisfy enterprise principles (IX, XXI). ✅
- Approval, audit, retry, rollback, safe-stop all represented as contracts/state, not hard-coded prompt order (II, III, IV, VI). ✅

**Post-Design Gate Result**: PASS — design introduces no new violations.

## Project Structure

### Documentation (this feature)

```text
specs/001-url-shortener/
├── plan.md              # This file (/speckit-plan output)
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/           # Phase 1 output
│   ├── url-shortener-openapi.yaml   # URL shortener HTTP contract
│   ├── runtime-adapter.md           # Agent runtime + agent contracts
│   └── orchestrator-cli.md          # CLI command + human-approval contract
└── tasks.md             # Phase 2 output (/speckit-tasks — NOT created here)
```

### Source Code (repository root)

```text
orchestrator/
├── engine.py            # Run lifecycle, phase transitions
├── scheduler.py         # Ready-task derivation, parallel dispatch, synchronization
├── dependency_graph.py  # Typed DAG, cycle detection, versioning
├── gates.py             # Entry/exit gate evaluation
├── replan.py            # Dynamic replanning + graph version bump
├── state.py             # WorkflowState + persistence (SQLite repo)
└── metrics.py           # Success/retry/rollback/MTTR/E2E latency (OBS-002)

agents/
├── base.py              # EngineeringAgent contract, AgentResult
├── requirement.py       # Normalization + ambiguity detection
├── planner.py           # Task decomposition + dependency graph
├── architecture.py      # Design reasoning
├── codebase.py          # Brownfield impact analysis
├── security.py          # Policy/guardrail evaluation
├── implementation.py    # Code generation into app/
├── testing.py           # Test generation/execution
├── review.py            # Validation/review
├── repair.py            # Failure diagnosis + bounded repair
├── documentation.py     # Docs generation
└── release.py           # Release-readiness validation + summary

runtimes/
├── base.py              # Runtime interface (adapter contract)
├── adk_runtime.py       # Default live LLM binding (ADK)
└── mock_runtime.py      # Deterministic runtime for tests

tools/
├── registry.py          # Tool registration/dispatch
├── repository.py        # UrlRepository + workflow-state repo (SQLite)
├── audit.py             # Append-only JSONL audit writer
├── approval.py          # Blocking interactive CLI approval prompt
├── test_runner.py       # Runs app + orchestrator tests
└── git_checkpoint.py    # Git-based rollback checkpoints

policies/
├── security.yaml
├── compliance.yaml
├── change-control.yaml
├── command-execution.yaml
├── approval.yaml
└── validation.yaml

app/
└── url_shortener/
    ├── api.py           # FastAPI app: create/redirect/analytics/delete/health
    ├── models.py        # UrlRecord + request/response models
    ├── repository.py    # UrlRepository impl (SQLite)
    ├── generator.py     # ShortCodeGenerator (replaceable)
    ├── analytics.py     # AnalyticsRecorder (abstracted)
    ├── policy.py        # UrlPolicy (validate creation/redirect)
    └── service.py       # Application service wiring

cli.py                   # Orchestrator entry point (run scenarios, approvals)
config.yaml              # Runtime/model/workflow/persistence config
audit/runs/              # JSONL audit output (gitignored content)

tests/
├── orchestration/       # Graph, scheduler, gates, retry, replan, rollback, safe-stop
├── agents/              # Agent contract tests (mock runtime)
└── application/         # URL shortener API + reliability tests
```

**Structure Decision**: Multi-package single repository matching the spec's suggested structure (§20) and the constitution's control-plane/workload separation (XI). It splits into an orchestration core, an agent/runtime/tool/policy layer, and an independent `app/url_shortener/` workload. This keeps the orchestration engine framework-agnostic and decoupled from the engineering workload while remaining runnable locally end-to-end. A one-day prototype may temporarily co-locate modules provided these interface boundaries are preserved.

## Complexity Tracking

> No constitution violations to justify. The repository/runtime/policy abstractions are mandated directly by the constitution (Principles VII, XI, XII, XXI) and the spec's Extension Points (§19), not introduced speculatively.
