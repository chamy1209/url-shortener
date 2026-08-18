"""Shared orchestration domain models and enums (data-model.md §B, spec §6/§8)."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> str:
    return str(uuid.uuid4())


class RequirementType(str, Enum):
    GREENFIELD = "greenfield"
    BROWNFIELD = "brownfield"
    AMBIGUOUS = "ambiguous"
    TEST = "test"
    DOCUMENTATION = "documentation"


class Priority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class SpecStatus(str, Enum):
    DRAFT = "draft"
    BLOCKED = "blocked"
    APPROVED = "approved"
    SUPERSEDED = "superseded"


class TaskType(str, Enum):
    ANALYSIS = "analysis"
    DESIGN = "design"
    CODE = "code"
    TEST = "test"
    DOCUMENTATION = "documentation"
    VALIDATION = "validation"
    REVIEW = "review"
    RELEASE = "release"


class TaskStatus(str, Enum):
    PENDING = "pending"
    READY = "ready"
    RUNNING = "running"
    BLOCKED = "blocked"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    SKIPPED = "skipped"
    ROLLED_BACK = "rolled_back"


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class WorkflowStatus(str, Enum):
    RUNNING = "running"
    WAITING_FOR_HUMAN = "waiting_for_human"
    REPLANNING = "replanning"
    RETRYING = "retrying"
    ROLLING_BACK = "rolling_back"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    ROLLED_BACK = "rolled_back"
    SAFE_STOPPED = "safe_stopped"


class ApprovalDecision(str, Enum):
    APPROVED = "approved"
    REJECTED = "rejected"
    PENDING = "pending"
    ABORTED = "aborted"


class PolicyOutcome(str, Enum):
    ALLOW = "ALLOW"
    DENY = "DENY"
    REQUIRES_APPROVAL = "REQUIRES_APPROVAL"
    SAFE_STOP = "SAFE_STOP"


@dataclass
class ArtifactRef:
    kind: str
    ref: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class FileChange:
    path: str
    change_type: str  # create | modify | delete


@dataclass
class Requirement:
    raw_text: str
    type: RequirementType
    source: str = "cli"
    priority: Priority = Priority.MEDIUM
    id: str = field(default_factory=_uuid)
    submitted_at: datetime = field(default_factory=_now)


@dataclass
class Ambiguity:
    question: str
    reason: str
    blocking: bool = True
    id: str = field(default_factory=_uuid)
    resolution: Optional[str] = None
    resolved_by: Optional[str] = None  # agent | human | policy | None


@dataclass
class AcceptanceCriterion:
    text: str
    measurable: bool = True
    id: str = field(default_factory=_uuid)


@dataclass
class Risk:
    description: str
    level: RiskLevel = RiskLevel.LOW
    id: str = field(default_factory=_uuid)


@dataclass
class RetryPolicy:
    max_attempts: int = 2
    retryable: bool = True


@dataclass
class EngineeringSpec:
    requirement_id: str
    normalized_requirement: str
    goals: list[str] = field(default_factory=list)
    non_goals: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    constraints: list[str] = field(default_factory=list)
    ambiguities: list[Ambiguity] = field(default_factory=list)
    acceptance_criteria: list[AcceptanceCriterion] = field(default_factory=list)
    risks: list[Risk] = field(default_factory=list)
    status: SpecStatus = SpecStatus.DRAFT
    version: int = 1

    def has_blocking_ambiguity(self) -> bool:
        return any(a.blocking and not a.resolution for a in self.ambiguities)


@dataclass
class Decision:
    actor: str
    action: str
    rationale: str
    timestamp: datetime = field(default_factory=_now)
    input_refs: list[str] = field(default_factory=list)
    output_refs: list[str] = field(default_factory=list)
    id: str = field(default_factory=_uuid)


@dataclass
class Approval:
    run_id: str
    task_id: str
    decision: ApprovalDecision = ApprovalDecision.PENDING
    actor: str = "unknown"
    reason: str = ""
    id: str = field(default_factory=_uuid)
    requested_at: datetime = field(default_factory=_now)
    decided_at: Optional[datetime] = None


@dataclass
class Task:
    title: str
    task_type: TaskType
    owner_agent: str
    requirement_id: str = ""
    description: str = ""
    dependencies: list[str] = field(default_factory=list)
    status: TaskStatus = TaskStatus.PENDING
    risk_level: RiskLevel = RiskLevel.LOW
    requires_human_approval: bool = False
    retry_policy: RetryPolicy = field(default_factory=RetryPolicy)
    inputs: list[ArtifactRef] = field(default_factory=list)
    outputs: list[ArtifactRef] = field(default_factory=list)
    id: str = field(default_factory=_uuid)


@dataclass
class WorkflowMetrics:
    workflow_success_rate: float = 0.0
    task_success_rate: float = 0.0
    retry_count: int = 0
    retry_frequency: float = 0.0
    rollback_count: int = 0
    rollback_frequency: float = 0.0
    mttr_ms: float = 0.0
    e2e_latency_ms: float = 0.0
    human_wait_ms: float = 0.0
    replan_count: int = 0
    safe_stop_count: int = 0
    validation_pass_rate: float = 0.0
    avg_task_latency_ms: float = 0.0

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()
