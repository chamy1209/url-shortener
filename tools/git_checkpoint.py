"""Git checkpoint / rollback tool (Constitution XV, research D9).

Creates lightweight checkpoints before significant mutation and restores a known-good
state on rollback. Degrades gracefully when git is unavailable (records intent only)
so the prototype runs end-to-end without requiring a git repository.
"""
from __future__ import annotations

import subprocess
from dataclasses import dataclass, field


@dataclass
class Checkpoint:
    label: str
    ref: str
    committed: bool


@dataclass
class GitCheckpointTool:
    repo_root: str = "."
    checkpoints: list[Checkpoint] = field(default_factory=list)

    def _git(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git", "-C", self.repo_root, *args],
            capture_output=True,
            text=True,
            check=False,
        )

    def available(self) -> bool:
        return self._git("rev-parse", "--git-dir").returncode == 0

    def init_repo(self) -> bool:
        """Initialize a git repo in repo_root (used for isolated run workspaces only).

        Only call when project policy explicitly allows initializing git for the target
        (e.g. an ephemeral ./.runs workspace). Returns True if a repo is available after.
        """
        if self.available():
            return True
        if self._git("init").returncode != 0:
            return False
        self._git("config", "user.email", "agent@local")
        self._git("config", "user.name", "agent")
        return self.available()

    def checkpoint(self, label: str) -> Checkpoint:
        if not self.available():
            cp = Checkpoint(label=label, ref="", committed=False)
            self.checkpoints.append(cp)
            return cp
        self._git("add", "-A")
        self._git(
            "-c", "user.email=agent@local", "-c", "user.name=agent",
            "commit", "-m", f"checkpoint: {label}", "--allow-empty",
        )
        ref = self._git("rev-parse", "HEAD").stdout.strip()
        cp = Checkpoint(label=label, ref=ref, committed=True)
        self.checkpoints.append(cp)
        return cp

    def rollback(self, checkpoint: Checkpoint) -> bool:
        """Restore to the given checkpoint. Returns True if a real rollback happened."""
        if not checkpoint.committed or not self.available():
            return False
        self._git("reset", "--hard", checkpoint.ref)
        self._git("clean", "-fd")
        return True

    def last_good(self) -> Checkpoint | None:
        for cp in reversed(self.checkpoints):
            if cp.committed:
                return cp
        return self.checkpoints[-1] if self.checkpoints else None
