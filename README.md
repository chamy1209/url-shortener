# Agentic Software Engineering System — URL Shortener

A local, framework-agnostic **agentic software engineering system** that transforms a
software requirement into a reviewable engineering outcome through a stateful, non-linear,
governed orchestration model. It is exercised against an engineering workload: a **URL
shortener** service.

The design follows the project constitution (`.specify/memory/constitution.md`) and the
feature artifacts under `specs/001-url-shortener/`.

## Architecture Overview

Two cleanly separated planes (Constitution XI — control plane vs. engineering workload):

```
orchestrator/     Control plane: dependency graph, gates, scheduler, state, replan,
                  engine (fallback/rollback/safe-stop), metrics
agents/           11 specialized agents behind a contract (requirement, planner,
                  architecture, codebase, security, implementation, testing, review,
                  repair, documentation, release)
runtimes/         Runtime adapter: adk_runtime (live LLM, default) + mock_runtime
                  (deterministic, tests) behind one interface
tools/            registry, audit (JSONL), approval (CLI), policy evaluator,
                  git_checkpoint, test_runner
policies/         Externalized YAML policies incl. autonomy levels (ORCH-012)
app/url_shortener/  The engineering workload (FastAPI): models, generator, repository,
                  analytics, policy, service, cache, api — independent of orchestration
cli.py            Orchestrator entry point (run/status/metrics/audit/replay)
config.yaml       Runtime/model/workflow/persistence/autonomy configuration
```

### Orchestration model & control flow

1. **requirement** — normalize + detect blocking ambiguity (VAL-001).
2. **planner** — decompose + emit a **VAL-002** plan-validation result (valid graph,
   no cycles, owners assigned, high-risk flagged, approvals identified).
3. **architecture** (+ **codebase** impact analysis on brownfield).
4. **security** — evaluate policies → ALLOW/DENY/REQUIRES_APPROVAL/SAFE_STOP.
5. **implementation** — git checkpoint → **human approval** → produce changes.
6. **testing** — bounded retry → **repair** → explicit **fallback** (route-to-human) →
   **rollback** → **safe-stop** if still failing (never weakens mandatory validation).
7. **review** → **documentation** → **release readiness** (VAL-004).

Every step appends an immutable JSONL audit event keyed by a run correlation id.

### Key design decisions

- Explicit dependency-graph orchestration, not a linear prompt chain (Constitution II).
- Controlled autonomy: LOW/MEDIUM/HIGH levels enforced by the PolicyEvaluator (ORCH-012).
- Bounded recovery only — fallback → rollback → safe-stop; no infinite retries (IV).
- SQLite for records + workflow state; append-only JSONL for audit (IX).
- Duplicate long URLs mint distinct short codes with independent analytics (URL-007).

## Setup

```bash
python -m venv .venv && .venv\Scripts\activate       # Windows
pip install -e .[dev]                                 # or: pip install fastapi uvicorn pydantic pyyaml pytest pytest-asyncio httpx
```

For live runs, supply model credentials via environment variables only (never committed):

```bash
setx GOOGLE_API_KEY "<your key>"     # ADK live runtime (Gemini). Reopen the shell after setx.
```

Verify the live runtime is wired before running (offline probe — no model call):

```bash
python cli.py adk-check
# -> {"sdk_installed": true, "wiring_ok": true, "credentials_present": true, "ready": true, ...}
```

Behind a TLS-intercepting proxy, the Gemini endpoint is served with a proxy-signed
certificate that certifi does not trust. Point the SSL env vars at a custom CA bundle that
includes the proxy's root certificates (the OS trust store typically already has them):

```powershell
# PowerShell: build a bundle = certifi + local machine/user trust stores
$certifi = python -c "import certifi; print(certifi.where())"
Copy-Item $certifi .\custom-ca-bundle.pem -Force
Get-ChildItem Cert:\LocalMachine\Root, Cert:\CurrentUser\Root |
  ForEach-Object { "-----BEGIN CERTIFICATE-----`n" +
    [Convert]::ToBase64String($_.RawData,'InsertLineBreaks') +
    "`n-----END CERTIFICATE-----" } | Add-Content .\custom-ca-bundle.pem
$env:SSL_CERT_FILE = (Resolve-Path .\custom-ca-bundle.pem)
$env:REQUESTS_CA_BUNDLE = $env:SSL_CERT_FILE
```

The custom CA bundle is git-ignored (it contains environment-specific roots — never commit it).
TLS verification is never disabled, and no CA bundle is required for environments without TLS
inspection.

## Running

```bash
# Deterministic (no network/credentials):
python cli.py run --scenario greenfield --runtime mock
python cli.py run --scenario brownfield --runtime mock
python cli.py run --scenario ambiguous  --runtime mock

# Live LLM runtime (real Gemini via ADK):
python cli.py run --scenario greenfield --runtime adk --no-approval

# Free-form requirement (routes through the SAME graph engine; scenario label "custom"):
python cli.py run --runtime mock --no-approval --requirement "Build a link shortener with QR codes."
python cli.py run --runtime mock --no-approval --kind brownfield --requirement "Add a per-link click cap."
python cli.py run --runtime mock --no-approval --requirement-file .\my-requirement.txt

# Inspect a run:
python cli.py status  --run <run_id>
python cli.py metrics --run <run_id>
python cli.py audit   --run <run_id> --tail 20
python cli.py replay  --run <run_id>
```

> Live model providers enforce per-model quotas/rate limits. A full scenario makes several
> model calls, so back-to-back live runs can hit a rate-limit response (e.g. HTTP 429). This
> is a provider quota/rate limit, not a failure of the integration.

Run the URL shortener HTTP service directly:

```bash
uvicorn app.url_shortener.api:app --port 8000
```

## Testing

```bash
pytest -q
```

- `tests/orchestration/` — graph, gates, scheduler, bounded retry, fallback, VAL-002,
  replan, rollback, safe-stop, and the three scenario integrations.
- `tests/agents/` — structured outputs + least-privilege enforcement (mock runtime).
- `tests/application/` — URL shortener API contract, reliability, and expiration.

All orchestration tests use the deterministic mock runtime (Constitution VIII), so the
full workflow is reproducible without secrets or network access.

## Limitations & Trade-offs

- Prototype scale: single-user, local SQLite/JSONL, CLI approvals (Constitution IX).
- The live ADK runtime preserves the agent contract but does not add distributed
  execution; that is a documented future extension point (Constitution XXI).
- URL-shortener performance targets are intentionally deferred: measurable thresholds are
  supplied by the human during the ambiguous-requirement demo (SCN-003, research D12).
- Enterprise capabilities (Postgres, centralized audit/event store, REST approval API,
  OpenTelemetry) are represented as abstractions/extension points, not built now.
