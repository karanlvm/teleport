# teleport — smart project jump (zsh integration)
# Source this file or add its contents to ~/.zshrc

_TELEPORT_RESULT="$HOME/.local/share/teleport/.result"

function teleport() {
    # Run directly (not in $()) so Textual gets a real TTY.
    # The selected path is written to a fixed file; we read it after exit.
    command teleport "$@"
    local _tp_exit=$?
    local _tp_result
    _tp_result=$(cat "$_TELEPORT_RESULT" 2>/dev/null)
    command rm -f "$_TELEPORT_RESULT"
    if [[ $_tp_exit -eq 0 && -n "$_tp_result" ]]; then
        cd "$_tp_result" || return 1
        echo "  $_tp_result"
    fi
}

# Background hook: records every cd so frecency learns your real working dirs.
function _teleport_track_dir() {
    command teleport record "$PWD" &>/dev/null &!
}
autoload -Uz add-zsh-hook
add-zsh-hook chpwd _teleport_track_dir
