"""Append-only JSONL AuditWriter (OBS-001, data-model.md §B8).

Events are immutable: only append is supported. Each workflow run writes to its own
JSONL file under the audit directory, keyed by run_id (correlation id, Constitution VI).
"""
from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

# Fields that must never be written to audit logs (Constitution X: no secret leakage).
_REDACT_KEYS = {"api_key", "google_api_key", "password", "secret", "token", "credentials"}


def _redact(metadata: dict[str, Any]) -> dict[str, Any]:
    clean: dict[str, Any] = {}
    for k, v in metadata.items():
        if k.lower() in _REDACT_KEYS:
            clean[k] = "***REDACTED***"
        else:
            clean[k] = v
    return clean


class AuditWriter:
    def __init__(self, run_id: str, audit_dir: str = "./audit/runs") -> None:
        self.run_id = run_id
        self.audit_dir = audit_dir
        os.makedirs(audit_dir, exist_ok=True)
        self.path = os.path.join(audit_dir, f"{run_id}.jsonl")

    def append(
        self,
        event_type: str,
        actor: str,
        status: str = "info",
        requirement_id: str = "",
        task_id: Optional[str] = None,
        input_refs: Optional[list[str]] = None,
        output_refs: Optional[list[str]] = None,
        duration_ms: Optional[float] = None,
        metadata: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        event = {
            "event_id": str(uuid.uuid4()),
            "run_id": self.run_id,
            "requirement_id": requirement_id,
            "task_id": task_id,
            "event_type": event_type,
            "actor": actor,
            "status": status,
            "input_refs": input_refs or [],
            "output_refs": output_refs or [],
            "duration_ms": duration_ms,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "metadata": _redact(metadata or {}),
        }
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(event) + "\n")
        return event

    def read_all(self) -> list[dict[str, Any]]:
        if not os.path.exists(self.path):
            return []
        with open(self.path, "r", encoding="utf-8") as fh:
            return [json.loads(line) for line in fh if line.strip()]
