from __future__ import annotations

import time
from pathlib import Path
from typing import Callable

from textual import events
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.widgets import Footer, Header, Input, ListItem, ListView, Static

from .scorer import ScoredProject


def _age_label(hours: float | None) -> str:
    if hours is None:
        return ""
    if hours < 1:
        return f"{int(hours * 60)}m ago"
    if hours < 24:
        return f"{int(hours)}h ago"
    return f"{int(hours / 24)}d ago"


def _fuzzy_score(query: str, text: str) -> int:
    q = query.lower()
    t = text.lower()
    if not q:
        return 1

    qi = 0
    consecutive = 0
    bonus = 0
    first_match_at: int | None = None

    for ch in t:
        if qi < len(q) and ch == q[qi]:
            if first_match_at is None:
                first_match_at = len(t) - len(t.lstrip())
            consecutive += 1
            bonus += consecutive
            qi += 1
        else:
            consecutive = 0

    if qi < len(q):
        return 0

    prefix_bonus = max(0, 10 - (first_match_at or 0))
    return 1 + bonus + prefix_bonus


def _build_row_markup(p: ScoredProject) -> str:
    if p.is_subdir:
        prefix = "[dim]↳[/dim] "
        display_name = (p.rel_path or p.name)[:23].ljust(24)
        parent_col = f"[dim]{p.project_root_name or ''}[/dim]".ljust(26)
    else:
        prefix = "★ " if p.pinned else "  "
        display_name = p.name.ljust(24)
        parent_col = p.parent.ljust(26)

    if p.git and p.git.branch:
        branch_color = "yellow" if p.git.is_dirty else "green"
        branch = f"[{branch_color}]● {p.git.branch}[/{branch_color}]"
        dirty_flag = " *" if p.git.is_dirty else "  "
        age = _age_label(p.git.last_commit_age_hours)
    else:
        branch = "[dim]no git[/dim]"
        dirty_flag = "  "
        age = ""

    age_str = age.ljust(8)
    return f"{prefix}[bold]{display_name}[/bold]  {parent_col}  {branch}{dirty_flag}  [dim]{age_str}[/dim]"


class ProjectItem(ListItem):
    def __init__(self, project: ScoredProject) -> None:
        super().__init__()
        self.project = project

    def compose(self) -> ComposeResult:
        yield Static(_build_row_markup(self.project), markup=True)

    def refresh_markup(self) -> None:
        self.query_one(Static).update(_build_row_markup(self.project))


class TeleportApp(App[str | None]):
    CSS = """
    Screen {
        background: $surface;
    }
    #search-input {
        border: tall $accent;
        margin: 0 1;
        height: 3;
    }
    #results {
        border: round $primary;
        margin: 0 1 1 1;
    }
    #status {
        height: 1;
        margin: 0 2;
        color: $text-muted;
    }
    ListView > ListItem.--highlight {
        background: $accent 50%;
    }
    """

    BINDINGS = [
        Binding("escape", "quit_clean", "Quit", show=True),
        Binding("ctrl+r", "rescan", "Rescan", show=True),
        Binding("ctrl+p", "pin_toggle", "Pin/Unpin", show=True),
        Binding("ctrl+c", "quit_clean", "Quit", show=False),
    ]

    def __init__(self, projects: list[ScoredProject], on_select: Callable[[str], None]) -> None:
        super().__init__()
        self._all_projects = projects
        self._filtered: list[ScoredProject] = list(projects)
        self._on_select = on_select
        self._rescan_requested = False

    def compose(self) -> ComposeResult:
        yield Header(show_clock=False)
        yield Input(placeholder="  type to search...", id="search-input")
        yield Static(f"{len(self._filtered)} projects", id="status")
        yield ListView(id="results")
        yield Footer()

    def on_mount(self) -> None:
        self.title = "teleport"
        self.sub_title = "↑↓ navigate  |  Enter go  |  ESC quit  |  Ctrl+P pin"
        self._populate(self._filtered)
        self.query_one(Input).focus()

    def _populate(self, projects: list[ScoredProject]) -> None:
        lv = self.query_one(ListView)
        lv.clear()
        for p in projects:
            lv.append(ProjectItem(p))
        # Always pre-highlight the first result so Enter works immediately
        if projects:
            lv.index = 0
        self.query_one("#status", Static).update(
            f"{len(projects)} project{'s' if len(projects) != 1 else ''}"
        )

    def on_key(self, event: events.Key) -> None:
        """Route ↑↓ to the list while keeping the search input focused."""
        lv = self.query_one(ListView)
        if event.key == "down":
            lv.action_cursor_down()
            event.stop()
        elif event.key == "up":
            lv.action_cursor_up()
            event.stop()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        """Enter inside the search box selects the highlighted item."""
        self._do_select()

    def on_input_changed(self, event: Input.Changed) -> None:
        query = event.value.strip()
        if not query:
            self._filtered = list(self._all_projects)
            self._populate(self._filtered)
            return

        scored: list[tuple[int, int, ScoredProject]] = []
        for i, p in enumerate(self._all_projects):
            ms = _fuzzy_score(query, p.name) or _fuzzy_score(query, p.path)
            if ms:
                scored.append((ms, i, p))

        scored.sort(key=lambda x: (-x[0], x[1]))
        self._filtered = [x[2] for x in scored]
        self._populate(self._filtered)

    def _do_select(self) -> None:
        lv = self.query_one(ListView)
        idx = lv.index
        if idx is not None and 0 <= idx < len(self._filtered):
            chosen = self._filtered[idx]
            self._on_select(chosen.path)
            self.exit(chosen.path)

    def action_quit_clean(self) -> None:
        self.exit(None)

    def action_pin_toggle(self) -> None:
        from . import database as db

        lv = self.query_one(ListView)
        idx = lv.index
        if idx is None or idx >= len(self._filtered):
            return
        p = self._filtered[idx]
        if p.pinned:
            db.unpin(p.path)
            p.pinned = False
        else:
            db.pin(p.path)
            p.pinned = True
        item = lv.children[idx]
        if isinstance(item, ProjectItem):
            item.project = p
            item.refresh_markup()

    def action_rescan(self) -> None:
        self._rescan_requested = True
        self.notify("Rescanning projects...", title="teleport")
        self.exit(None)


def run_tui(projects: list[ScoredProject], on_select: Callable[[str], None]) -> bool:
    """Launch the TUI. Returns True if the user requested a rescan."""
    app = TeleportApp(projects, on_select)
    app.run()
    return getattr(app, "_rescan_requested", False)
