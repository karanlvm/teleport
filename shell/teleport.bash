# teleport — smart project jump (bash integration)
# Source this file or add its contents to ~/.bashrc

function teleport() {
    local _tp_result
    _tp_result=$(command teleport "$@" 2>/dev/null)
    local _tp_exit=$?
    if [[ $_tp_exit -eq 0 && -n "$_tp_result" ]]; then
        cd "$_tp_result" || return 1
        echo "  $_tp_result"
    fi
}

# Background hook: records every directory change via PROMPT_COMMAND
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
fi
