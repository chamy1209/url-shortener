"""Blocking CLI ApprovalProvider (contracts/orchestrator-cli.md §2, Constitution III/XIX).

The provider pauses the workflow, explains the action, shows risk/context, prompts for
a decision, and returns an Approval recording actor + decision + timestamp. An
`AutoApprovalProvider` supports deterministic tests (no stdin).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable

from orchestrator.domain import Approval, ApprovalDecision


@dataclass
class ApprovalRequest:
    run_id: str
    task_id: str
    agent: str
    action: str
    risk_level: str
    scope: list[str] = field(default_factory=list)
    policy_finding: str = ""
    rationale: str = ""


def _render(req: ApprovalRequest) -> str:
    return (
        f"\n=== HUMAN APPROVAL REQUIRED (run {req.run_id[:8]}, task {req.task_id}) ===\n"
        f"Agent:        {req.agent}\n"
        f"Action:       {req.action}\n"
        f"Risk level:   {req.risk_level}\n"
        f"Scope:        {', '.join(req.scope) or '(none)'}\n"
        f"Policy:       {req.policy_finding or '(none)'}\n"
        f"Rationale:    {req.rationale}\n"
    )


class CLIApprovalProvider:
    """Blocks on stdin until a human decides (y/n/v/a)."""

    def __init__(self, input_fn: Callable[[str], str] = input, actor: str = "cli-human") -> None:
        self._input = input_fn
        self.actor = actor

    def request(self, req: ApprovalRequest) -> Approval:
        print(_render(req))
        while True:
            choice = self._input("Approve this action? [y]es / [n]o / [v]iew / [a]bort : ").strip().lower()
            if choice in ("y", "yes"):
                return self._decide(req, ApprovalDecision.APPROVED, "approved via CLI")
            if choice in ("n", "no"):
                return self._decide(req, ApprovalDecision.REJECTED, "rejected via CLI")
            if choice in ("a", "abort"):
                return self._decide(req, ApprovalDecision.ABORTED, "aborted via CLI")
            if choice in ("v", "view"):
                print(_render(req))
                continue
            print("Please enter y, n, v, or a.")

    def _decide(self, req: ApprovalRequest, decision: ApprovalDecision, reason: str) -> Approval:
        return Approval(
            run_id=req.run_id,
            task_id=req.task_id,
            decision=decision,
            actor=self.actor,
            reason=reason,
            decided_at=datetime.now(timezone.utc),
        )


class AutoApprovalProvider:
    """Deterministic provider for tests: always returns a fixed decision."""

    def __init__(self, decision: ApprovalDecision = ApprovalDecision.APPROVED, actor: str = "auto") -> None:
        self.decision = decision
        self.actor = actor
        self.requests: list[ApprovalRequest] = []

    def request(self, req: ApprovalRequest) -> Approval:
        self.requests.append(req)
        return Approval(
            run_id=req.run_id,
            task_id=req.task_id,
            decision=self.decision,
            actor=self.actor,
            reason="auto decision (test)",
            decided_at=datetime.now(timezone.utc),
        )
