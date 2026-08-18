# Quickstart & Validation Guide

**Feature**: `001-url-shortener` | **Date**: 2026-08-17

A runnable guide proving the agentic system and its URL-shortener workload work
end-to-end locally. This is a validation/run guide only — implementation details
live in `tasks.md` and the implementation phase. See [plan.md](./plan.md),
[data-model.md](./data-model.md), and [contracts/](./contracts/).

## Prerequisites

- Python 3.11+
- `git` on PATH (used for rollback checkpoints)
- (Live runs only) LLM/ADK credentials exported as environment variables — never
  committed (Constitution X). Example: `export GOOGLE_API_KEY=...`
- Automated tests need **no** credentials (they use the deterministic mock runtime).

## Setup

```bash
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1   |   Unix: source .venv/bin/activate
pip install -e .            # installs orchestrator + app + dev deps (pytest, fastapi, uvicorn, httpx)
```

## Run the automated test suite (deterministic, no secrets)

```bash
pytest -q
```

Expected: all suites pass —
- `tests/orchestration/` — graph, scheduler, gates, retry, replan, rollback, safe-stop
- `tests/agents/` — agent contract tests on the mock runtime
- `tests/application/` — URL shortener API + reliability/failure cases

## Validate the URL Shortener workload (standalone)

Start the local service, then exercise the contract in
[contracts/url-shortener-openapi.yaml](./contracts/url-shortener-openapi.yaml):

```bash
uvicorn app.url_shortener.api:app --port 8000   # or: python cli.py serve-app
```

| Step | Command (illustrative) | Expected |
|------|------------------------|----------|
| Health (URL-005) | `curl localhost:8000/health` | `{"status":"ok"}` |
| Create (URL-001) | `curl -X POST localhost:8000/api/urls -d '{"url":"https://example.com/x"}' -H 'Content-Type: application/json'` | `201` + `short_code`, `short_url` |
| Redirect (URL-002) | `curl -i localhost:8000/<short_code>` | `307` + `Location: https://example.com/x`; click_count increments |
| Analytics (URL-003) | `curl localhost:8000/api/urls/<short_code>/analytics` | `click_count` reflects redirects, `last_accessed_at` set |
| Duplicate URL (D4) | POST the same URL again | **new** `short_code`, independent analytics |
| Invalid URL (URL-001) | POST `{"url":"not-a-url"}` | `400` error, no record created |
| Expiration (URL-006) | create with past `expires_at`, then redirect | `410` non-redirect |
| Delete (URL-004) | `curl -X DELETE localhost:8000/api/urls/<short_code>` then redirect | `204`; subsequent redirect `410`; analytics retained |

## Validate the agentic workflow (three required scenarios, §16)

```bash
# SCN-001 Greenfield — build the shortener from a requirement
python cli.py run --scenario greenfield --runtime mock

# SCN-002 Brownfield — add optional expiration to existing code
python cli.py run --scenario brownfield --runtime mock

# SCN-003 Ambiguous — "make popular URLs faster"
python cli.py run --scenario ambiguous --runtime mock
```

What to observe (maps to spec §23 / Definition of Done §26, Constitution I–VI):

- **Greenfield**: requirement normalized → acceptance criteria → task decomposition
  → explicit dependency graph → sequential + parallel execution → tests → validation
  → documentation → final engineering summary.
- **Brownfield**: codebase impact analysis classifies files (modify / review-only /
  unaffected) → safe change plan before mutation → regression tests → decision lineage.
- **Ambiguous**: requirement marked **blocked**; clarification questions generated;
  human supplies measurable definitions of "popular"/"faster"; spec updated; replan;
  execution proceeds only once acceptance criteria are measurable.

## Validate governance, failure handling & human approval

| Capability | How to observe | Expected (Constitution) |
|------------|----------------|--------------------------|
| Human approval | Run a scenario with a high-impact task | Blocking CLI prompt pauses run; decision recorded (III, XIX) — see [orchestrator-cli.md](./contracts/orchestrator-cli.md) |
| Bounded retry | Inject a failing validation | Retries up to `max_retry_attempts`, never infinite (IV) |
| Rollback / safe-stop | Reject an approval or exhaust retries | Git checkpoint restored / run ends `safe_stopped`, reason surfaced (IV, XV) |
| Policy enforcement | Attempt a denied action | Policy returns `DENY`; agent cannot bypass (X, XII) |

## Validate observability & traceability

```bash
python cli.py metrics --run <run_id>   # success rate, retry/rollback freq, MTTR, E2E latency (OBS-002)
python cli.py audit   --run <run_id>   # append-only JSONL lineage (OBS-001)
python cli.py replay  --run <run_id>   # reconstruct requirement→spec→plan→task→decision→outcome (XX)
```

Expected: every run has a unique `run_id`; audit events are append-only; metrics are
computed locally; the final engineering summary is produced (§18).

## Success = validation complete when

- All `pytest` suites pass (deterministic).
- URL-001..URL-007 behaviors observed against the running service.
- SCN-001/002/003 each demonstrate decomposition, orchestration, and validation.
- At least one human approval, one bounded retry, and one rollback/safe-stop observed.
- Audit lineage and reliability metrics are inspectable for a completed run.
