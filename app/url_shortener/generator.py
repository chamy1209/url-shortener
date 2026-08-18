"""Base62 ShortCodeGenerator with collision retry (research.md D7).

Replaceable component (Constitution VII): any generator exposing `generate()` works.
"""
from __future__ import annotations

import secrets
from typing import Callable, Optional

_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"


class ShortCodeGenerator:
    def __init__(self, length: int = 6, alphabet: str = _ALPHABET) -> None:
        if length < 6:
            raise ValueError("short-code length must be >= 6")
        self.length = length
        self.alphabet = alphabet

    def _one(self) -> str:
        return "".join(secrets.choice(self.alphabet) for _ in range(self.length))

    def generate(self, exists: Optional[Callable[[str], bool]] = None, max_retries: int = 10) -> str:
        """Generate a unique code, retrying on collision (URL-007)."""
        for _ in range(max_retries):
            code = self._one()
            if exists is None or not exists(code):
                return code
        raise RuntimeError("could not generate a unique short code after retries")
