"""PolicyEvaluator: externalized policy + autonomy-level enforcement.

Constitution XII (policy as configuration) and ORCH-012 (controlled autonomy).
Loads `policies/*.yaml` and the `autonomy_levels` block from config, then evaluates an
action to one of ALLOW / DENY / REQUIRES_APPROVAL / SAFE_STOP. Agents must not override
a deterministic DENY/SAFE_STOP (contracts/runtime-adapter.md §6).
"""
from __future__ import annotations

import glob
import os
from dataclasses import dataclass, field
from typing import Any

import yaml

from orchestrator.domain import PolicyOutcome

# Built-in autonomy boundaries (mirrors config.yaml autonomy_levels). Used when the caller
# does not supply an explicit map so read-only analysis is never fail-closed by accident.
DEFAULT_AUTONOMY_LEVELS: dict[str, Any] = {
    "LOW": {
        "allowed": ["read_spec", "inspect_repo", "generate_analysis", "run_tests"],
        "approval_required": ["modify_code", "create_file", "execute_command", "rollback", "release_transition"],
    },
    "MEDIUM": {
        "allowed": ["read_spec", "inspect_repo", "generate_analysis", "run_tests", "create_file", "modify_code"],
        "approval_required": ["execute_command", "rollback", "release_transition", "destructive_operation"],
    },
    "HIGH": {
        "allowed": ["read_spec", "inspect_repo", "generate_analysis", "run_tests", "create_file", "modify_code", "execute_command"],
        "approval_required": ["rollback", "release_transition", "destructive_operation"],
    },
}


@dataclass
class PolicyDecision:
    outcome: PolicyOutcome
    rule: str
    reason: str


@dataclass
class PolicyEvaluator:
    policies: dict[str, Any] = field(default_factory=dict)
    autonomy_levels: dict[str, Any] = field(default_factory=lambda: dict(DEFAULT_AUTONOMY_LEVELS))

    @classmethod
    def load(cls, policies_dir: str = "./policies", autonomy_levels: dict[str, Any] | None = None) -> "PolicyEvaluator":
        merged: dict[str, Any] = {}
        for path in sorted(glob.glob(os.path.join(policies_dir, "*.yaml"))):
            with open(path, "r", encoding="utf-8") as fh:
                data = yaml.safe_load(fh) or {}
            merged[os.path.splitext(os.path.basename(path))[0]] = data
        return cls(policies=merged, autonomy_levels=autonomy_levels or dict(DEFAULT_AUTONOMY_LEVELS))

    def evaluate(self, action: str, context: dict[str, Any] | None = None) -> PolicyDecision:
        context = context or {}
        level = context.get("autonomy_level", "LOW")

        # 1. Hard denies / safe-stops from explicit policy files take precedence.
        cmd = self.policies.get("command-execution", {})
        if action in set(cmd.get("denied", [])):
            return PolicyDecision(PolicyOutcome.DENY, "command-execution.denied", f"'{action}' is denied")
        if action in set(cmd.get("safe_stop", [])):
            return PolicyDecision(PolicyOutcome.SAFE_STOP, "command-execution.safe_stop", f"'{action}' triggers safe-stop")

        # 2. Autonomy-level boundaries (ORCH-012).
        rules = self.autonomy_levels.get(level, {})
        if action in set(rules.get("approval_required", [])):
            return PolicyDecision(
                PolicyOutcome.REQUIRES_APPROVAL,
                f"autonomy_levels.{level}.approval_required",
                f"action '{action}' requires approval at autonomy level {level}",
            )
        if action in set(rules.get("allowed", [])):
            return PolicyDecision(
                PolicyOutcome.ALLOW,
                f"autonomy_levels.{level}.allowed",
                f"action '{action}' permitted at autonomy level {level}",
            )

        # 3. Explicitly-allowed commands (e.g. run_tests, git_checkpoint).
        if action in set(cmd.get("allowed", [])):
            return PolicyDecision(PolicyOutcome.ALLOW, "command-execution.allowed", f"'{action}' permitted")

        # 4. Change-control default for mutations not explicitly listed.
        change = self.policies.get("change-control", {})
        if action in set(change.get("requires_approval", [])):
            return PolicyDecision(PolicyOutcome.REQUIRES_APPROVAL, "change-control.requires_approval", f"'{action}' requires approval")

        # 5. Fail-closed default: unknown actions require approval (never silent allow).
        return PolicyDecision(
            PolicyOutcome.REQUIRES_APPROVAL,
            "default.fail_closed",
            f"action '{action}' not explicitly allowed; requires approval",
        )
