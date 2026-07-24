from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

_PROJECT_MARKERS = frozenset({
    ".git",
    "package.json",
    "pyproject.toml",
    "setup.py",
    "Cargo.toml",
    "go.mod",
    "Makefile",
})


@dataclass
class Project:
    path: str
    name: str
    parent: str   # display-friendly: ~/Dev/python


def _shorten(path: Path) -> str:
    try:
        rel = path.relative_to(Path.home())
        return "~/" + str(rel)
    except ValueError:
        return str(path)


def _is_project_root(path: Path) -> bool:
    try:
        entries = set(os.listdir(path))
    except PermissionError:
        return False
    if _PROJECT_MARKERS & entries:
        return True
    # .xcodeproj detection
    return any(e.endswith(".xcodeproj") for e in entries)


def scan(
    search_paths: list[Path],
    max_depth: int,
    exclude_dirs: list[str],
) -> list[Project]:
    exclude = set(exclude_dirs)
    projects: list[Project] = []
    seen: set[str] = set()

    for root in search_paths:
        root = root.expanduser()
        if not root.is_dir():
            continue
        _walk(root, root, 0, max_depth, exclude, projects, seen)

    return projects


def _walk(
    path: Path,
    search_root: Path,
    depth: int,
    max_depth: int,
    exclude: set[str],
    projects: list[Project],
    seen: set[str],
) -> None:
    if depth > max_depth:
        return

    abs_path = str(path.resolve())
    if abs_path in seen:
        return
    seen.add(abs_path)

    if _is_project_root(path):
        parent_display = _shorten(path.parent)
        projects.append(Project(
            path=abs_path,
            name=path.name,
            parent=parent_display,
        ))
        # Don't recurse into a project root's children — avoids nested project noise
        return

    try:
        children = sorted(path.iterdir())
    except PermissionError:
        return

    for child in children:
        if not child.is_dir() or child.is_symlink():
            continue
        if child.name in exclude or child.name.startswith("."):
            continue
        _walk(child, search_root, depth + 1, max_depth, exclude, projects, seen)
