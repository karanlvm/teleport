# teleport

Smart project teleportation — fuzzy TUI to jump between dev directories instantly.

```
╔══════════════════════════════════════════════════════════════╗
║  teleport                                        ESC to quit ║
╠══════════════════════════════════════════════════════════════╣
║  > lo_                                                       ║
╠══════════════════════════════════════════════════════════════╣
║  ★ lobby.gg          ~/Desktop     ● main   2h ago           ║
║    portfolio         ~/Desktop/Code ● feat  1d ago           ║
║    nakama-code       ~/Desktop     ● main   3d ago           ║
╚══════════════════════════════════════════════════════════════╝
```

Two keystrokes to land in any project: `teleport` → type a couple letters → Enter.

## How it works

- Scans your configured dev paths for project roots (`.git`, `package.json`, `pyproject.toml`, etc.)
- Ranks by **frecency** (frequency × recency decay) + **git boosts** (dirty working tree = active work → floats up)
- Launches a live fuzzy-searchable TUI — filter updates on every keystroke
- On Enter: prints the path to stdout; the shell function `cd`s there

## Install

```bash
pip install -e .
```

Then add the shell function so `teleport` can change your directory:

```bash
teleport install-shell
# follow the printed instructions to source into ~/.zshrc or ~/.bashrc
```

## Usage

```bash
teleport                     # open TUI
teleport rescan              # force re-scan all paths (auto-scans every 30min)
teleport add-path ~/NewWork  # add a new search directory
teleport pin /path/to/proj   # pin project to top of list
teleport unpin /path/to/proj # remove pin
teleport record /path        # manually record a visit (for shell hooks)
teleport install-shell       # print shell integration snippet
```

### TUI keybinds

| Key       | Action                    |
|-----------|---------------------------|
| Type      | Live fuzzy filter         |
| ↑ / ↓     | Navigate results          |
| Enter     | Jump to project           |
| Ctrl+P    | Pin / unpin selected      |
| Ctrl+R    | Force rescan & refresh    |
| ESC       | Quit without navigating   |

## Configuration

`~/.config/teleport/config.toml` (auto-created on first run):

```toml
[paths]
search = ["~/Developer", "~/Work", "~/Desktop", "~/Projects"]
max_depth = 4
exclude_dirs = ["node_modules", ".git", ".venv", "venv", "__pycache__", "dist", "build"]

[scoring]
recency_halflife_hours = 24   # score halves every 24h of inactivity
git_dirty_boost = 15          # boost projects with uncommitted changes
git_recent_commit_boost = 5   # boost projects with a commit in the last 24h
pin_boost = 1000              # pinned projects always float to top

[display]
max_results = 100
```

## Why not z / zoxide / fzf?

| Tool       | Frecency | TUI | Project-aware | Git metadata |
|------------|----------|-----|---------------|--------------|
| z / zoxide | ✅       | ❌  | ❌            | ❌           |
| fzf        | ❌       | ✅  | ❌            | ❌           |
| **teleport** | ✅     | ✅  | ✅            | ✅           |

## Data

- Visit history: `~/.local/share/teleport/history.db` (SQLite)
- Config: `~/.config/teleport/config.toml`
