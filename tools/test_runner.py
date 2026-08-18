"""Test-runner tool: runs pytest suites and returns a structured result."""
from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass


@dataclass
class TestResult:
    passed: bool
    returncode: int
    summary: str
    output: str


class TestRunner:
    def __init__(self, repo_root: str = ".") -> None:
        self.repo_root = repo_root

    def run(self, target: str | None = None) -> TestResult:
        args = [sys.executable, "-m", "pytest", "-q"]
        if target:
            args.append(target)
        proc = subprocess.run(
            args, cwd=self.repo_root, capture_output=True, text=True, check=False
        )
        output = proc.stdout + proc.stderr
        summary = output.strip().splitlines()[-1] if output.strip() else "(no output)"
        return TestResult(
            passed=proc.returncode == 0,
            returncode=proc.returncode,
            summary=summary,
            output=output,
        )
