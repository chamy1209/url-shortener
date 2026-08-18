"""Orchestrator CLI: run, status, metrics, audit, replay, --runtime.

contracts/orchestrator-cli.md §1. Selects the runtime (adk default | mock) and drives
scenario workflows. Exit codes: 0 success, 2 safe-stop, 3 failed-after-recovery,
4 rejected-approval.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any, Optional

import yaml

from orchestrator.engine import EngineConfig, WorkflowEngine
from orchestrator.metrics import compute_metrics
from orchestrator.state import WorkflowStateRepo
from tools.approval import AutoApprovalProvider, CLIApprovalProvider
from tools.audit import AuditWriter

# Registered demonstration scenarios (SCN-001/002/003).
SCENARIOS: dict[str, str] = {
    "greenfield": "Build a URL shortener with create, redirect, analytics, delete, and health.",
    "brownfield": "Add optional URL expiration to the existing URL shortener without breaking redirect.",
    "ambiguous": "Make popular URLs redirect faster.",
}


def load_config(path: str = "./config.yaml") -> dict[str, Any]:
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def _select_runtime(name: str, config: dict[str, Any] | None = None):
    if name == "mock":
        from runtimes.mock_runtime import MockRuntime

        return MockRuntime()
    from runtimes.adk_runtime import AdkRuntime

    runtime_cfg = (config or {}).get("runtime", {})
    # Optional: custom CA bundle for TLS-intercepting proxies. Absent => default trust.
    return AdkRuntime(
        model=(config or {}).get("models", {}).get("default"),
        ca_bundle=runtime_cfg.get("ca_bundle"),
    )


def _build_engine(config: dict[str, Any], runtime_name: str, interactive: bool) -> WorkflowEngine:
    wf = config.get("workflow", {})
    audit_cfg = config.get("audit", {})
    persistence = config.get("persistence", {})
    workspace = config.get("workspace", {})
    engine_config = EngineConfig(
        max_retry_attempts=wf.get("max_retry_attempts", 2),
        require_release_approval=wf.get("require_release_approval", True),
        audit_dir=audit_cfg.get("dir", "./audit/runs"),
        workflow_db=persistence.get("workflow_sqlite_path", "./workflow.db"),
        repo_root=workspace.get("repo_root", "."),
        policies_dir=config.get("policies", {}).get("dir", "./policies"),
        runs_dir=workspace.get("runs_dir", "./.runs"),
        parallel_execution=wf.get("parallel_execution_enabled", True),
        init_workspace_git=workspace.get("init_workspace_git", True),
        autonomy_levels=config.get("autonomy_levels", {}),
    )
    approval = CLIApprovalProvider() if interactive else AutoApprovalProvider()
    return WorkflowEngine(
        runtime=_select_runtime(runtime_name, config),
        config=engine_config,
        approval_provider=approval,
    )


def cmd_run(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    runtime_name = args.runtime or config.get("runtime", {}).get("provider", "adk")

    # Resolve the requirement: explicit free-form text/file wins over a preset scenario.
    requirement_file = getattr(args, "requirement_file", None)
    if requirement_file:
        with open(requirement_file, "r", encoding="utf-8") as fh:
            requirement = fh.read()
        scenario = args.scenario or "custom"
    elif args.requirement:
        requirement = args.requirement
        # Back-compat: a --requirement value that points at an existing file is read in.
        if os.path.isfile(requirement):
            with open(requirement, "r", encoding="utf-8") as fh:
                requirement = fh.read()
        scenario = args.scenario or "custom"
    else:
        scenario = args.scenario or "greenfield"
        requirement = SCENARIOS[scenario]

    if not requirement.strip():
        print("error: empty requirement", file=sys.stderr)
        return 2

    # Non-interactive when using the mock runtime (deterministic CI runs).
    interactive = runtime_name != "mock" and not args.no_approval
    engine = _build_engine(config, runtime_name, interactive)
    result = engine.run_scenario(scenario, requirement, kind=args.kind)
    print(f"run_id: {result.run_id}")
    print(f"scenario: {scenario}")
    print(f"status: {result.status.value}")
    print(f"exit_code: {result.exit_code}")
    if result.summary:
        print("summary:")
        print(json.dumps(result.summary, indent=2, default=str))
    return result.exit_code


def cmd_adk_check(args: argparse.Namespace) -> int:
    """Offline readiness probe for the live Google ADK runtime."""
    from runtimes.adk_runtime import AdkRuntime

    config = load_config(args.config)
    runtime_cfg = config.get("runtime", {})
    runtime = AdkRuntime(
        model=config.get("models", {}).get("default"),
        ca_bundle=runtime_cfg.get("ca_bundle"),
    )
    report = runtime.preflight()
    print(json.dumps(report, indent=2))
    return 0 if report["ready"] else 1


def _audit_for(run_id: str, config: dict[str, Any]) -> AuditWriter:
    audit_dir = config.get("audit", {}).get("dir", "./audit/runs")
    return AuditWriter(run_id, audit_dir)


def cmd_status(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    repo = WorkflowStateRepo(config.get("persistence", {}).get("workflow_sqlite_path", "./workflow.db"))
    state = repo.load(args.run)
    if state is None:
        print(f"No state found for run {args.run}")
        return 1
    print(json.dumps({"status": state["status"], "phase": state["current_phase"]}, indent=2))
    return 0


def cmd_metrics(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    events = _audit_for(args.run, config).read_all()
    if not events:
        print(f"No audit events for run {args.run}")
        return 1
    metrics = compute_metrics(events)
    print(json.dumps(metrics.as_dict(), indent=2))
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    events = _audit_for(args.run, config).read_all()
    if args.tail:
        events = events[-args.tail:]
    for e in events:
        print(json.dumps(e, default=str))
    return 0


def cmd_replay(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    events = _audit_for(args.run, config).read_all()
    if not events:
        print(f"No audit events for run {args.run}")
        return 1
    print(f"=== Lineage for run {args.run} ===")
    for e in events:
        print(f"{e['timestamp']}  {e['event_type']:<22} {e['actor']:<14} {e.get('status','')}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cli.py", description="Agentic orchestrator CLI")
    parser.add_argument("--config", default="./config.yaml")
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="Start a new workflow run")
    p_run.add_argument("--requirement", help="Free-form requirement text (or a path to a file)")
    p_run.add_argument("--requirement-file", help="Path to a file containing the requirement")
    p_run.add_argument("--scenario", choices=list(SCENARIOS), help="Demonstration scenario preset")
    p_run.add_argument(
        "--kind",
        choices=["greenfield", "brownfield"],
        help="Engineering mode for free-form requirements (default: greenfield)",
    )
    p_run.add_argument("--runtime", choices=["adk", "mock"], help="Runtime override")
    p_run.add_argument("--no-approval", action="store_true", help="Auto-approve (non-interactive)")
    p_run.set_defaults(func=cmd_run)

    p_adk = sub.add_parser("adk-check", help="Offline readiness probe for the live ADK runtime")
    p_adk.set_defaults(func=cmd_adk_check)

    for name, func, helptext in [
        ("status", cmd_status, "Show run status"),
        ("metrics", cmd_metrics, "Show reliability metrics"),
        ("replay", cmd_replay, "Reconstruct decision lineage"),
    ]:
        sp = sub.add_parser(name, help=helptext)
        sp.add_argument("--run", required=True)
        sp.set_defaults(func=func)

    p_audit = sub.add_parser("audit", help="Show audit events")
    p_audit.add_argument("--run", required=True)
    p_audit.add_argument("--tail", type=int, default=0)
    p_audit.set_defaults(func=cmd_audit)
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
