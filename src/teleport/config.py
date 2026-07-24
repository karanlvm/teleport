from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib  # type: ignore[no-redef]

import tomli_w

CONFIG_PATH = Path.home() / ".config" / "teleport" / "config.toml"

_DEFAULT: dict = {
    "paths": {
        "search": [
            str(Path.home() / "Developer"),
            str(Path.home() / "Work"),
            str(Path.home() / "Desktop"),
            str(Path.home() / "Projects"),
        ],
        "max_depth": 4,
        "exclude_dirs": [
            "node_modules", ".git", ".venv", "venv",
            "__pycache__", "dist", "build", ".DS_Store",
        ],
    },
    "scoring": {
        "recency_halflife_hours": 24,
        "git_dirty_boost": 15,
        "git_recent_commit_boost": 5,
        "pin_boost": 1000,
    },
    "display": {
        "max_results": 100,
    },
}


@dataclass
class PathsConfig:
    search: list[str] = field(default_factory=list)
    max_depth: int = 4
    exclude_dirs: list[str] = field(default_factory=list)


@dataclass
class ScoringConfig:
    recency_halflife_hours: float = 24.0
    git_dirty_boost: float = 15.0
    git_recent_commit_boost: float = 5.0
    pin_boost: float = 1000.0


@dataclass
class DisplayConfig:
    max_results: int = 100


@dataclass
class Config:
    paths: PathsConfig = field(default_factory=PathsConfig)
    scoring: ScoringConfig = field(default_factory=ScoringConfig)
    display: DisplayConfig = field(default_factory=DisplayConfig)

    def search_paths(self) -> list[Path]:
        return [Path(p).expanduser() for p in self.paths.search]


def load() -> Config:
    if not CONFIG_PATH.exists():
        _write_default()

    with CONFIG_PATH.open("rb") as f:
        raw = tomllib.load(f)

    p = raw.get("paths", {})
    s = raw.get("scoring", {})
    d = raw.get("display", {})

    return Config(
        paths=PathsConfig(
            search=p.get("search", _DEFAULT["paths"]["search"]),
            max_depth=p.get("max_depth", 4),
            exclude_dirs=p.get("exclude_dirs", _DEFAULT["paths"]["exclude_dirs"]),
        ),
        scoring=ScoringConfig(
            recency_halflife_hours=s.get("recency_halflife_hours", 24),
            git_dirty_boost=s.get("git_dirty_boost", 15),
            git_recent_commit_boost=s.get("git_recent_commit_boost", 5),
            pin_boost=s.get("pin_boost", 1000),
        ),
        display=DisplayConfig(
            max_results=d.get("max_results", 100),
        ),
    )


def add_search_path(new_path: str) -> None:
    cfg = load()
    expanded = str(Path(new_path).expanduser())
    if expanded in cfg.paths.search:
        print(f"Path already in config: {expanded}")
        return
    cfg.paths.search.append(expanded)
    _save(cfg)
    print(f"Added search path: {expanded}")


def _save(cfg: Config) -> None:
    data = {
        "paths": {
            "search": cfg.paths.search,
            "max_depth": cfg.paths.max_depth,
            "exclude_dirs": cfg.paths.exclude_dirs,
        },
        "scoring": {
            "recency_halflife_hours": cfg.scoring.recency_halflife_hours,
            "git_dirty_boost": cfg.scoring.git_dirty_boost,
            "git_recent_commit_boost": cfg.scoring.git_recent_commit_boost,
            "pin_boost": cfg.scoring.pin_boost,
        },
        "display": {
            "max_results": cfg.display.max_results,
        },
    }
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with CONFIG_PATH.open("wb") as f:
        tomli_w.dump(data, f)


def _write_default() -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with CONFIG_PATH.open("wb") as f:
        tomli_w.dump(_DEFAULT, f)
