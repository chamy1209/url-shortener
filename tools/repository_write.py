"""Controlled repository write tool (Constitution X, XV, XVIII).

Agents never touch the filesystem directly. All mutations flow through this tool, which
confines writes to an approved workspace root, prevents path traversal, validates each
proposed change, and reports exactly what was created/modified/deleted.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Literal, Optional

Operation = Literal["create", "modify", "delete"]

# Operations considered destructive and requiring explicit authorization.
DESTRUCTIVE_OPS = {"delete"}


@dataclass
class ProposedChange:
    path: str  # relative to workspace root
    operation: Operation
    content: Optional[str] = None
    reason: str = ""


@dataclass
class AppliedChange:
    path: str
    operation: Operation
    reason: str
    bytes_written: int = 0


class ScopeViolation(PermissionError):
    """Raised when a change escapes the approved workspace or allowed file set."""


class RepositoryWriteTool:
    def __init__(self, workspace_root: str, allowed_paths: Optional[list[str]] = None) -> None:
        self.workspace_root = os.path.abspath(workspace_root)
        os.makedirs(self.workspace_root, exist_ok=True)
        # If provided, restrict writes to this explicit allow-list (relative paths).
        self.allowed_paths = set(allowed_paths) if allowed_paths else None

    def _resolve(self, rel_path: str) -> str:
        if os.path.isabs(rel_path):
            raise ScopeViolation(f"absolute paths are not allowed: {rel_path}")
        target = os.path.abspath(os.path.join(self.workspace_root, rel_path))
        root = self.workspace_root + os.sep
        if target != self.workspace_root and not target.startswith(root):
            raise ScopeViolation(f"path escapes workspace: {rel_path}")
        return target

    def validate(self, changes: list[ProposedChange], allow_destructive: bool = False) -> None:
        for change in changes:
            self._resolve(change.path)  # traversal / scope check
            if self.allowed_paths is not None and change.path not in self.allowed_paths:
                raise ScopeViolation(f"path not in approved plan: {change.path}")
            if change.operation in DESTRUCTIVE_OPS and not allow_destructive:
                raise ScopeViolation(
                    f"destructive operation '{change.operation}' on {change.path} requires authorization"
                )
            if change.operation in ("create", "modify") and change.content is None:
                raise ValueError(f"{change.operation} requires content: {change.path}")

    def apply_changes(
        self, changes: list[ProposedChange], allow_destructive: bool = False
    ) -> list[AppliedChange]:
        self.validate(changes, allow_destructive=allow_destructive)
        applied: list[AppliedChange] = []
        for change in changes:
            target = self._resolve(change.path)
            if change.operation == "delete":
                if os.path.exists(target):
                    os.remove(target)
                applied.append(AppliedChange(change.path, "delete", change.reason))
                continue
            os.makedirs(os.path.dirname(target), exist_ok=True)
            data = change.content or ""
            with open(target, "w", encoding="utf-8") as fh:
                fh.write(data)
            applied.append(
                AppliedChange(change.path, change.operation, change.reason, len(data.encode("utf-8")))
            )
        return applied

    def read(self, rel_path: str) -> str:
        with open(self._resolve(rel_path), "r", encoding="utf-8") as fh:
            return fh.read()

    def exists(self, rel_path: str) -> bool:
        return os.path.exists(self._resolve(rel_path))
