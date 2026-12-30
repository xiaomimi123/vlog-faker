"""Workspace root resolution, path sandboxing, and safe JSON reading helpers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional


def get_workspace_root(root: Optional[Path | str] = None) -> Path:
    if root is not None:
        return Path(root).resolve()
    return Path.cwd().resolve()


def safe_resolve(path_input: str | Path, root: Optional[Path | str] = None) -> Path:
    """Resolve a path and ensure it stays strictly inside the workspace root."""
    base = get_workspace_root(root)
    raw = Path(path_input)
    resolved = raw.resolve() if raw.is_absolute() else (base / raw).resolve()
    if not resolved.is_relative_to(base):
        raise PermissionError(f"Access outside workspace root is forbidden: {path_input}")
    return resolved


def rel_to_root(path: Path, root: Optional[Path | str] = None) -> str:
    base = get_workspace_root(root)
    try:
        return str(path.resolve().relative_to(base))
    except ValueError:
        return str(path)


def _read_json_safe(path: Optional[Path], default: Any = None) -> Any:
    if not path or not path.is_file():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default
