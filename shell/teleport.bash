# teleport — smart project jump (bash integration)
# Source this file or add its contents to ~/.bashrc
#
# Usage:
#   source ~/.bashrc  (after adding: source /path/to/teleport.bash)
#   OR: teleport install-shell  (prints the snippet for you)

function teleport() {
    local _tp_result
    _tp_result=$(command teleport "$@" 2>/dev/null)
    local _tp_exit=$?
    if [[ $_tp_exit -eq 0 && -n "$_tp_result" ]]; then
        cd "$_tp_result" || return 1
        echo "  $_tp_result"
    fi
}
