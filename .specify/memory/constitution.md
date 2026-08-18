<!--
Sync Impact Report
- Version change: (template / unratified) → 1.0.0
- Ratification: Initial adoption of the Agentic Software Engineering System constitution.
- Modified principles: All placeholder principles replaced with concrete principles.
- Added sections:
    Core Engineering Principles (I–X)
    Enterprise Engineering Principles (XI–XXI)
    Constitution Enforcement
    Current Technical Defaults
    Governance
- Removed sections: Placeholder template sections (SECTION_2/3, example principles).
- Templates requiring updates:
    .specify/templates/plan-template.md ✅ compatible (Constitution Check gate references this file)
    .specify/templates/spec-template.md ✅ compatible (no org-specific language required)
    .specify/templates/tasks-template.md ✅ compatible
- Follow-up TODOs: none
-->

# Agentic Software Engineering System Constitution

This constitution governs all work across specification, planning, architecture and
design, implementation, testing, validation, review, documentation, release readiness,
agent orchestration, governance, and observability. It is intentionally generic and
reusable for any agentic software engineering learning project.

It defines two levels of principles:

- **Core Engineering Principles (I–X)** — mandatory for the current implementation.
- **Enterprise Engineering Principles (XI–XXI)** — production-oriented principles that
  keep the architecture extensible without forcing unnecessary complexity into the
  initial implementation.

The current implementation MUST NOT be over-engineered merely to satisfy enterprise
principles. Each requirement is classified as one of: capability that **MUST exist now**,
architecture that **MUST support future extension**, or production capability that
**MAY be implemented later**.

---

## Core Engineering Principles

### I. Specification-Driven Development

All meaningful implementation work MUST begin from an explicit specification. The system
MUST: normalize requirements before implementation; identify ambiguities; identify
assumptions and constraints; define measurable acceptance criteria; block implementation
when unresolved ambiguity materially affects correctness or safety; treat the approved
specification as the source of truth for implementation and validation; update the
specification when material requirements change; and perform impact analysis when upstream
specification changes affect downstream work. Specification artifacts SHOULD be versioned
where practical.

### II. Explicit Agentic Orchestration

The system MUST NOT rely on a simple linear sequence of prompts. The orchestration layer
MUST support: explicit dependency graphs; task dependencies; entry gates; exit gates;
sequential execution; parallel execution; synchronization; stateful execution;
cross-stage context preservation; decision lineage; and dynamic replanning. The
orchestration engine MUST remain logically separate from individual agent
implementations. Workflow behavior MUST be driven by task state and dependencies rather
than hard-coded prompt order wherever practical.

### III. Controlled Agent Autonomy

Agents MAY perform autonomous multi-step work only within explicitly defined boundaries.
Every agent MUST have clear permissions and responsibilities. High-impact actions MUST
require human approval. High-impact actions MAY include: material codebase mutation;
destructive operations; rollback; policy exceptions; major scope changes;
release-readiness transitions; and execution of potentially destructive commands. The
initial implementation MAY use an interactive CLI approval mechanism. The approval
mechanism MUST: pause workflow execution; explain the requested action; show relevant
risk/context; require explicit approval or rejection; record the actor and decision;
resume only after approval; and transition safely when rejected.

### IV. Safe Failure Handling

Automated workflows MUST fail safely. The orchestration system MUST support: bounded
retries; explicit retry limits; failure classification; failure analysis; fallback
behavior; rollback; and safe-stop behavior. Infinite retry loops are PROHIBITED. When
automated recovery is unsuccessful or unsafe, the workflow MUST stop and surface the
reason for human review. Failures MUST NOT silently reduce required validation or bypass
mandatory policies.

### V. Validation Before Completion

Generated code or artifacts are NOT considered complete solely because generation
succeeded. Validation MUST use appropriate combinations of: acceptance-criteria
validation; unit tests; integration tests; regression tests; policy checks; security
validation; architecture/review checks; and output verification. A workflow MUST NOT be
marked release-ready while mandatory validation is failing. Validation failures MUST
either: trigger bounded remediation; trigger replanning; trigger rollback; or result in a
safe stop.

### VI. Traceability and Decision Lineage

Every significant workflow action MUST be traceable. At minimum, the system SHOULD
preserve relationships between: requirement; specification version; plan; task; agent;
human action; decision; rationale; produced artifact; test result; policy decision;
approval; retry; replan; rollback; and final outcome. Audit events SHOULD be
append-oriented. Each workflow execution SHOULD use a unique correlation or run
identifier. Important decisions MUST record: actor; action; rationale; timestamp;
relevant input references; and relevant output references.

### VII. Modular and Extensible Architecture

Core business orchestration logic MUST NOT be tightly coupled to: one LLM vendor; one
agent framework; one storage engine; one audit backend; one approval interface; or one
engineering workload. Abstractions MUST be used where they provide meaningful
extensibility. Recommended boundaries include: agent runtime interface; model-provider
interface where needed; repository interface; approval provider; audit/event sink; tool
registry; and policy evaluator. A specific runtime MAY be selected as the default
implementation, but orchestration semantics MUST remain independent from that runtime.

### VIII. Live Agent Runtime and Deterministic Testing

The real agentic workflow MAY use a live LLM-backed agent runtime. The current default
runtime MAY use Google ADK or another compatible runtime. Automated tests MUST NOT rely
exclusively on nondeterministic model behavior. Deterministic or mocked implementations
MUST be provided where necessary to test: dependency scheduling; workflow state;
entry/exit gates; approval behavior; retry behavior; fallback; rollback; safe-stop;
replanning; synchronization; and policy enforcement. Live and deterministic runtimes
SHOULD conform to common logical contracts wherever practical.

### IX. Engineering Simplicity

The simplest implementation that satisfies the actual requirement MUST be preferred. For
the initial implementation, simple local components are acceptable — for example: local
process execution; SQLite for application records; JSONL for append-oriented audit events;
CLI-based human approvals; local test execution; and a local repository/workspace.
Distributed infrastructure MUST NOT be introduced unless it solves a current problem.
Components such as Kafka, Kubernetes, Redis, cloud orchestration, distributed databases,
or complex event platforms MUST NOT be introduced solely to make the architecture appear
more advanced. When such capabilities may be useful later, define an extension point,
document the production evolution, and keep the current implementation simple.

### X. Secure Engineering

Security MUST be incorporated throughout the lifecycle. At minimum: secrets MUST NOT be
committed to source control; credentials MUST come from environment variables or approved
configuration mechanisms; user input MUST be validated; malformed or unsafe URLs MUST be
rejected where appropriate; destructive commands MUST require explicit authorization;
agents MUST only use tools permitted for their role; policy failures MUST NOT be silently
bypassed; logs MUST avoid exposing secrets; and generated changes MUST remain within
approved scope. Least privilege MUST be applied to agents and tools.

---

## Enterprise Engineering Principles

These principles guide future evolution while avoiding unnecessary complexity in the
initial implementation. They define architecture that MUST support future extension and
production capabilities that MAY be implemented later.

### XI. Separation of Control Plane and Engineering Workload

The agentic engineering system MUST be treated as a reusable control plane. Any
application (such as a URL-shortener) MUST be treated as an engineering workload.
Workload-specific behavior MUST NOT be embedded inside: the orchestration engine;
scheduler; state machine; policy engine; runtime adapter; or audit subsystem. The system
MUST allow additional engineering workspaces or repositories to be attached later without
redesigning the orchestration core.

### XII. Policy as Configuration

Security, compliance, approval, change-control, and validation rules SHOULD be
externalized from agent prompts where practical. Configurable policies MUST be preferred
over hard-coded decisions. Policy evaluation SHOULD produce explicit outcomes such as
`ALLOW`, `DENY`, `REQUIRES_APPROVAL`, and `SAFE_STOP`. Agents MUST NOT override
deterministic policy outcomes unless an explicit human-authorized exception process
exists. Policies SHOULD be independently maintainable and versionable where practical.

### XIII. Observability by Design

Observability MUST be part of the architecture rather than added after implementation.
Structured information SHOULD be captured for: workflow executions; task executions;
agent executions; tool invocations; human approvals; failures; retries; fallbacks;
replanning; rollback; safe-stop; and validation. Reliability metrics MUST be trackable,
including: success rate; retry count; retry frequency; rollback count; rollback frequency;
mean time to recovery; and end-to-end workflow latency. Additional useful metrics MAY
include: task latency; agent latency; validation pass rate; approval wait time; replanning
frequency; and safe-stop frequency. The initial implementation MAY calculate these metrics
locally. The architecture MUST support future integration with centralized observability
systems such as OpenTelemetry, metrics platforms, centralized logs, distributed tracing,
and workflow dashboards. No agent MUST depend directly on a specific observability backend.

### XIV. Resilience and Recoverability

Every external dependency SHOULD have a defined failure strategy. Where applicable, define:
timeout; retry policy; retryable errors; non-retryable errors; fallback; checkpoint;
rollback; and safe-stop. Automated recovery MUST remain bounded. The system MUST prefer
controlled recovery or safe-stop over uncontrolled continuation.

### XV. Change Isolation

Agent-generated changes MUST remain scoped to the approved requirement. Where practical:
isolate changes in a branch or dedicated workspace; establish a checkpoint before
significant mutation; detect unrelated file changes; prevent unauthorized scope expansion;
and identify stale downstream work when upstream artifacts change. Rollback MUST restore a
known-good state. Uncontrolled manual reversal MUST NOT be relied upon as the primary
recovery mechanism.

### XVI. Versioned Engineering Context

Important engineering artifacts SHOULD be versioned where appropriate — for example:
specification; dependency graph; architecture decisions; policies; and execution plan.
Tasks and outputs SHOULD record which version they were produced against. When an upstream
artifact changes, the system SHOULD: detect the change; determine downstream impact; mark
affected work stale or blocked; revise the plan; increment relevant versions; request
approval if required; and re-execute only affected work where practical.

### XVII. Contract-Based Agent Design

Each agent MUST expose a clear logical contract. The contract SHOULD define:
responsibility; allowed inputs; expected outputs; allowed tools; permission boundaries;
validation expectations; failure behavior; and escalation behavior. Structured outputs
MUST be preferred for machine-to-machine orchestration. Agents SHOULD be replaceable
without requiring major workflow redesign.

### XVIII. Least Privilege for Agents and Tools

Agents MUST receive only the capabilities required for their responsibilities. Illustrative
boundaries:

- **Analysis Agent** — MAY read specifications, inspect repository content, and generate
  analysis. MUST NOT modify production code.
- **Implementation Agent** — MAY modify approved files, create approved files, and run
  allowed build/test commands. MUST NOT modify unrelated areas or bypass approval
  requirements.
- **Validation Agent** — MAY inspect implementation, run tests, and evaluate acceptance
  criteria. MUST NOT silently rewrite application code unless explicitly routed through a
  repair workflow.
- **Release-Readiness Agent** — MAY inspect validation, verify gates, and produce readiness
  status. MUST NOT override failed mandatory validation.

### XIX. Human Accountability

AI agents MAY analyze, recommend, plan, generate, modify, test, review, and validate.
Humans retain responsibility for: high-impact approvals; material requirement
interpretation; policy exceptions; final quality decisions; and final acceptance where
configured. Automation MUST make human responsibility visible and traceable.

### XX. Reproducibility

A completed workflow MUST retain enough information to understand how the final outcome was
reached. Where practical, preserve: original requirement; normalized specification;
specification version; plan; dependency graph; graph version; decisions; approvals;
relevant agent outputs; tool activity; changed artifacts; validation results; retries;
fallback activity; replanning; rollback; and final summary. A future engineer MUST be able
to inspect the history and determine what happened without depending solely on transient
chat context.

### XXI. Production Evolution Without Overengineering

When a production-oriented capability is not required now, the system MUST: create a clean
abstraction or extension point; document how it can evolve; and use a lightweight
implementation initially. Illustrative evolution paths:

- **Persistence** — Initial: SQLite, local files. Future: PostgreSQL, managed database,
  distributed workflow store.
- **Audit** — Initial: append-only JSONL. Future: centralized event store, audit database,
  log platform.
- **Human Approval** — Initial: interactive CLI. Future: REST approval API, web interface,
  enterprise workflow integration.
- **Agent Runtime** — Initial: local live ADK runtime. Future: distributed agent execution,
  managed runtime, multiple runtime providers.
- **Observability** — Initial: local structured events, calculated metrics. Future:
  OpenTelemetry, dashboards, centralized monitoring, alerting.
- **Deployment** — Initial: local execution. Future: containerized deployment, automated
  delivery pipeline, cloud runtime.

The future production version MUST NOT be implemented merely to prove extensibility.

---

## Constitution Enforcement

The constitution MUST be checked during specification, planning, implementation, and
validation. Every generated implementation plan MUST answer:

- Is the work consistent with the approved specification?
- Are material ambiguities resolved?
- Are acceptance criteria measurable?
- Is the dependency graph explicit?
- Are entry and exit gates defined?
- Are sequential and parallel paths modeled appropriately?
- Are synchronization requirements clear?
- Are agent autonomy boundaries respected?
- Are required human approval points identified?
- Are retry limits defined where failure recovery is possible?
- Are fallback, rollback, and safe-stop behaviors defined where relevant?
- Are security and policy requirements respected?
- Is validation defined before implementation is considered complete?
- Is decision lineage preserved?
- Does the design remain modular and extensible?
- Is the implementation appropriately simple for the current need?
- Are future enterprise capabilities represented through extension points rather than
  unnecessary current complexity?

If a proposed design or implementation violates the constitution, the violation MUST be
identified before implementation. The workflow MUST then require either: correction of the
violation; or an explicit documented exception approved by the appropriate human authority.
Constitutional principles MUST NOT be silently weakened or bypassed.

---

## Current Technical Defaults

Unless a requirement explicitly changes them, the following current defaults apply:

- **Agent Execution** — Live LLM-backed runtime for actual agentic workflows; Google ADK
  MAY be used as the initial runtime; deterministic/mock runtime for automated testing and
  repeatability; runtime interaction MUST remain behind an abstraction.
- **Application Persistence** — SQLite for URL-shortener records, accessed through a
  repository abstraction.
- **Audit Persistence** — Append-oriented JSONL files for workflow and audit events,
  accessed through an audit/event interface.
- **Human Approval** — Interactive CLI approval for the initial implementation, accessed
  through an approval-provider interface.
- **URL Creation Behavior** — When the same long URL is submitted multiple times without an
  explicit idempotency mechanism, a new short code MUST be generated for each create request
  and analytics MUST be maintained independently per short code. Future idempotent creation
  MAY be introduced through an explicit client-supplied idempotency key or equivalent
  contract.
- **Deployment** — Local execution is sufficient for the initial implementation; deployment
  infrastructure is not required unless introduced by a future requirement; containerization
  MAY be added later without changing core orchestration behavior.

---

## Governance

This constitution supersedes ad-hoc practices for the areas it covers. All plans, reviews,
and implementations MUST verify compliance with the principles above. Complexity that
appears to violate a principle MUST be justified through the documented exception process
or corrected.

**Amendment procedure**: Amendments MUST be proposed with a clear rationale, the affected
principles, and any migration impact. Amendments take effect once recorded in this file with
an updated version and amendment date.

**Versioning policy**: This constitution follows semantic versioning. MAJOR increments for
backward-incompatible governance changes or principle removals/redefinitions; MINOR
increments for newly added principles or materially expanded guidance; PATCH increments for
clarifications and non-semantic wording fixes.

**Compliance review**: Constitution checks MUST occur during specification, planning,
implementation, and validation. Violations MUST be surfaced explicitly and resolved before
work proceeds.

**Version**: 1.0.0 | **Ratified**: 2026-08-17 | **Last Amended**: 2026-08-17
