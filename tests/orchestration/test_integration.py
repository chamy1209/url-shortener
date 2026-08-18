"""End-to-end integration tests proving the REAL WorkflowEngine path (critique §19).

Covers: real file creation, real pytest execution + failing-test failure, real
bounded repair/retry, policy DENY blocking implementation, approval routing, real git
rollback, dependency-graph replanning with selective rerun, decision lineage
persistence, ADK runtime mapping via a stub, and a live opt-in ADK check.
"""
from __future__ import annotations

import os

import pytest

from orchestrator.dependency_graph import DependencyGraph
from orchestrator.domain import (
    ApprovalDecision,
    Task,
    TaskStatus,
    TaskType,
    WorkflowStatus,
)
from orchestrator.engine import EngineConfig, WorkflowEngine
from orchestrator.lineage import DecisionLineageRepo
from orchestrator.replan import replan
from orchestrator.scheduler import Scheduler
from runtimes.base import AgentContext
from runtimes.mock_runtime import MockRuntime
from tools.approval import AutoApprovalProvider
from tools.audit import AuditWriter
from tools.git_checkpoint import GitCheckpointTool
from tools.policy import PolicyEvaluator
from tools.repository_write import ProposedChange, RepositoryWriteTool, ScopeViolation


def _cfg(tmp_path, **kw):
    return EngineConfig(
        require_release_approval=kw.pop("require_release_approval", False),
        workflow_db=str(tmp_path / "wf.db"),
        audit_dir=str(tmp_path / "audit"),
        runs_dir=str(tmp_path / "runs"),
        **kw,
    )


def _engine(tmp_path, approval=None, test_runner=None, policy=None, **cfgkw):
    return WorkflowEngine(
        runtime=MockRuntime(),
        config=_cfg(tmp_path, **cfgkw),
        approval_provider=approval or AutoApprovalProvider(),
        test_runner=test_runner,
        policy_evaluator=policy,
    )


# --- RepositoryWriteTool ---------------------------------------------------

def test_repo_write_prevents_traversal(tmp_path):
    tool = RepositoryWriteTool(str(tmp_path / "ws"))
    with pytest.raises(ScopeViolation):
        tool.apply_changes([ProposedChange(path="../escape.py", operation="create", content="x")])


def test_repo_write_creates_and_deletes(tmp_path):
    tool = RepositoryWriteTool(str(tmp_path / "ws"))
    tool.apply_changes([ProposedChange(path="a.py", operation="create", content="print(1)")])
    assert tool.exists("a.py")
    with pytest.raises(ScopeViolation):
        tool.apply_changes([ProposedChange(path="a.py", operation="delete")])  # destructive needs auth
    tool.apply_changes([ProposedChange(path="a.py", operation="delete")], allow_destructive=True)
    assert not tool.exists("a.py")


# --- Real implementation + real tests --------------------------------------

def test_greenfield_creates_real_files_and_runs_pytest(tmp_path):
    result = _engine(tmp_path).run_scenario("greenfield", "Build a URL shortener with create, redirect, analytics.")
    assert result.status == WorkflowStatus.SUCCEEDED
    run_ws = tmp_path / "runs" / result.run_id / "workspace"
    assert (run_ws / "shortener.py").exists()
    assert (run_ws / "test_shortener.py").exists()
    types = [e["event_type"] for e in result.events]
    assert "file_created" in types
    assert "test_passed" in types  # real pytest actually ran and passed


class _FailingRunner:
    def run(self, target=None):
        from tools.test_runner import TestResult
        return TestResult(passed=False, returncode=1, summary="1 failed", output="1 failed")


def test_failing_tests_produce_failed_workflow(tmp_path):
    result = _engine(tmp_path, test_runner=_FailingRunner(), max_retry_attempts=0).run_scenario(
        "greenfield", "Build a URL shortener."
    )
    assert result.status == WorkflowStatus.SAFE_STOPPED
    assert result.exit_code == 3
    types = [e["event_type"] for e in result.events]
    assert "test_failed" in types and "fallback" in types and "rollback" in types


# --- Real repair + bounded retry -------------------------------------------

def test_real_repair_fixes_injected_bug_and_increments_retry(tmp_path):
    # inject_bug emits CLICK_INCREMENT=0 -> analytics test fails -> repair patches -> passes.
    result = _engine(tmp_path, inject_bug=True, max_retry_attempts=2).run_scenario(
        "greenfield", "Build a URL shortener with analytics."
    )
    types = [e["event_type"] for e in result.events]
    assert "test_failed" in types
    assert "repair_applied" in types
    assert "retry_started" in types
    assert types.index("test_failed") < types.index("test_passed")
    assert result.status == WorkflowStatus.SUCCEEDED
    # The patched source really exists on disk.
    src = (tmp_path / "runs" / result.run_id / "workspace" / "shortener.py").read_text()
    assert "CLICK_INCREMENT = 1" in src


# --- Policy enforcement ----------------------------------------------------

def test_policy_deny_prevents_implementation(tmp_path):
    deny_policy = PolicyEvaluator(policies={"command-execution": {"denied": ["modify_code"]}})
    result = _engine(tmp_path, policy=deny_policy).run_scenario("greenfield", "Build a URL shortener.")
    assert result.status == WorkflowStatus.SAFE_STOPPED
    types = [e["event_type"] for e in result.events]
    assert any(e["event_type"] == "policy_evaluated" and e["status"] == "DENY" for e in result.events)
    # Implementation never wrote files.
    assert "file_created" not in types
    assert not (tmp_path / "runs" / result.run_id / "workspace" / "shortener.py").exists()


def test_approval_required_routes_through_provider(tmp_path):
    provider = AutoApprovalProvider(decision=ApprovalDecision.APPROVED)
    result = _engine(tmp_path, approval=provider).run_scenario("greenfield", "Build a URL shortener.")
    assert result.status == WorkflowStatus.SUCCEEDED
    # The implementation approval was actually requested via the provider interface.
    assert any(r.agent == "implementation" for r in provider.requests)
    assert any(e["event_type"] == "approval_requested" for e in result.events)


# --- Real git rollback ------------------------------------------------------

def test_git_rollback_restores_known_good_state(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    tool = GitCheckpointTool(repo_root=str(repo))
    if not tool.init_repo():
        pytest.skip("git not available")
    target = repo / "code.py"
    target.write_text("GOOD = 1\n")
    cp = tool.checkpoint("known-good")
    assert cp.committed
    target.write_text("BROKEN = 0\n")  # controlled invalid change
    assert tool.rollback(cp) is True
    assert target.read_text() == "GOOD = 1\n"  # real file restored


# --- Dependency-graph replanning with selective rerun ----------------------

def _t(title, deps=None):
    return Task(title=title, task_type=TaskType.CODE, owner_agent="x", dependencies=deps or [])


@pytest.mark.asyncio
async def test_replan_reruns_only_affected_downstream(tmp_path):
    g = DependencyGraph()
    a = _t("a")
    b = _t("b", deps=[a.id])
    c = _t("c")  # independent, must NOT rerun
    for t in (a, b, c):
        g.add_task(t)

    runs: list[str] = []

    async def runner(task):
        runs.append(task.title)
        return TaskStatus.SUCCEEDED

    sched1 = Scheduler(g)
    statuses = await sched1.run(runner)
    assert set(runs) == {"a", "b", "c"}

    # Upstream 'a' changes -> mark a (and downstream b) stale; c stays SUCCEEDED.
    runs.clear()
    result = replan(g, statuses, stale_task_ids=[a.id])
    assert result.new_version == 2
    assert c.id not in result.stale

    sched2 = Scheduler(g)
    sched2.statuses = statuses  # resume from replanned statuses
    await sched2.run(runner)
    assert set(runs) == {"a", "b"}  # only affected tasks reran; c did not


# --- Decision lineage persistence ------------------------------------------

def test_decision_lineage_persisted(tmp_path):
    result = _engine(tmp_path).run_scenario("greenfield", "Build a URL shortener.")
    lineage = DecisionLineageRepo(str(tmp_path / "wf.db"))
    rows = lineage.for_run(result.run_id)
    agents = {r["agent"] for r in rows}
    assert {"requirement", "implementation", "testing", "release"}.issubset(agents)


def test_audit_jsonl_written(tmp_path):
    result = _engine(tmp_path).run_scenario("greenfield", "Build a URL shortener.")
    path = os.path.join(str(tmp_path / "audit"), f"{result.run_id}.jsonl")
    assert os.path.exists(path)
    with open(path, encoding="utf-8") as fh:
        lines = [l for l in fh if l.strip()]
    assert len(lines) > 20


# --- ADK runtime adapter ----------------------------------------------------

def test_adk_runtime_maps_structured_stub_output(tmp_path):
    from agents.documentation import DocumentationAgent
    from runtimes.adk_runtime import AdkRuntime

    calls = {}

    def stub(prompt, model):
        calls["prompt"] = prompt
        return '```json\n{"status":"succeeded","action":"analyze","rationale":"looks good","risks":[],"confidence":0.9}\n```'

    runtime = AdkRuntime(model_invoker=stub)
    ctx = AgentContext(run_id="r", requirement_id="r")
    task = Task(title="docs", task_type=TaskType.DOCUMENTATION, owner_agent="documentation")
    result = runtime.run(DocumentationAgent(), ctx, task)
    assert result.status == "succeeded"
    assert "adk_model" in result.payload
    assert result.payload["adk_model"]["action"] == "analyze"
    assert any(d.action == "analyze" for d in result.decisions)
    assert calls["prompt"]  # a real prompt was sent to the (stub) model


def test_adk_runtime_fails_closed_without_credentials(tmp_path, monkeypatch):
    from runtimes.adk_runtime import AdkRuntime

    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS", raising=False)
    runtime = AdkRuntime()  # no model_invoker -> live path requires creds
    from agents.documentation import DocumentationAgent

    with pytest.raises(RuntimeError):
        runtime.run(DocumentationAgent(), AgentContext(run_id="r", requirement_id="r"),
                    Task(title="d", task_type=TaskType.DOCUMENTATION, owner_agent="documentation"))


@pytest.mark.skipif(
    not (os.environ.get("GOOGLE_API_KEY") or os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")),
    reason="live ADK credentials not configured",
)
def test_live_adk_greenfield(tmp_path):
    """Opt-in live check: drives the real graph engine through a real Gemini/ADK model.

    Skips (rather than fails) on provider rate/quota limits, which are an environmental
    constraint rather than a defect in the integration.
    """
    from runtimes.adk_runtime import AdkRuntime

    engine = WorkflowEngine(runtime=AdkRuntime(), config=_cfg(tmp_path), approval_provider=AutoApprovalProvider())
    try:
        result = engine.run_scenario("greenfield", "Build a URL shortener with create, redirect, analytics.")
    except RuntimeError as exc:  # runtime wraps model/API errors
        msg = str(exc).upper()
        if "RESOURCE_EXHAUSTED" in msg or "429" in msg or "QUOTA" in msg:
            pytest.skip(f"live ADK quota/rate limit hit: {exc}")
        raise
    assert result.status in (WorkflowStatus.SUCCEEDED, WorkflowStatus.SAFE_STOPPED)


# --- Free-form requirement input -------------------------------------------

def test_freeform_requirement_runs_through_engine(tmp_path):
    """A free-form (non-preset) requirement executes through the SAME graph engine and
    produces real workspace artifacts."""
    engine = _engine(tmp_path)
    result = engine.run_scenario(
        "custom", "Build a URL shortener with create, redirect and analytics endpoints."
    )
    assert result.status == WorkflowStatus.SUCCEEDED
    assert result.exit_code == 0
    workspace = tmp_path / "runs" / result.run_id / "workspace"
    assert (workspace / "shortener.py").exists()
    assert (workspace / "test_shortener.py").exists()


def test_freeform_brownfield_mode_seeds_and_modifies(tmp_path):
    """kind='brownfield' on a free-form requirement seeds an existing app then modifies it."""
    engine = _engine(tmp_path)
    result = engine.run_scenario(
        "custom", "Add a per-link click cap to the existing URL shortener.", kind="brownfield"
    )
    assert result.status == WorkflowStatus.SUCCEEDED
    events = [e["event_type"] for e in AuditWriter(result.run_id, str(tmp_path / "audit")).read_all()]
    assert "workspace_seeded" in events  # brownfield behavior wired independently of label


def test_freeform_ambiguous_triggers_replan(tmp_path):
    """A vague free-form requirement (no preset) still triggers the real clarify/replan path."""
    engine = _engine(tmp_path)
    result = engine.run_scenario("custom", "Make popular URLs faster.")
    events = [e["event_type"] for e in AuditWriter(result.run_id, str(tmp_path / "audit")).read_all()]
    assert "ambiguity_detected" in events
    assert "replan" in events


# --- ADK preflight (offline wiring proof) ----------------------------------

def test_adk_preflight_reports_structure(tmp_path):
    from runtimes.adk_runtime import AdkRuntime

    report = AdkRuntime().preflight()
    assert set(report) >= {"sdk_installed", "credentials_present", "wiring_ok", "ready", "model", "tls_trust"}
    # When the SDK is installed the real Agent/Runner/content objects must assemble offline.
    if report["sdk_installed"]:
        assert report["wiring_ok"] is True
    # `ready` is true only with credentials present.
    assert report["ready"] == (report["sdk_installed"] and report["credentials_present"] and report["wiring_ok"])


# --- Optional custom CA bundle (TLS trust) ------------------------------

def test_adk_tls_defaults_to_system_store(monkeypatch):
    """No configured bundle -> default trust store, no env mutation, verification intact."""
    from runtimes.adk_runtime import AdkRuntime

    monkeypatch.delenv("SSL_CERT_FILE", raising=False)
    monkeypatch.delenv("ADK_CA_BUNDLE", raising=False)
    monkeypatch.delenv("REQUESTS_CA_BUNDLE", raising=False)
    rt = AdkRuntime()
    assert rt.ca_bundle is None
    assert rt._apply_tls_trust() == "system-default (certifi)"
    assert "SSL_CERT_FILE" not in os.environ  # default store left untouched


def test_adk_tls_uses_configured_bundle(tmp_path, monkeypatch):
    """A configured, existing bundle becomes the outbound TLS trust source."""
    from runtimes.adk_runtime import AdkRuntime

    monkeypatch.delenv("SSL_CERT_FILE", raising=False)
    monkeypatch.delenv("ADK_CA_BUNDLE", raising=False)
    bundle = tmp_path / "corp.pem"
    bundle.write_text("-----BEGIN CERTIFICATE-----\nMIIB\n-----END CERTIFICATE-----\n")
    rt = AdkRuntime(ca_bundle=str(bundle))
    desc = rt._apply_tls_trust()
    assert str(bundle) in desc
    assert os.environ["SSL_CERT_FILE"] == str(bundle)


def test_adk_tls_missing_bundle_errors(tmp_path, monkeypatch):
    """A configured-but-missing bundle fails loudly rather than silently degrading."""
    from runtimes.adk_runtime import AdkRuntime

    monkeypatch.delenv("SSL_CERT_FILE", raising=False)
    monkeypatch.delenv("ADK_CA_BUNDLE", raising=False)
    rt = AdkRuntime(ca_bundle=str(tmp_path / "does-not-exist.pem"))
    with pytest.raises(RuntimeError, match="CA bundle not found"):
        rt._apply_tls_trust()
