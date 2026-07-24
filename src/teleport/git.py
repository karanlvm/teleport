from __future__ import annotations

import subprocess
import time
from dataclasses import dataclass
from functools import lru_cache


@dataclass
class GitInfo:
    branch: str | None
    is_dirty: bool
    last_commit_age_hours: float | None


def _run(args: list[str], cwd: str) -> str:
    try:
        result = subprocess.run(
            args,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=2,
        )
        return result.stdout.strip() if result.returncode == 0 else ""
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return ""


@lru_cache(maxsize=512)
def get_git_info(path: str) -> GitInfo:
    branch = _run(["git", "-C", path, "rev-parse", "--abbrev-ref", "HEAD"], path)
    if not branch:
        return GitInfo(branch=None, is_dirty=False, last_commit_age_hours=None)

    dirty_output = _run(["git", "-C", path, "status", "--porcelain"], path)
    is_dirty = bool(dirty_output)

    commit_ts_str = _run(["git", "-C", path, "log", "-1", "--format=%ct"], path)
    last_commit_age_hours: float | None = None
    if commit_ts_str:
        try:
            age_secs = time.time() - float(commit_ts_str)
            last_commit_age_hours = age_secs / 3600
        except ValueError:
            pass

    return GitInfo(branch=branch, is_dirty=is_dirty, last_commit_age_hours=last_commit_age_hours)
