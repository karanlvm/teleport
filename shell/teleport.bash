# teleport — smart project jump (bash integration)
# Source this file or add its contents to ~/.bashrc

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

# Background hook: records every directory change via PROMPT_COMMAND.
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
