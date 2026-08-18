# Contract: Orchestrator CLI & Human Approval

**Feature**: `001-url-shortener` | **Date**: 2026-08-17

Defines the command-line entry point that drives orchestration runs and the
blocking human-approval interaction (Constitution III, XIX; clarification Q5).
The approval interaction sits behind an `ApprovalProvider` interface so it can be
replaced by a REST/web provider later without changing orchestration logic
(Constitution XXI).

## 1. CLI Commands

```text
python cli.py run --requirement <path|text> [--scenario greenfield|brownfield|ambiguous]
                  [--config config.yaml] [--runtime adk|mock]
python cli.py status --run <run_id>
python cli.py metrics --run <run_id>
python cli.py audit --run <run_id> [--tail]
python cli.py replay --run <run_id>        # reconstruct lineage (Constitution XX)
```

**Requirements**
- `run` starts a new workflow with a unique `run_id` (correlation id, Constitution VI).
- `--runtime` overrides `config.yaml: runtime.provider`; default is `adk` (live).
  Automated tests invoke with `--runtime mock` for determinism (Constitution VIII).
- Exit codes: `0` success/release-ready, `2` safe-stopped (human review needed),
  `3` failed after bounded recovery, `4` rejected approval halted the run.

## 2. Human Approval Interaction (blocking CLI)

When a task has `requires_human_approval = true` or a policy returns
`REQUIRES_APPROVAL`, the orchestrator MUST:

1. **Pause** workflow execution (state → `waiting_for_human`).
2. **Explain** the requested action (task id, agent, action type).
3. **Show risk/context**: `risk_level`, affected files/artifacts, policy findings.
4. **Prompt** for an explicit decision.
5. **Record** actor + decision + timestamp + rationale as an `Approval` and emit
   `approval_requested` / `approval_granted` (or rejection) audit events.
6. **Resume** only after approval; on rejection transition safely
   (rollback or safe-stop), never silently proceed.

### Prompt shape (illustrative)

```text
=== HUMAN APPROVAL REQUIRED (run 7f3a…, task code-42) ===
Agent:        implementation
Action:       modify approved files
Risk level:   high
Scope:        app/url_shortener/api.py, app/url_shortener/service.py
Policy:       change-control -> REQUIRES_APPROVAL
Rationale:    Add expiration enforcement to redirect path (SCN-002)

Approve this action? [y]es / [n]o / [v]iew-diff / [a]bort :
```

### ApprovalProvider interface

```python
class ApprovalProvider:
    def request(self, action: ApprovalRequest) -> Approval:
        """Blocks until a human decides. Returns Approval with actor+decision+ts."""
```

**Decision mapping**
| Input | Result |
|-------|--------|
| `y` | `decision=approved` → workflow resumes |
| `n` | `decision=rejected` → fallback/rollback or safe-stop |
| `v` | show diff/context, then re-prompt (same approval) |
| `a` | abort run → safe-stop, state `safe_stopped` |

## 3. Guarantees

- No high-impact action executes before an `approved` decision is recorded
  (Constitution III).
- Every decision is traceable and attributable to an actor (Constitution VI, XIX).
- Rejection or abort never leaves the workspace in a partially-mutated state:
  a git checkpoint precedes mutation and rollback restores known-good
  (Constitution XV, D9).
