"""Agent contract tests: structured outputs + least-privilege enforcement (T031)."""
from __future__ import annotations

from agents.base import AUTONOMY_TOOLS
from agents.codebase import CodebaseAgent
from agents.documentation import DocumentationAgent
from agents.implementation import ImplementationAgent
from agents.requirement import RequirementAgent
from agents.review import ReviewAgent
from agents.security import SecurityAgent
from orchestrator.domain import Task, TaskType
from runtimes.base import AgentContext
from runtimes.mock_runtime import MockRuntime
from tools.registry import ToolPermissionError, ToolRegistry


def _ctx(**shared):
    return AgentContext(run_id="r", requirement_id="r", shared=dict(shared))


def _task():
    return Task(title="t", task_type=TaskType.ANALYSIS, owner_agent="x")


def test_requirement_agent_detects_blocking_ambiguity():
    result = RequirementAgent().execute(_ctx(requirement_text="make popular urls faster"), _task())
    assert result.status == "blocked"
    assert result.payload["ambiguities"]


def test_requirement_agent_normalizes_clear_requirement():
    result = RequirementAgent().execute(_ctx(requirement_text="create redirect analytics"), _task())
    assert result.status == "succeeded"


def test_mock_runtime_is_deterministic():
    agent = RequirementAgent()
    ctx = _ctx(requirement_text="create redirect analytics")
    t = _task()
    r1 = MockRuntime().run(agent, ctx, t)
    r2 = MockRuntime().run(agent, ctx, t)
    assert r1.status == r2.status == "succeeded"


def test_structured_output_shape():
    result = DocumentationAgent().execute(_ctx(), _task())
    assert result.task_id == _task().task_type.value or result.task_id  # has task id
    assert result.decisions and result.decisions[0].actor == "documentation"


def test_least_privilege_agents_constrained_by_autonomy_level():
    # Read-only agents must not carry mutation tools.
    for agent in (RequirementAgent(), ReviewAgent(), SecurityAgent(), CodebaseAgent(), DocumentationAgent()):
        assert "modify_code" not in agent.allowed_tools
        assert set(agent.allowed_tools).issubset(set(AUTONOMY_TOOLS[agent.autonomy_level]))
    # Implementation agent (MEDIUM) may create/modify but not execute_command.
    impl = ImplementationAgent()
    assert "modify_code" in impl.allowed_tools
    assert "execute_command" not in impl.allowed_tools


def test_tool_registry_enforces_permissions():
    reg = ToolRegistry()
    reg.register("modify_code", lambda: "done")
    assert reg.invoke("modify_code", ["modify_code"]) == "done"
    try:
        reg.invoke("modify_code", ["read_spec"])
        assert False, "expected ToolPermissionError"
    except ToolPermissionError:
        pass
