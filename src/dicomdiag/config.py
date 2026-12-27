"""Runtime configuration: allowed directories and file-size cap.

Allowlists come from ``DICOMDIAG_ALLOWED_DIRS`` (``os.pathsep``-separated);
when unset, only the current working directory is readable. The size cap
comes from ``DICOMDIAG_MAX_FILE_BYTES`` (default 512 MiB). Error messages
never echo a full requested path — only the basename — so identifying
directory names cannot leak into logs or tool output.
"""

from __future__ import annotations

import os
from pathlib import Path

DEFAULT_MAX_FILE_BYTES = 512 * 1024 * 1024


class PathNotAllowedError(PermissionError):
    def __init__(self, name: str):
        super().__init__(f"file '{name}' is outside the allowed directories")
        self.file_name = name

    def to_dict(self) -> dict:
        return {"error": "path_not_allowed", "file": self.file_name, "message": str(self)}


class FileTooLargeError(ValueError):
    def __init__(self, name: str, size: int, limit: int):
        super().__init__(f"file '{name}' is {size} bytes, exceeding the {limit}-byte limit")
        self.file_name = name
        self.size = size
        self.limit = limit

    def to_dict(self) -> dict:
        return {
            "error": "file_too_large",
            "file": self.file_name,
            "size": self.size,
            "limit": self.limit,
            "message": str(self),
        }


def allowed_dirs() -> list[Path]:
    raw = os.environ.get("DICOMDIAG_ALLOWED_DIRS", "")
    parts = [p.strip() for p in raw.split(os.pathsep) if p.strip()]
    dirs = [Path(p).expanduser() for p in parts] if parts else [Path.cwd()]
    return [d.resolve() for d in dirs]


def max_file_bytes() -> int:
    raw = os.environ.get("DICOMDIAG_MAX_FILE_BYTES", "")
    try:
        value = int(raw) if raw else DEFAULT_MAX_FILE_BYTES
    except ValueError:
        return DEFAULT_MAX_FILE_BYTES
    return value if value > 0 else DEFAULT_MAX_FILE_BYTES


def resolve_allowed_path(path: str | Path) -> Path:
    resolved = Path(path).expanduser().resolve()
    if any(resolved == d or resolved.is_relative_to(d) for d in allowed_dirs()):
        return resolved
    raise PathNotAllowedError(resolved.name)


def read_allowed_file(path: str | Path) -> bytes:
    resolved = resolve_allowed_path(path)
    size = resolved.stat().st_size
    limit = max_file_bytes()
    if size > limit:
        raise FileTooLargeError(resolved.name, size, limit)
    return resolved.read_bytes()
