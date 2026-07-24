from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path

from .config import Config
from .database import ProjectRow
from .git import GitInfo, get_git_info, get_hot_dirs


@dataclass
class ScoredProject:
    path: str
    name: str
    parent: str
    pinned: bool
    score: float
    git: GitInfo | None = None
    is_subdir: bool = False
    project_root_name: str | None = None  # parent project name, shown in TUI for subdirs
    rel_path: str | None = None           # path relative to project root, for display


def build_candidates(
    project_rows: list[ProjectRow],
    visits_by_path: dict[str, list[float]],
    all_visited_paths: list[str],
    cfg: Config,
    author_email: str | None = None,
) -> list[ScoredProject]:
    """
    Merge project roots + frequently-visited subdirs + git-contributed subdirs
    into a single scored list, sorted by score descending.

    Subdirs are included when they appear in visit history (via chpwd hook) or
    in git log for the given author — whichever fires first. This lets teleport
    surface ~/Work/big-repo/packages/auth above the root when that's where you
    actually live.
    """
    now = time.time()
    sc = cfg.scoring

    root_map: dict[str, ProjectRow] = {p.path: p for p in project_rows}
    root_paths = set(root_map)

    # --- collect subdir candidates ---
    # key: absolute subdir path  value: (parent_root_path, pinned)
    subdir_candidates: dict[str, str] = {}

    # 1. From visit history: any path that is inside a known project root
    for visited in all_visited_paths:
        if visited in root_paths:
            continue
        vp = Path(visited)
        if not vp.is_dir():
            continue
        for root in root_paths:
            try:
                vp.relative_to(root)
                subdir_candidates[visited] = root
                break
            except ValueError:
                continue

    # 2. From git contribution analysis (retroactive — works even before you've cd'd there)
    if author_email:
        for root_path in root_paths:
            hot = get_hot_dirs(root_path, author_email)
            for subdir_abs, _count in hot.items():
                if subdir_abs not in root_paths and subdir_abs not in subdir_candidates:
                    if Path(subdir_abs).is_dir():
                        subdir_candidates[subdir_abs] = root_path

    # --- score project roots ---
    scored: list[ScoredProject] = []

    for p in project_rows:
        visits = visits_by_path.get(p.path, [])
        frecency = _frecency(visits, now, sc.recency_halflife_hours)

        git = get_git_info(p.path)
        boost = _git_boost(git, sc)
        if p.pinned:
            boost += sc.pin_boost

        scored.append(ScoredProject(
            path=p.path,
            name=p.name,
            parent=p.parent,
            pinned=p.pinned,
            score=frecency + boost,
            git=git,
            is_subdir=False,
        ))

    # --- score subdirs ---
    # Git info comes from the parent repo root (same branch/dirty state)
    for subdir_path, root_path in subdir_candidates.items():
        visits = visits_by_path.get(subdir_path, [])

        # Git contribution count as an extra frecency-like signal
        git_contribution_score = 0.0
        if author_email:
            hot = get_hot_dirs(root_path, author_email)
            count = hot.get(subdir_path, 0)
            # Normalise: each commit-touched file = 0.5 frecency points
            git_contribution_score = count * 0.5

        frecency = _frecency(visits, now, sc.recency_halflife_hours)
        git = get_git_info(root_path)
        boost = _git_boost(git, sc)

        root_row = root_map.get(root_path)
        pinned = root_row.pinned if root_row else False
        if pinned:
            boost += sc.pin_boost

        try:
            rel = str(Path(subdir_path).relative_to(root_path))
        except ValueError:
            rel = Path(subdir_path).name

        display_name = Path(subdir_path).name
        root_name = Path(root_path).name

        scored.append(ScoredProject(
            path=subdir_path,
            name=display_name,
            parent=_shorten(Path(subdir_path).parent),
            pinned=pinned,
            score=frecency + git_contribution_score + boost,
            git=git,
            is_subdir=True,
            project_root_name=root_name,
            rel_path=rel,
        ))

    scored.sort(key=lambda x: x.score, reverse=True)
    return scored[: cfg.display.max_results]


# Keep the original score_projects for backwards compat (used in tests / record mode)
def score_projects(
    projects: list[ProjectRow],
    visits_by_path: dict[str, list[float]],
    cfg: Config,
) -> list[ScoredProject]:
    return build_candidates(projects, visits_by_path, [], cfg, author_email=None)


def _frecency(timestamps: list[float], now: float, halflife_hours: float) -> float:
    score = 0.0
    for ts in timestamps:
        age_hours = (now - ts) / 3600
        score += 1.0 / (1.0 + age_hours / halflife_hours)
    return score


def _git_boost(git: GitInfo, sc) -> float:
    boost = 0.0
    if git.branch is not None:
        if git.is_dirty:
            boost += sc.git_dirty_boost
        if git.last_commit_age_hours is not None and git.last_commit_age_hours < 24:
            boost += sc.git_recent_commit_boost
    return boost


def _shorten(path: Path) -> str:
    try:
        return "~/" + str(path.relative_to(Path.home()))
    except ValueError:
        return str(path)
