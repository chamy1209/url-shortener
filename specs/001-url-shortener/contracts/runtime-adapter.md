# Contract: Agent Runtime Adapter & Agent Contracts

**Feature**: `001-url-shortener` | **Date**: 2026-08-17

Defines the logical contracts that keep orchestration independent of any specific
LLM/agent framework (Constitution VII, VIII, XVII). Two runtime bindings implement
one interface: `adk_runtime` (default, live LLM) and `mock_runtime` (deterministic,
tests). Syntax is Python-flavored but the contract is language-neutral.

## 1. Runtime Interface

```python
class Runtime:
    """Executes an agent against a task within a workflow context."""
    name: str  # e.g. "adk", "mock"

    def run(self, agent: "EngineeringAgent",
            context: "AgentContext",
            task: "Task") -> "AgentResult":
        ...
```

**Requirements**
- Both bindings MUST accept identical inputs and return an `AgentResult` with the
  same shape (Constitution VIII: shared logical contract).
- `adk_runtime` reads credentials from environment variables only; never from files
  committed to source (Constitution X).
- `mock_runtime` MUST be deterministic: given the same `(agent, context, task)` it
  returns the same result, enabling reproducible scheduling/gate/retry/rollback tests.
- Runtime selection is configuration-driven (`config.yaml: runtime.provider`), never
  hard-coded into agent logic.

## 2. AgentContext (inputs available to an agent)

```yaml
AgentContext:
  run_id: string
  requirement_id: string
  spec_version: integer
  graph_version: integer
  workspace_root: string            # e.g. ./app/url_shortener
  allowed_tools: [string]           # least-privilege list (Constitution XVIII)
  artifacts: [ArtifactRef]          # inputs resolved from prior tasks
  policies: PolicyView              # evaluated outcomes, read-only to the agent
```

## 3. AgentResult (structured output)

```yaml
AgentResult:
  task_id: string
  status: succeeded | failed | needs_approval | blocked
  outputs: [ArtifactRef]
  decisions: [Decision]             # actor/action/rationale/timestamp/refs
  produced_changes: [FileChange]    # path + change_type (create|modify)
  validation: ValidationSummary | null
  error: string | null
```

**Requirements**
- Structured output MUST be used for machine-to-machine orchestration
  (Constitution XVII); free-form text alone is insufficient.
- `needs_approval` MUST halt progression until an `Approval` is recorded
  (see `orchestrator-cli.md`).
- Agents MUST NOT write outside `workspace_root` or beyond `allowed_tools`
  (Constitution X, XV, XVIII).

## 4. Generic Agent Contract

```python
class EngineeringAgent:
    name: str
    capabilities: list[str]
    allowed_tools: list[str]
    def execute(self, context: AgentContext, task: Task) -> AgentResult: ...
```

Each agent MUST document: responsibility, allowed inputs, expected outputs,
allowed tools, permission boundaries, validation expectations, failure behavior,
and escalation behavior (Constitution XVII).

## 5. Least-Privilege Agent Matrix (Constitution XVIII)

| Agent | MAY | MUST NOT |
|-------|-----|----------|
| requirement | read spec, detect ambiguity, normalize | mutate code |
| planner | build task graph, set dependencies | mutate code, approve itself |
| architecture | produce design artifacts | mutate production code |
| codebase (brownfield) | inspect repo, classify impacted files | modify files |
| security | evaluate policies → ALLOW/DENY/REQUIRES_APPROVAL/SAFE_STOP | bypass a DENY |
| implementation | create/modify **approved** files, run allowed build/test cmds | touch unrelated areas, bypass approval |
| testing | generate/run tests | rewrite app code to force pass |
| review | inspect impl, evaluate acceptance criteria | silently rewrite app code (route via repair) |
| repair | bounded fixes within failure scope | expand scope beyond approved requirement |
| documentation | generate docs | mutate code |
| release | verify gates, produce readiness + summary | override failed mandatory validation |

## 6. Failure & Escalation Behavior

- On recoverable failure: return `status=failed`; orchestrator applies bounded
  retry (`retry_policy`) then fallback/rollback, else safe-stop (Constitution IV).
- On policy `DENY` or `SAFE_STOP`: agent MUST NOT proceed; orchestrator records the
  decision and halts or escalates to human (Constitution III, XII).
- Agents MUST NOT weaken required validation or bypass mandatory policies to
  complete a task (Constitution IV, V, X).
