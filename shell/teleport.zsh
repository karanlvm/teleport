# teleport — smart project jump (zsh integration)
# Source this file or add its contents to ~/.zshrc

# Shell function: uses a temp file so the TUI gets a real TTY on stdout.
# Command substitution $() pipes stdout, which breaks terminal rendering.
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

# Background hook: records every cd so frecency learns your real working dirs.
function _teleport_track_dir() {
    command teleport record "$PWD" &>/dev/null &!
}
autoload -Uz add-zsh-hook
add-zsh-hook chpwd _teleport_track_dir
