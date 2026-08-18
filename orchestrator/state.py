"""WorkflowState and its SQLite persistence (data-model.md §B6).

WorkflowState is the authoritative runtime view; WorkflowStateRepo persists it.
"""
from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

from orchestrator.domain import (
    Approval,
    Decision,
    TaskStatus,
    WorkflowMetrics,
    WorkflowStatus,
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class WorkflowState:
    run_id: str
    requirement_id: str
    spec_version: int = 1
    graph_version: int = 1
    current_phase: str = "initialize"
    status: WorkflowStatus = WorkflowStatus.RUNNING
    task_states: dict[str, TaskStatus] = field(default_factory=dict)
    decisions: list[Decision] = field(default_factory=list)
    approvals: list[Approval] = field(default_factory=list)
    retry_counts: dict[str, int] = field(default_factory=dict)
    artifacts: list[str] = field(default_factory=list)
    metrics: WorkflowMetrics = field(default_factory=WorkflowMetrics)
    created_at: datetime = field(default_factory=_now)
    updated_at: datetime = field(default_factory=_now)

    def set_task_status(self, task_id: str, status: TaskStatus) -> None:
        self.task_states[task_id] = status
        self.updated_at = _now()

    def to_json(self) -> str:
        return json.dumps(
            {
                "run_id": self.run_id,
                "requirement_id": self.requirement_id,
                "spec_version": self.spec_version,
                "graph_version": self.graph_version,
                "current_phase": self.current_phase,
                "status": self.status.value,
                "task_states": {k: v.value for k, v in self.task_states.items()},
                "retry_counts": self.retry_counts,
                "artifacts": self.artifacts,
                "metrics": self.metrics.as_dict(),
                "created_at": self.created_at.isoformat(),
                "updated_at": self.updated_at.isoformat(),
            }
        )


class WorkflowStateRepo:
    """SQLite-backed persistence for workflow state and transitions."""

    def __init__(self, db_path: str = "./workflow.db") -> None:
        self.db_path = db_path
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS workflow_state (
                    run_id TEXT PRIMARY KEY,
                    requirement_id TEXT,
                    status TEXT,
                    current_phase TEXT,
                    payload TEXT,
                    updated_at TEXT
                )"""
            )
            conn.execute(
                """CREATE TABLE IF NOT EXISTS state_transition (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT,
                    task_id TEXT,
                    from_status TEXT,
                    to_status TEXT,
                    at TEXT
                )"""
            )

    def save(self, state: WorkflowState) -> None:
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO workflow_state (run_id, requirement_id, status, current_phase, payload, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?)
                   ON CONFLICT(run_id) DO UPDATE SET
                       requirement_id=excluded.requirement_id,
                       status=excluded.status,
                       current_phase=excluded.current_phase,
                       payload=excluded.payload,
                       updated_at=excluded.updated_at""",
                (
                    state.run_id,
                    state.requirement_id,
                    state.status.value,
                    state.current_phase,
                    state.to_json(),
                    state.updated_at.isoformat(),
                ),
            )

    def record_transition(
        self, run_id: str, task_id: str, from_status: Optional[TaskStatus], to_status: TaskStatus
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO state_transition (run_id, task_id, from_status, to_status, at) VALUES (?, ?, ?, ?, ?)",
                (
                    run_id,
                    task_id,
                    from_status.value if from_status else None,
                    to_status.value,
                    _now().isoformat(),
                ),
            )

    def load(self, run_id: str) -> Optional[dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload FROM workflow_state WHERE run_id = ?", (run_id,)
            ).fetchone()
            return json.loads(row["payload"]) if row else None

    def transitions(self, run_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT task_id, from_status, to_status, at FROM state_transition WHERE run_id = ? ORDER BY id",
                (run_id,),
            ).fetchall()
            return [dict(r) for r in rows]
