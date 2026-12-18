"""Every path the agent touches goes through here. Model-generated paths are never trusted."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Callable


class SecurityError(Exception):
    """Raised when an action is blocked by the security layer."""


def _within(path: Path, root: Path) -> bool:
    a = os.path.normcase(str(path))
    b = os.path.normcase(str(root)).rstrip(os.sep)
    return a == b or a.startswith(b + os.sep)


class PathValidator:
    def __init__(self, allowed_dirs: Callable[[], list[str]]):
        self._allowed = allowed_dirs  # callable so settings changes apply immediately

    def allowed_roots(self) -> list[Path]:
        roots = []
        for d in self._allowed():
            if d and d.strip():
                roots.append(Path(os.path.expanduser(d.strip())).resolve())
        return roots

    def allowed_roots_existing(self) -> list[Path]:
        return [r for r in self.allowed_roots() if r.is_dir()]

    def is_allowed(self, path: Path) -> bool:
        return any(_within(path, r) for r in self.allowed_roots())

    def is_root(self, path: Path) -> bool:
        return any(os.path.normcase(str(path)) == os.path.normcase(str(r)) for r in self.allowed_roots())

    def resolve(self, raw: str | os.PathLike, must_exist: bool = False) -> Path:
        if raw is None or not str(raw).strip():
            raise SecurityError("Empty path.")
        s = str(raw).strip().strip("\"'")
        if "\x00" in s:
            raise SecurityError("Invalid path.")
        p = Path(os.path.expanduser(s))
        if ".." in p.parts:
            raise SecurityError("Paths containing '..' are not allowed.")
        if not p.is_absolute():
            parts = Path(s).parts
            base = None
            for root in self.allowed_roots():  # "Desktop/x" -> <allowed folder named Desktop>/x
                if root.name.lower() == parts[0].lower():
                    base = root.joinpath(*parts[1:])
                    break
            p = base if base is not None else Path.home() / Path(s)
        resolved = p.resolve()
        if not self.is_allowed(resolved):
            raise SecurityError(f"Access denied: {resolved} is outside the folders BizBaa OS is allowed to use.")
        if must_exist and not resolved.exists():
            raise FileNotFoundError(f"Not found: {resolved}")
        return resolved
