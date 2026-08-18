"""Decision lineage persistence (Constitution VI/IX, OBS-003).

Every AgentResult that carries a decision is recorded durably so lineage is not lost when
transient Python objects are discarded. Append-only SQLite table keyed by run_id.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any, Optional

from runtimes.base import AgentResult


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class DecisionLineageRepo:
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
                """CREATE TABLE IF NOT EXISTS decision_lineage (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT,
                    task_id TEXT,
                    agent TEXT,
                    status TEXT,
                    action TEXT,
                    rationale TEXT,
                    spec_version INTEGER,
                    graph_version INTEGER,
                    artifacts TEXT,
                    validation TEXT,
                    payload TEXT,
                    at TEXT
                )"""
            )

    def record(self, run_id: str, agent: str, result: AgentResult, spec_version: int, graph_version: int) -> None:
        decision = result.decisions[0] if result.decisions else None
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO decision_lineage
                   (run_id, task_id, agent, status, action, rationale, spec_version, graph_version,
                    artifacts, validation, payload, at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    run_id,
                    result.task_id,
                    agent,
                    result.status,
                    decision.action if decision else "",
                    decision.rationale if decision else "",
                    spec_version,
                    graph_version,
                    json.dumps([c.path for c in result.produced_changes]),
                    json.dumps(result.validation.__dict__ if result.validation else None),
                    json.dumps(result.payload, default=str),
                    _now(),
                ),
            )

    def for_run(self, run_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT agent, task_id, status, action, rationale, spec_version, graph_version, at "
                "FROM decision_lineage WHERE run_id = ? ORDER BY id",
                (run_id,),
            ).fetchall()
            return [dict(r) for r in rows]


def record_agent_result(
    *,
    lineage: Optional[DecisionLineageRepo],
    audit,
    state,
    run_id: str,
    agent: str,
    result: AgentResult,
    spec_version: int,
    graph_version: int,
) -> None:
    """Persist a result into lineage + audit + in-memory state decisions."""
    if lineage is not None:
        lineage.record(run_id, agent, result, spec_version, graph_version)
    for d in result.decisions:
        state.decisions.append(d)
    if result.decisions and audit is not None:
        d = result.decisions[0]
        audit.append(
            "decision_recorded",
            actor="lineage",
            status=result.status,
            task_id=result.task_id,
            metadata={"agent": agent, "action": d.action, "rationale": d.rationale, "spec_version": spec_version, "graph_version": graph_version},
        )
