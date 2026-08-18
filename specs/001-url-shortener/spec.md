# SPEC.md — Agentic Software Engineering System: URL Shortener

**Status:** Draft for implementation  
**Source:** Agentic Software Engineering System — URL Shortener project  
**Purpose:** Define an implementation-ready, extensible specification for learning and building an agentic software engineering system without locking the design to a specific agent framework or cloud platform.

---

## 1. Objective

Build a working prototype that transforms a software requirement into a **reviewable engineering outcome** through an **agentic execution model**.

The system must demonstrate:

- requirement understanding;
- ambiguity detection and normalization;
- task decomposition;
- codebase reasoning for brownfield changes;
- multi-step SDLC execution;
- stateful and non-linear orchestration;
- implementation, testing, documentation, and release-readiness activities;
- validation, governance, risk control, and controlled autonomy;
- human oversight for high-impact actions;
- decision lineage, traceability, and reliability measurement.

The system must be usable for:

1. **Greenfield work** — new systems/features.
2. **Brownfield work** — enhancements, refactors, and bug fixes.
3. **Ambiguous requirements** — requirements that require clarification before safe execution.
4. **Test/documentation improvements** — changes where the primary output is not necessarily new feature code.

The initial engineering target is a **URL shortener service** with core APIs, analytics, and reliability-oriented behavior.

### 1.1 Project Constraints

- The prototype is intended to be a focused, self-contained deliverable, completed and improved within a short, bounded effort.
- AI assistance (for example, coding assistants and/or LLM-based agents) may be used across the SDLC, but generated outputs must remain subject to engineering validation and human judgment.
- Scope decisions must favor a complete, reviewable end-to-end demonstration over unnecessary infrastructure breadth.

---

## Clarifications

### Session 2026-08-17

- Q: Which programming language should the prototype's orchestrator and URL-shortener implementation be built in? → A: Python (matches all existing spec examples and the suggested project structure).
- Q: Should agents execute against a live LLM/ADK runtime by default, or a deterministic local runtime? → A: Live LLM via ADK is the default runtime; a deterministic (mock/stubbed) runtime is used only for automated tests. Both are accessed through the same runtime adapter interface.
- Q: What should be the default persistence mechanism for the prototype? → A: SQLite for URL-shortener records and workflow state, with append-only JSONL files for audit events, all accessed behind repository abstractions.
- Q: When the same long URL is submitted more than once (no custom alias), deduplicate or mint a new code? → A: Always mint a new short code per create request; identical URLs may map to multiple short codes so each has independent analytics. Optional client-supplied idempotency keys may be added later.
- Q: How should the human approval checkpoint be surfaced in the local (no-UI) prototype? → A: A blocking interactive CLI prompt that pauses the workflow until the human enters approve/reject; the decision, actor, and timestamp are recorded as audit events before the workflow resumes or safe-stops.

---

## 2. Guiding Principle

> Agents execute within explicitly defined autonomy boundaries. Humans retain oversight, approval authority for high-impact actions, and final quality ownership.

The orchestration system is the primary learning and engineering focus of this project. The URL shortener is the engineering workload used to exercise and validate that system.

---

## 3. Scope

### 3.1 In Scope

The prototype shall support the following SDLC lifecycle stages:

1. Requirement intake
2. Requirement normalization
3. Ambiguity detection / clarification
4. Acceptance-criteria generation
5. Architecture / design reasoning
6. Task decomposition
7. Dependency-graph construction
8. Codebase impact analysis
9. Risk and policy validation
10. Human approval gates
11. Implementation execution
12. Test generation / execution
13. Review / validation
14. Failure diagnosis
15. Bounded retry
16. Replanning
17. Fallback / rollback / safe-stop
18. Documentation generation
19. Release-readiness validation
20. Final engineering summary
21. Audit and reliability reporting

### 3.2 Out of Scope for the Required Prototype

The core prototype does **not** require:

- public cloud deployment;
- Kubernetes;
- Kafka;
- a web UI;
- production identity/authentication infrastructure;
- a specific agent framework;
- a specific LLM vendor;
- a specific programming language;
- a distributed production datastore.

These may be added as extensions but must not be required for the core local prototype to run end-to-end.

---

## 4. Architectural Goals

The design shall be:

- **Modular** — agents, workflow policies, tools, state, and application code can evolve independently.
- **Framework-agnostic** — orchestration semantics must not depend on one specific agent framework.
- **Stateful** — workflow state survives transitions between lifecycle stages.
- **Non-linear** — workflows may branch, run tasks in parallel, synchronize, retry, replan, or stop.
- **Governed** — high-impact actions require policy checks and/or human approval.
- **Traceable** — every significant decision and state transition is recorded.
- **Testable** — orchestration behavior and engineering outputs can be validated independently.
- **Extensible** — new agents, policies, task types, tools, workflow nodes, and application scenarios can be added without rewriting the core orchestrator.
- **Deterministic where necessary** — policy gates, dependency handling, retry limits, and release criteria must be explicit even when agent outputs are probabilistic.
- **Safe by default** — uncertain or unsafe operations must fail closed rather than silently proceed.

---

## 5. High-Level System Model

```text
Requirement
    |
    v
Requirement Understanding
    |
    +---- ambiguity detected ----> Human Clarification
    |                                  |
    +----------------------------------+
    |
    v
Specification / Acceptance Criteria
    |
    v
Architecture + Codebase Analysis + Risk Analysis
    |
    v
Task Decomposition
    |
    v
Explicit Dependency Graph
    |
    v
Execution Scheduler
   / \
  /   \---- Parallel tasks where dependencies allow
 v
Synchronization / Exit Gates
    |
    v
Human Approval for High-Impact Actions
    |
    v
Implementation
    |
    +---------> Documentation
    |
    v
Testing / Validation
    |
    +---- PASS ------------------> Release Readiness
    |
    +---- FAIL
            |
            v
      Failure Analysis
            |
            v
         Replan
            |
      retry_count < max?
        /          \
      YES          NO
       |            |
       v            v
    Repair      Fallback / Rollback
       |            |
       +-----> Validate
                    |
               unresolved?
                 /    \
               NO      YES
               |        |
               v        v
           Continue   SAFE STOP
                        |
                        v
                 Human Intervention
```

---

## 6. Core Domain Concepts

### 6.1 Requirement

Represents user/business intent.

```yaml
Requirement:
  id: string
  raw_text: string
  type: greenfield | brownfield | ambiguous | test | documentation
  source: string
  priority: low | medium | high
  submitted_at: timestamp
```

### 6.2 Engineering Specification

A normalized, execution-ready interpretation of the requirement.

```yaml
EngineeringSpec:
  requirement_id: string
  normalized_requirement: string
  goals: [string]
  non_goals: [string]
  assumptions: [string]
  constraints: [string]
  ambiguities: [Ambiguity]
  acceptance_criteria: [AcceptanceCriterion]
  risks: [Risk]
  status: draft | blocked | approved | superseded
  version: integer
```

### 6.3 Ambiguity

```yaml
Ambiguity:
  id: string
  question: string
  reason: string
  blocking: boolean
  resolution: string | null
  resolved_by: agent | human | policy | null
```

Blocking ambiguity must prevent implementation until resolved.

### 6.4 Task

```yaml
Task:
  id: string
  requirement_id: string
  title: string
  description: string
  task_type: analysis | design | code | test | documentation | validation | review | release
  dependencies: [task_id]
  status: pending | ready | running | blocked | succeeded | failed | skipped | rolled_back
  risk_level: low | medium | high
  requires_human_approval: boolean
  retry_policy: RetryPolicy
  inputs: [ArtifactRef]
  outputs: [ArtifactRef]
  owner_agent: string
```

### 6.5 Dependency Graph

The workflow must maintain an explicit directed graph:

```yaml
DependencyGraph:
  nodes: [Task]
  edges:
    - from: task_id
      to: task_id
      relationship: depends_on
```

Rules:

- A task may execute only when all mandatory dependencies satisfy their exit gates.
- Independent ready tasks may run in parallel.
- Dependent branches must synchronize before downstream execution.
- Cycles must be rejected unless represented as an explicitly bounded retry/rework loop.
- Graph changes caused by replanning must be versioned and auditable.

### 6.6 Workflow State

```yaml
WorkflowState:
  run_id: string
  requirement_id: string
  spec_version: integer
  graph_version: integer
  current_phase: string
  status: running | waiting_for_human | succeeded | failed | rolled_back | safe_stopped
  task_states: map
  decisions: [Decision]
  approvals: [Approval]
  retry_counts: map
  artifacts: [ArtifactRef]
  metrics: WorkflowMetrics
  created_at: timestamp
  updated_at: timestamp
```

Workflow state is the authoritative runtime view. Durable specification artifacts and audit events provide historical lineage.

---

## 7. Agent Model

The system shall support specialized agents through a common contract.

### 7.1 Generic Agent Contract

```python
class EngineeringAgent:
    name: str
    capabilities: list[str]

    def execute(
        self,
        context: AgentContext,
        task: Task
    ) -> AgentResult:
        ...
```

### 7.2 AgentResult

```yaml
AgentResult:
  task_id: string
  status: succeeded | failed | blocked | needs_human
  summary: string
  outputs: [ArtifactRef]
  decisions: [Decision]
  risks: [Risk]
  proposed_graph_changes: [GraphChange]
  validation: [ValidationResult]
```

### 7.3 Initial Agent Set

The first implementation should provide these logical capabilities:

#### Requirement Agent

Responsibilities:

- interpret requirement intent;
- normalize the engineering problem;
- identify ambiguity;
- identify assumptions and constraints;
- generate acceptance criteria;
- classify requirement type.

#### Planner Agent

Responsibilities:

- convert the approved specification into actionable tasks;
- identify dependencies;
- identify parallelizable tasks;
- assign task risk and approval requirements;
- produce or update the dependency graph.

#### Architecture / Design Agent

Responsibilities:

- propose components and interfaces;
- evaluate trade-offs;
- identify impacted modules and data flows;
- produce architecture decisions.

For brownfield work, this agent must reason about the existing codebase rather than design from scratch.

#### Codebase Analysis Agent

Responsibilities:

- inspect repository structure;
- identify impacted files/modules/services/APIs/data flows;
- identify existing tests and conventions;
- identify likely regression areas.

#### Risk / Security / Policy Agent

Responsibilities:

- evaluate security and change-control risks;
- enforce configured guardrails;
- identify prohibited actions;
- determine whether human approval is required.

#### Implementation Agent

Responsibilities:

- create or modify engineering artifacts within approved scope;
- follow the current approved specification and plan;
- avoid unauthorized scope expansion;
- produce a change summary.

#### Test Agent

Responsibilities:

- generate or update tests where required;
- execute configured validation commands;
- collect results;
- classify failures.

#### Review Agent

Responsibilities:

- review implementation against acceptance criteria;
- identify correctness, maintainability, security, and regression concerns;
- approve, reject, or request repair.

#### Failure Analysis / Repair Agent

Responsibilities:

- analyze failed validation;
- propose a bounded remediation;
- update the plan when needed;
- trigger re-execution only within configured retry limits.

#### Documentation Agent

Responsibilities:

- update setup instructions;
- update API/schema documentation;
- explain key design decisions;
- document limitations and trade-offs.

#### Release Readiness Agent

Responsibilities:

- ensure required gates are satisfied;
- confirm acceptance criteria coverage;
- summarize unresolved risks;
- determine whether the change is reviewable/releasable.

---

## 8. Orchestration Requirements

### ORCH-001 — Explicit Dependency Graph

The orchestrator must execute work from an explicit dependency graph rather than a fixed linear agent chain.

**Acceptance criteria**

- Every executable task has an ID and dependency list.
- Ready tasks can be derived from graph state.
- A task cannot execute before required dependencies succeed.
- Graph versions are recorded when replanning changes structure.

### ORCH-002 — Entry and Exit Gates

Every lifecycle stage or task must support entry and exit criteria.

Example:

```yaml
implementation_entry_gate:
  - spec.status == approved
  - all blocking ambiguities resolved
  - required architecture/risk tasks succeeded
  - required human approvals granted

implementation_exit_gate:
  - implementation task completed
  - change summary produced
  - no unauthorized files changed
```

### ORCH-003 — Sequential and Parallel Execution

The orchestrator must support:

- sequential tasks;
- parallel independent tasks;
- synchronization before dependent work resumes.

Example:

```text
Planner
  |
  +---- Architecture ----+
  |                      |
  +---- Security --------+--> Implementation
  |                      |
  +---- Test Planning ---+
```

### ORCH-004 — Stateful Execution

The system must preserve workflow context across all stages.

Minimum state includes:

- requirement;
- approved specification;
- task graph;
- decisions;
- approvals;
- implementation outputs;
- validation results;
- retries;
- current status.

### ORCH-005 — Decision Lineage

Every material decision must include:

```yaml
Decision:
  id: string
  run_id: string
  task_id: string
  actor: agent | human | policy
  actor_name: string
  decision: string
  rationale: string
  based_on: [ArtifactRef | DecisionRef]
  timestamp: timestamp
```

### ORCH-006 — Human Approval Checkpoints

High-impact actions must pause until explicitly approved.

Initial high-impact categories should be configurable and may include:

- codebase mutation;
- destructive database/schema operation;
- rollback;
- release-ready transition;
- policy exception;
- scope change;
- execution of untrusted or destructive commands.

### ORCH-007 — Bounded Retry

Retries must:

- be explicitly configured;
- record failure reason;
- have a maximum attempt count;
- never loop indefinitely.

```yaml
RetryPolicy:
  max_attempts: 2
  retry_on: [test_failure, transient_tool_failure]
  fallback: rollback_or_safe_stop
```

### ORCH-008 — Fallback

The system must support a defined fallback when a primary action cannot complete.

Examples:

- use a deterministic validation rule if an optional review model is unavailable;
- skip an optional optimization while preserving required functionality;
- route to human review when automated resolution is unsafe.

Fallback behavior must never silently weaken mandatory validation.

### ORCH-009 — Rollback

The system must support restoring a known-good state for a failed or rejected change.

The prototype may implement rollback using repository checkpoints (for example, Git commits/branches).

Rollback must record:

- checkpoint;
- triggering failure;
- affected tasks;
- outcome.

### ORCH-010 — Safe Stop

The system must stop execution when continuing would be unsafe or unjustified.

Safe-stop conditions include:

- retry limit exhausted;
- unresolved blocking ambiguity;
- missing mandatory approval;
- policy violation;
- invalid dependency graph;
- unrecoverable tool failure;
- rollback failure.

Safe-stop must produce a human-readable explanation and preserve all state/audit data.

### ORCH-011 — Dynamic Replanning

When an upstream artifact changes, the orchestrator must determine whether downstream work is stale.

Examples:

- acceptance criteria change;
- human clarification changes scope;
- architecture decision changes;
- validation reveals a missing task.

Required behavior:

1. Detect upstream change.
2. Perform impact analysis.
3. Mark affected downstream tasks stale/blocked as appropriate.
4. Generate a revised plan/graph.
5. Increment spec and/or graph version.
6. Request approval if the change is high impact.
7. Re-execute only affected work where practical.

### ORCH-012 — Controlled Autonomy

Autonomy boundaries must be policy-driven.

Suggested levels:

```yaml
autonomy_levels:
  LOW:
    allowed:
      - analyze
      - read_repository
      - propose_changes
      - generate_docs

  MEDIUM:
    allowed:
      - create_branch
      - modify_approved_files
      - execute_tests
    approval_required:
      - first_code_mutation

  HIGH:
    approval_required:
      - destructive_change
      - rollback
      - release_transition
      - policy_exception
```

These levels are a proposed implementation mechanism, not a mandated project taxonomy.

---

## 9. Specification-Driven Development Model

The engineering specification is the durable source of truth for each requirement.

Recommended artifact structure:

```text
specs/
  <requirement-id>/
    requirement.md
    spec.md
    plan.md
    tasks.json
    decisions.jsonl
    validation.json
    final-summary.md
```

### 9.1 Requirement Lifecycle

```text
RAW
 |
 v
NORMALIZED
 |
 +---- blocking ambiguity ----> BLOCKED_FOR_CLARIFICATION
 |                                  |
 +----------------------------------+
 |
 v
SPEC_DRAFTED
 |
 v
SPEC_APPROVED
 |
 v
PLANNED
 |
 v
IN_EXECUTION
 |
 +---- upstream change ----> REPLAN_REQUIRED
 |
 v
VALIDATING
 |
 +---- failure -----------> REPAIR / REPLAN
 |
 v
RELEASE_READY
```

### 9.2 Versioning

- The specification must have an explicit version.
- Material requirement changes increment the specification version.
- Replanning that changes dependencies increments the graph version.
- Tasks must record which spec/graph version they were executed against.
- Outputs generated against obsolete versions must not be silently reused.

---

## 10. Policy and Guardrail Model

Policies must be externalized from agent prompts where practical.

Recommended structure:

```text
policies/
  security.yaml
  compliance.yaml
  change-control.yaml
  command-execution.yaml
  approval.yaml
  validation.yaml
```

### 10.1 Minimum Guardrails

The prototype should enforce at least:

- no secrets committed to source;
- configured compliance rules must be evaluated before high-impact changes proceed;
- no unrestricted destructive shell commands;
- no code mutation before required approval;
- no release-ready status while mandatory tests fail;
- no implementation while blocking ambiguities remain;
- no infinite retry;
- no bypass of failed mandatory policy checks;
- URL input validation for the target service.

Policies must produce deterministic pass/fail/approval-required outcomes wherever possible.

---

## 11. Observability and Audit Requirements

### OBS-001 — Audit Events

Every significant lifecycle event must be recorded. For the prototype, audit records must be **append-oriented and immutable by normal workflow operations**: events are added rather than silently overwritten or deleted. Each event must carry stable correlation identifiers, actor identity/type, timestamp, status, and input/output references so a engineer can reconstruct execution and decision lineage.

```yaml
AuditEvent:
  event_id: string
  run_id: string
  requirement_id: string
  task_id: string | null
  event_type: string
  actor: string
  input_refs: [string]
  output_refs: [string]
  status: string
  timestamp: timestamp
  duration_ms: integer | null
  metadata: map
```

Examples:

- requirement_received;
- ambiguity_detected;
- human_clarification_received;
- spec_approved;
- task_started;
- task_completed;
- approval_requested;
- approval_granted;
- test_failed;
- retry_started;
- graph_replanned;
- rollback_started;
- safe_stop;
- release_ready.

### OBS-002 — Reliability Metrics

The system must track at least:

- workflow success rate;
- task/agent success rate;
- retry count and retry frequency;
- rollback count and rollback frequency;
- mean time to recovery (MTTR) for recoverable failures;
- end-to-end workflow latency.

Minimum metric definitions:

- **Workflow success rate** = successful completed runs / total completed runs.
- **Retry frequency** = runs or tasks requiring at least one retry / applicable runs or tasks.
- **Rollback frequency** = runs requiring rollback / total completed runs.
- **MTTR** = average elapsed time from a recoverable failure being detected until the workflow returns to a validated runnable state.
- **End-to-end latency** = elapsed time from requirement intake to release-ready, safe-stop, or other terminal state; human-wait time should be separately visible where practical.

Additional useful metrics may include:

- human approval wait time;
- task latency;
- validation pass rate;
- replanning frequency;
- safe-stop frequency.

### OBS-003 — Traceability

Given a final output, it must be possible to trace back to:

- originating requirement;
- specification version;
- task(s);
- agent/human decisions;
- validation results;
- approval events.

---

## 12. Engineering Output Requirements

The system must be able to produce reviewable engineering artifacts including:

- production-oriented application code;
- API definitions;
- schema/data-model definitions where applicable;
- unit tests;
- integration tests where appropriate;
- setup/run instructions;
- architecture/design documentation;
- final engineering summary.

The repository must also contain, either as dedicated files or clearly identified README/final-summary sections:

- an **architecture overview** covering components, orchestration model, control flow, and key design decisions;
- **setup instructions** sufficient for a engineer to run the prototype;
- a documented **testing approach**;
- documented **limitations and trade-offs**;
- scenario evidence/artifacts for the greenfield, brownfield, and ambiguous flows.

Significant design decisions must record the chosen option, rationale, material alternatives considered, and relevant trade-offs so decisions are defensible and demonstrate engineering judgment.

Generated code should demonstrate:

- modularity;
- maintainability;
- reliability;
- security;
- testability;
- scalability-aware design;
- safe change management.

---

## 13. URL Shortener — Functional Specification

The project requires a URL shortener with **core APIs, analytics, and reliability features** while leaving endpoint details open to implementation. The following API contract is therefore a **proposed MVP implementation** that satisfies that requirement while remaining extensible.

### URL-001 — Create Short URL

The service shall accept a valid long URL and return a unique short identifier.

Suggested API:

```http
POST /api/urls
Content-Type: application/json
```

```json
{
  "url": "https://example.com/some/long/path",
  "custom_alias": null,
  "expires_at": null
}
```

Suggested response:

```json
{
  "short_code": "aB3x91",
  "short_url": "http://localhost:8000/aB3x91",
  "original_url": "https://example.com/some/long/path",
  "created_at": "timestamp",
  "expires_at": null
}
```

Acceptance criteria:

- invalid URLs are rejected;
- generated short codes are unique;
- custom aliases, if supported, must also be unique;
- creation metadata is persisted.

### URL-002 — Redirect

Suggested API:

```http
GET /{short_code}
```

Behavior:

- active valid code -> redirect to original URL;
- unknown code -> not-found response;
- expired/inactive code -> non-redirect response;
- successful redirect updates analytics.

### URL-003 — Analytics

Suggested API:

```http
GET /api/urls/{short_code}/analytics
```

Minimum analytics:

- short code;
- creation timestamp;
- click/redirect count;
- last-access timestamp;
- expiration status.

The model must permit additional analytics dimensions later without breaking the core redirect contract.

### URL-004 — Deactivation / Delete

Suggested API:

```http
DELETE /api/urls/{short_code}
```

The implementation may use soft deletion/deactivation to preserve analytics and auditability.

### URL-005 — Health

Suggested API:

```http
GET /health
```

Returns service health for local validation.

### URL-006 — Expiration

URL records may optionally expire.

Rules:

- expiration is optional;
- expired URLs must not redirect;
- expiration decisions must be testable;
- analytics retention after expiration should be documented as a design decision.

### URL-007 — Reliability

The prototype should demonstrate reasonable reliability behaviors, such as:

- deterministic error responses;
- input validation;
- collision handling for short codes;
- duplicate-request behavior: an identical long URL submitted without a custom alias always yields a new, independently tracked short code (no deduplication by default);
- idempotency strategy or duplicate-request behavior documented;
- persistence failure handling;
- consistent redirect semantics;
- test coverage for failure cases.

---

## 14. URL Shortener — Extensible Data Model

Suggested initial model:

```yaml
UrlRecord:
  id: string
  short_code: string
  original_url: string
  created_at: timestamp
  expires_at: timestamp | null
  active: boolean
  click_count: integer
  last_accessed_at: timestamp | null
  metadata: map | null
```

Design requirements:

- storage implementation must be hidden behind a repository interface;
- business logic must not depend directly on one database;
- analytics recording should be abstracted so it can later move to an asynchronous/event-driven implementation;
- short-code generation must be replaceable;
- caching may be added without changing API contracts.

Suggested interfaces:

```python
class UrlRepository:
    create(...)
    find_by_code(...)
    update(...)
    deactivate(...)

class ShortCodeGenerator:
    generate(...) -> str

class AnalyticsRecorder:
    record_redirect(...)
    get_analytics(...)

class UrlPolicy:
    validate_creation(...)
    validate_redirect(...)
```

Language syntax may vary; the architectural separation is the important requirement.

---

## 15. Brownfield Reasoning Requirements

For an existing codebase change, the system must:

1. inspect repository structure;
2. identify relevant application layers;
3. identify existing APIs/data flows;
4. identify impacted files/modules;
5. identify existing tests;
6. identify regression risk;
7. produce a change plan before mutation;
8. validate the change against existing behavior.

The system must distinguish:

- files that need modification;
- files that need review only;
- unaffected areas.

---

## 16. Required Demonstration Scenarios

### SCN-001 — Greenfield

Example requirement:

> Build a URL shortener that accepts a long URL and returns a short URL that redirects to the original URL.

The demonstration must show:

- normalization;
- acceptance criteria;
- decomposition;
- dependency graph;
- architecture/design;
- implementation;
- tests;
- validation;
- documentation;
- final engineering summary.

### SCN-002 — Brownfield

Recommended example requirement:

> Add optional expiration support to existing shortened URLs.

The demonstration must show:

- codebase analysis;
- impacted modules/files;
- task dependencies;
- safe change planning;
- implementation;
- regression tests;
- validation;
- decision lineage.

### SCN-003 — Ambiguous

Recommended example requirement:

> Make popular URLs faster.

The system must detect that terms such as “popular” and “faster” lack measurable definitions.

Expected behavior:

1. mark the requirement blocked;
2. generate clarification questions;
3. request human input;
4. update the specification;
5. replan based on the resolved requirement;
6. proceed only when acceptance criteria are measurable.

Possible clarification, for demonstration only:

- “popular” = more than N redirects in a defined period;
- “faster” = target p95 redirect latency;
- caching strategy = accepted/rejected by human.

The actual values should come from the human during the demo rather than be hard-coded as universal requirements.

---

## 17. Validation Requirements

### VAL-001 — Requirement Validation

Before implementation:

- no unresolved blocking ambiguity;
- acceptance criteria are testable;
- assumptions are visible;
- scope is explicit.

### VAL-002 — Plan Validation

Before execution:

- dependency graph is valid;
- no accidental cycles;
- task ownership is assigned;
- high-risk tasks are flagged;
- required approvals are identified.

### VAL-003 — Code Validation

At minimum:

- code compiles/runs;
- unit tests pass;
- integration tests required by the scenario pass;
- no mandatory policy violation remains;
- changes match approved scope.

### VAL-004 — Release-Readiness Validation

A run may be marked release-ready only when:

- mandatory tasks succeeded;
- mandatory tests passed;
- required approvals were granted;
- acceptance criteria are covered;
- known risks/limitations are documented;
- final engineering summary is produced.

---

## 18. Final Engineering Summary

Every completed or safe-stopped run must produce a summary containing:

```markdown
# Engineering Summary

## Requirement

## Interpretation / Rationale

## Approved Specification

## Plan and Dependency Graph

## Artifacts Produced / Changed

## Validation Results

## Human Approvals

## Risks and Trade-offs

## Retry / Replan / Rollback Activity

## Assumptions

## Limitations

## Release Readiness

## Follow-up Recommendations
```

---

## 19. Extension Points

The architecture must allow future addition of the following without rewriting the core system.

### 19.1 New Agent Types

Examples:

- performance agent;
- accessibility agent;
- database migration agent;
- dependency vulnerability agent;
- SRE/reliability agent;
- API compatibility agent.

Register agents through a registry:

```yaml
agent_registry:
  requirement: RequirementAgent
  planner: PlannerAgent
  architecture: ArchitectureAgent
  security: SecurityAgent
  implementation: ImplementationAgent
  test: TestAgent
```

### 19.2 Multiple Agent Frameworks

Use an adapter boundary:

```python
class AgentRuntime:
    def run_agent(self, agent_name, context, task) -> AgentResult:
        ...
```

Possible implementations:

```text
AdkRuntime
LangGraphRuntime
MockRuntime
```

This prevents business orchestration rules from being embedded in one framework.

### 19.3 Multiple LLM Providers

Use a model-provider abstraction:

```python
class ModelProvider:
    def generate(...)
    def generate_structured(...)
```

Provider configuration belongs outside domain logic.

### 19.4 New Tools

Tool registry examples:

```text
RepositoryReadTool
RepositoryWriteTool
TestRunnerTool
GitCheckpointTool
StaticAnalysisTool
ApiContractTool
DocumentationTool
```

Each tool should declare:

- capability;
- risk level;
- allowed agents;
- approval requirement;
- timeout;
- audit behavior.

### 19.5 New Workflow Nodes

The dependency graph should accept new task types without changing scheduler fundamentals.

### 19.6 New Policies

Policy files should be independently extensible and versioned.

### 19.7 New Engineering Workloads

The orchestration layer must not contain URL-shortener-specific logic.

The URL shortener must be only one workload under a generic engineering workspace:

```text
orchestrator/
agents/
policies/
tools/
state/
audit/

workspaces/
  url-shortener/
```

A future workload should be attachable by changing configuration/specification rather than rewriting the orchestrator.

### 19.8 Persistence

Initial prototype:

```text
Local files / SQLite
```

Future implementation may substitute:

```text
PostgreSQL
Cloud database
Event store
Distributed workflow state
```

through repository abstractions.

### 19.9 Observability

Initial:

```text
JSONL audit events + calculated metrics
```

Future:

```text
OpenTelemetry
metrics backend
central log platform
workflow dashboard
```

No agent logic should depend on the observability backend.

---

## 20. Suggested Project Structure

```text
agentic-engineering-system/
|
├── README.md
├── SPEC.md
|
├── orchestrator/
│   ├── engine.py
│   ├── scheduler.py
│   ├── dependency_graph.py
│   ├── gates.py
│   ├── replan.py
│   └── state.py
|
├── agents/
│   ├── base.py
│   ├── requirement.py
│   ├── planner.py
│   ├── architecture.py
│   ├── codebase.py
│   ├── security.py
│   ├── implementation.py
│   ├── testing.py
│   ├── review.py
│   ├── repair.py
│   ├── documentation.py
│   └── release.py
|
├── runtimes/
│   ├── base.py
│   └── adk_runtime.py
|
├── tools/
│   ├── registry.py
│   ├── repository.py
│   ├── test_runner.py
│   └── git_checkpoint.py
|
├── policies/
│   ├── security.yaml
│   ├── approvals.yaml
│   └── validation.yaml
|
├── specs/
│   ├── greenfield/
│   ├── brownfield/
│   └── ambiguous/
|
├── audit/
│   └── runs/
|
├── app/
│   └── url_shortener/
|
└── tests/
    ├── orchestration/
    ├── agents/
    └── application/
```

This is a target structure. A one-day prototype may combine modules initially, provided module boundaries remain clear enough to split later.

---

## 21. Testing Strategy

### 21.1 Application Tests

Cover at least:

- create short URL;
- invalid URL;
- redirect;
- unknown short code;
- custom alias collision if custom aliases are implemented;
- analytics update;
- expiration;
- inactive/deleted URL;
- persistence failure behavior where practical.

### 21.2 Orchestrator Tests

Cover at least:

- dependency blocking;
- ready-task selection;
- parallel-ready tasks;
- synchronization;
- approval blocking;
- approval continuation;
- retry increment;
- maximum retry safe-stop;
- invalid graph safe-stop;
- rollback transition;
- upstream change causing replanning.

### 21.3 Agent Contract Tests

Use mocked model outputs to verify:

- structured result parsing;
- required fields;
- blocked ambiguity behavior;
- invalid output handling;
- tool permission enforcement.

### 21.4 Scenario Tests

Each required scenario should have a deterministic acceptance test independent of the live LLM when possible.

This ensures the system can be demonstrated even if model responses vary.

---

## 22. Configuration

Suggested configuration:

```yaml
workflow:
  max_retry_attempts: 2
  require_release_approval: true
  parallel_execution_enabled: true

runtime:
  provider: adk

models:
  requirement: configured-model
  planner: configured-model
  implementation: configured-model

workspace:
  root: ./app/url_shortener

audit:
  directory: ./audit/runs

policies:
  directory: ./policies
```

No API keys or secrets may be committed.

---

## 23. Prototype Acceptance Criteria

The prototype is complete when all of the following are demonstrable:

### Functional

- [ ] URL shortener runs end-to-end.
- [ ] Core create/redirect behavior works.
- [ ] Analytics are available.
- [ ] Reliability/failure cases are covered by tests.
- [ ] Setup instructions allow a engineer to run the system.
- [ ] The implementation scope is achievable within the bounded prototype constraint.
- [ ] AI-assisted outputs remain subject to explicit validation and human engineering judgment.

### Requirement Understanding

- [ ] Raw requirements are normalized.
- [ ] Ambiguities are detected.
- [ ] Blocking ambiguity halts execution.
- [ ] Acceptance criteria are generated and retained.

### Decomposition

- [ ] Requirements become explicit executable tasks.
- [ ] Dependencies are represented in a graph.
- [ ] Independent tasks can be identified for parallel execution.

### Brownfield Reasoning

- [ ] Existing codebase is inspected.
- [ ] Impacted modules/files/data flows are identified.
- [ ] Regression tests are identified or generated.

### Orchestration

- [ ] Entry/exit gates exist.
- [ ] Sequential execution works.
- [ ] Parallel execution works.
- [ ] Synchronization works.
- [ ] Shared state is preserved.
- [ ] Decision lineage is recorded.
- [ ] High-impact human approval exists.
- [ ] Retry is bounded.
- [ ] Fallback path exists.
- [ ] Rollback path exists.
- [ ] Safe-stop exists.
- [ ] Dynamic replanning is demonstrated.

### Governance

- [ ] Security/compliance/change-control policy checks exist.
- [ ] Agents cannot silently bypass policy.
- [ ] Autonomy boundaries are explicit.

### Observability

- [ ] Audit events are persisted.
- [ ] Success rate can be calculated.
- [ ] Retry/rollback frequency can be calculated.
- [ ] MTTR can be calculated for recoverable failures.
- [ ] End-to-end latency is recorded.

### Outputs

- [ ] Code is reviewable.
- [ ] Tests are present.
- [ ] API/schema definitions are present.
- [ ] Documentation is present.
- [ ] Architecture overview covers components, orchestration model, control flow, and key decisions.
- [ ] Testing approach is documented.
- [ ] Limitations and trade-offs are documented.
- [ ] Significant decisions include defensible rationale/trade-offs.
- [ ] Final engineering summary is generated.

### Scenarios

- [ ] Greenfield scenario demonstrated.
- [ ] Brownfield scenario demonstrated.
- [ ] Ambiguous requirement scenario demonstrated.

---

## 24. Requirement Traceability

| Project Requirement | Specification Coverage |
|---|---|
| Bounded prototype effort + AI assistance with engineering judgment | Sections 1, 23, 25 |
| Requirement understanding | Sections 6, 7, 9, 17 |
| Task decomposition | Sections 6, 7, 8 |
| Brownfield codebase reasoning | Sections 7, 15 |
| Explicit dependency graph | Sections 6, 8 |
| Entry/exit gates | Section 8 |
| Sequential + parallel execution | Section 8 |
| Synchronization | Section 8 |
| Cross-stage context | Sections 6, 8, 9 |
| Decision lineage | Sections 6, 8, 11 |
| Human approval | Sections 8, 10 |
| Bounded retries | Section 8 |
| Fallback | Section 8 |
| Rollback | Section 8 |
| Safe stop | Section 8 |
| Security/compliance/change control | Sections 8, 10 |
| Audit observability/traceability | Section 11 |
| Success/retry/rollback/MTTR/E2E metrics | Section 11 |
| Dynamic replanning | Sections 8, 9 |
| Production-quality engineering output | Sections 12, 13, 21 |
| Validation/risk control | Sections 10, 17 |
| Controlled autonomy | Sections 2, 8 |
| Final engineering summary | Section 18 |
| Greenfield/brownfield/ambiguous demos | Section 16 |
| Architecture overview / setup / testing / limitations / trade-offs | Sections 12, 18, 21, 22, 23 and README |
| Engineering judgment / defensible decisions | Sections 6, 12, 18, 25 |
| Extensibility | Sections 4, 14, 19, 20 |

---

## 25. Explicit Assumptions / Design Choices

The following are **implementation choices introduced by this specification**, implementation choices introduced by this specification:

1. Specification-driven development (SDD) is used as the durable engineering-context model.
2. Requirements/specifications are versioned.
3. Markdown/JSON/YAML are used for durable engineering artifacts.
4. The initial URL-shortener API shapes in Section 13 are suggested contracts.
5. Git checkpoints are the proposed prototype rollback mechanism.
6. JSONL is the proposed prototype audit format.
7. A runtime adapter is used so Google ADK, LangGraph, or another runtime may be substituted.
8. Local execution is the default prototype target.
9. Exact retry count, autonomy levels, and approval categories are configuration rather than hard-coded rules.
10. The orchestration engine remains independent from the URL-shortener implementation.
11. Python is the implementation language for both the orchestrator and the URL-shortener prototype.
12. Live LLM execution via the ADK runtime is the default; a deterministic mock runtime backs automated tests. Both share one runtime adapter interface, and live runs require locally provided (never committed) credentials.
13. Default persistence is SQLite for URL-shortener records and workflow state, with append-only JSONL files for audit events, all hidden behind repository abstractions so heavier datastores can be substituted later.
14. Human approval for high-impact actions is captured via a blocking interactive CLI prompt (approve/reject); the decision, actor, and timestamp are written to the audit log before the workflow resumes or safe-stops.

These choices are intentionally designed to make the prototype fast to implement while preserving a path to a more production-oriented system.

---

## 26. Definition of Done

The work is done when an engineer can:

1. clone/open the repository;
2. follow setup instructions;
3. run the URL-shortener service locally;
4. submit or execute each of the three required scenarios;
5. observe requirement normalization and task decomposition;
6. inspect the explicit dependency graph;
7. observe sequential and parallel agent execution;
8. observe at least one human approval checkpoint;
9. observe validation failure followed by bounded repair/retry or safe-stop;
10. inspect audit/decision lineage;
11. inspect reliability metrics;
12. see a replanning example triggered by an upstream change;
13. review code/tests/documentation;
14. inspect the architecture overview, testing approach, limitations, and trade-offs;
15. inspect the generated final engineering summary;
16. understand how the system can be extended with new agents, tools, policies, runtimes, and engineering workloads.
