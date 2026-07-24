from __future__ import annotations

import argparse
import sys
import time

RESCAN_INTERVAL = 30 * 60  # 30 minutes


def _ensure_projects(cfg, force: bool = False) -> list:
    from . import database as db
    from .scanner import scan, Project

    last = db.last_scan_time()
    stale = (time.time() - last) > RESCAN_INTERVAL

    if not force and not stale:
        rows = db.get_projects()
        if rows:
            return rows

    print("Scanning projects...", file=sys.stderr)
    projects = scan(cfg.search_paths(), cfg.paths.max_depth, cfg.paths.exclude_dirs)
    rows = [
        db.ProjectRow(path=p.path, name=p.name, parent=p.parent, pinned=False, last_scanned=0.0)
        for p in projects
    ]
    db.upsert_projects(rows)
    return db.get_projects()


def _interactive(cfg, force_rescan: bool = False) -> None:
    from . import database as db
    from .git import get_user_email
    from .scorer import build_candidates
    from .tui import run_tui

    author_email = get_user_email()

    while True:
        rows = _ensure_projects(cfg, force=force_rescan)
        force_rescan = False

        visits = db.get_visits_by_path()
        all_visited = db.get_all_visited_paths()
        scored = build_candidates(rows, visits, all_visited, cfg, author_email=author_email)

        selected_path: list[str] = []

        def on_select(path: str) -> None:
            selected_path.append(path)

        want_rescan = run_tui(scored, on_select)

        if want_rescan:
            force_rescan = True
            continue

        if selected_path:
            path = selected_path[0]
            db.record_visit(path)
            # Write to temp file (set by shell function) so the TUI gets a real
            # TTY on stdout. Fall back to print for direct / scripted use.
            import os
            output_file = os.environ.get("TELEPORT_OUTPUT")
            if output_file:
                try:
                    with open(output_file, "w") as f:
                        f.write(path)
                except OSError:
                    print(path)
            else:
                print(path)
            sys.exit(0)
        else:
            sys.exit(1)


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="teleport",
        description="Smart project teleportation — fuzzy TUI to jump between dev directories",
    )
    sub = parser.add_subparsers(dest="cmd")

    sub.add_parser("rescan", help="Force re-scan of all configured paths")

    add_p = sub.add_parser("add-path", help="Add a search path to config")
    add_p.add_argument("path", help="Directory to add")

    pin_p = sub.add_parser("pin", help="Pin a project to the top")
    pin_p.add_argument("path", help="Project path to pin")

    unpin_p = sub.add_parser("unpin", help="Unpin a project")
    unpin_p.add_argument("path", help="Project path to unpin")

    record_p = sub.add_parser("record", help="Record a visit (for shell hooks)")
    record_p.add_argument("path", help="Project path visited")

    sub.add_parser("install-shell", help="Print shell integration snippet")

    args = parser.parse_args()

    from . import config as cfg_mod
    cfg = cfg_mod.load()

    if args.cmd == "rescan":
        _ensure_projects(cfg, force=True)
        print("Scan complete.", file=sys.stderr)

    elif args.cmd == "add-path":
        cfg_mod.add_search_path(args.path)

    elif args.cmd == "pin":
        from . import database as db
        db.pin(args.path)
        print(f"Pinned: {args.path}")

    elif args.cmd == "unpin":
        from . import database as db
        db.unpin(args.path)
        print(f"Unpinned: {args.path}")

    elif args.cmd == "record":
        from . import database as db
        db.record_visit(args.path)

    elif args.cmd == "install-shell":
        _print_shell_snippet()

    else:
        _interactive(cfg)


def _print_shell_snippet() -> None:
    import os
    shell = os.environ.get("SHELL", "")
    if "zsh" in shell:
        snippet = _ZSH_SNIPPET
        rc = "~/.zshrc"
    else:
        snippet = _BASH_SNIPPET
        rc = "~/.bashrc"

    print(f"\nAdd this to {rc}:\n")
    print(snippet)
    print(f'\nOr run:  echo \'{snippet}\' >> {rc} && source {rc}')


_ZSH_SNIPPET = """\
# teleport — smart project jump
function teleport() {
    local _tp_tmp _tp_result _tp_exit
    _tp_tmp=$(mktemp /tmp/teleport.XXXXXX 2>/dev/null) || _tp_tmp="/tmp/teleport.$$"
    TELEPORT_OUTPUT="$_tp_tmp" command teleport "$@"
    _tp_exit=$?
    _tp_result=$(<"$_tp_tmp" 2>/dev/null)
    rm -f "$_tp_tmp"
    if [[ $_tp_exit -eq 0 && -n "$_tp_result" ]]; then
        cd "$_tp_result" || return 1
        echo "  $_tp_result"
    fi
}
function _teleport_track_dir() {
    command teleport record "$PWD" &>/dev/null &!
}
autoload -Uz add-zsh-hook
add-zsh-hook chpwd _teleport_track_dir"""

_BASH_SNIPPET = """\
# teleport — smart project jump
function teleport() {
    local _tp_tmp _tp_result _tp_exit
    _tp_tmp=$(mktemp /tmp/teleport.XXXXXX 2>/dev/null) || _tp_tmp="/tmp/teleport.$$"
    TELEPORT_OUTPUT="$_tp_tmp" command teleport "$@"
    _tp_exit=$?
    _tp_result=$(cat "$_tp_tmp" 2>/dev/null)
    rm -f "$_tp_tmp"
    if [[ $_tp_exit -eq 0 && -n "$_tp_result" ]]; then
        cd "$_tp_result" || return 1
        echo "  $_tp_result"
    fi
}
_TELEPORT_LAST_DIR=""
function _teleport_track_dir() {
    if [[ "$PWD" != "$_TELEPORT_LAST_DIR" ]]; then
        _TELEPORT_LAST_DIR="$PWD"
        command teleport record "$PWD" &>/dev/null &
        disown $! 2>/dev/null
    fi
}
if [[ -z "$PROMPT_COMMAND" ]]; then
    PROMPT_COMMAND="_teleport_track_dir"
else
    PROMPT_COMMAND="_teleport_track_dir; $PROMPT_COMMAND"
fi"""


if __name__ == "__main__":
    main()
