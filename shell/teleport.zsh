# teleport — smart project jump (zsh integration)
# Source this file or add its contents to ~/.zshrc
#
# Two behaviors:
#   1. `teleport` command — opens the fuzzy TUI and cd's you to the selection
#   2. chpwd hook — silently records every directory you cd into, so teleport
#      learns which subdirs inside large repos you actually live in

# Shell function: captures the path teleport prints and cd's there
function teleport() {
    local _tp_result
    _tp_result=$(command teleport "$@" 2>/dev/null)
    local _tp_exit=$?
    if [[ $_tp_exit -eq 0 && -n "$_tp_result" ]]; then
        cd "$_tp_result" || return 1
        echo "  $_tp_result"
    fi
}

# Background hook: records every cd so frecency learns your real working dirs
function _teleport_track_dir() {
    command teleport record "$PWD" &>/dev/null &!
}
autoload -Uz add-zsh-hook
add-zsh-hook chpwd _teleport_track_dir
