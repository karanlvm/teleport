from __future__ import annotations

import subprocess
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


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
            timeout=3,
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


def get_user_email() -> str | None:
    """Read the global git user.email — used to attribute contributions."""
    try:
        result = subprocess.run(
            ["git", "config", "--global", "user.email"],
            capture_output=True, text=True, timeout=2,
        )
        return result.stdout.strip() or None
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return None


@lru_cache(maxsize=64)
def get_hot_dirs(repo_path: str, author_email: str, limit: int = 1000) -> dict[str, int]:
    """
    Return {absolute_subdir_path: file_touch_count} for commits by author_email.
    Counts how many files the author has touched in each subdir — a proxy for
    where they actually contribute within a large repo.
    """
    out = _run(
        [
            "git", "-C", repo_path, "log",
            f"--author={author_email}",
            "--name-only", "--format=",
            f"-{limit}",
        ],
        repo_path,
    )
    dir_counts: dict[str, int] = {}
    for line in out.splitlines():
        line = line.strip()
        if not line:
            continue
        parent = str(Path(line).parent)
        if parent == ".":
            continue
        full = str((Path(repo_path) / parent).resolve())
        dir_counts[full] = dir_counts.get(full, 0) + 1
    return dir_counts
