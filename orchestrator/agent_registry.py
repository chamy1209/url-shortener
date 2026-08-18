"""Agent registry: maps owner-agent names to agent instances for the scheduler path.

Keeps the engine from hard-coding a linear agent sequence. The executor resolves a task's
`owner_agent` to an instance here. TestingAgent is constructed with the injected runner.
"""
from __future__ import annotations

from typing import Optional

from agents.architecture import ArchitectureAgent
from agents.base import EngineeringAgent
from agents.codebase import CodebaseAgent
from agents.documentation import DocumentationAgent
from agents.implementation import ImplementationAgent
from agents.release import ReleaseAgent
from agents.repair import RepairAgent
from agents.review import ReviewAgent
from agents.security import SecurityAgent
from agents.testing import TestingAgent


class AgentRegistry:
    def __init__(self, test_runner=None, test_target: Optional[str] = None, policy_evaluator=None) -> None:
        self._agents: dict[str, EngineeringAgent] = {
            "architecture": ArchitectureAgent(),
            "codebase": CodebaseAgent(),
            "security": SecurityAgent(evaluator=policy_evaluator),
            "implementation": ImplementationAgent(),
            "testing": TestingAgent(test_runner=test_runner, target=test_target),
            "documentation": DocumentationAgent(),
            "review": ReviewAgent(),
            "release": ReleaseAgent(),
            "repair": RepairAgent(),
        }

    def get(self, owner_agent: str) -> EngineeringAgent:
        if owner_agent not in self._agents:
            raise KeyError(f"no agent registered for '{owner_agent}'")
        return self._agents[owner_agent]
