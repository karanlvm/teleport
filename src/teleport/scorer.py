from __future__ import annotations

import time
from dataclasses import dataclass

from .config import Config, ScoringConfig
from .database import ProjectRow
from .git import GitInfo, get_git_info


@dataclass
class ScoredProject:
    path: str
    name: str
    parent: str
    pinned: bool
    score: float
    git: GitInfo | None = None


def score_projects(
    projects: list[ProjectRow],
    visits_by_path: dict[str, list[float]],
    cfg: Config,
) -> list[ScoredProject]:
    now = time.time()
    sc = cfg.scoring
    scored: list[ScoredProject] = []

    for p in projects:
        visits = visits_by_path.get(p.path, [])
        frecency = _frecency(visits, now, sc.recency_halflife_hours)

        git = get_git_info(p.path)
        boost = 0.0
        if git.branch is not None:
            if git.is_dirty:
                boost += sc.git_dirty_boost
            if git.last_commit_age_hours is not None and git.last_commit_age_hours < 24:
                boost += sc.git_recent_commit_boost

        if p.pinned:
            boost += sc.pin_boost

        scored.append(ScoredProject(
            path=p.path,
            name=p.name,
            parent=p.parent,
            pinned=p.pinned,
            score=frecency + boost,
            git=git,
        ))

    scored.sort(key=lambda x: x.score, reverse=True)
    return scored[: cfg.display.max_results]


def _frecency(timestamps: list[float], now: float, halflife_hours: float) -> float:
    score = 0.0
    for ts in timestamps:
        age_hours = (now - ts) / 3600
        score += 1.0 / (1.0 + age_hours / halflife_hours)
    return score
