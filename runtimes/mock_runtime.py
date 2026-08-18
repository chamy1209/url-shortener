"""Deterministic mock runtime for tests (Constitution VIII, contracts/runtime-adapter.md).

Given the same (agent, context, task) it returns the same result: it simply delegates
to the agent's pure `execute` method, which is deterministic in this codebase.
"""
from __future__ import annotations

from agents.base import EngineeringAgent
from orchestrator.domain import Task
from runtimes.base import AgentContext, AgentResult


class MockRuntime:
    name = "mock"

    def run(self, agent: EngineeringAgent, context: AgentContext, task: Task) -> AgentResult:
        return agent.execute(context, task)
