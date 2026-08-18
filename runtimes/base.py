"""Runtime interface plus AgentContext and AgentResult (contracts/runtime-adapter.md §1-§3)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Optional, Protocol

from orchestrator.domain import ArtifactRef, Decision, FileChange, Task

if TYPE_CHECKING:
    from agents.base import EngineeringAgent


@dataclass
class AgentContext:
    run_id: str
    requirement_id: str
    spec_version: int = 1
    graph_version: int = 1
    workspace_root: str = "./app/url_shortener"
    allowed_tools: list[str] = field(default_factory=list)
    artifacts: list[ArtifactRef] = field(default_factory=list)
    policies: dict[str, Any] = field(default_factory=dict)
    scenario: str = "greenfield"
    shared: dict[str, Any] = field(default_factory=dict)


@dataclass
class ValidationSummary:
    passed: bool
    detail: str = ""


@dataclass
class AgentResult:
    task_id: str
    status: str  # succeeded | failed | needs_approval | blocked
    outputs: list[ArtifactRef] = field(default_factory=list)
    decisions: list[Decision] = field(default_factory=list)
    produced_changes: list[FileChange] = field(default_factory=list)
    validation: Optional[ValidationSummary] = None
    error: Optional[str] = None
    payload: dict[str, Any] = field(default_factory=dict)


class Runtime(Protocol):
    name: str

    def run(self, agent: "EngineeringAgent", context: AgentContext, task: Task) -> AgentResult:
        ...
