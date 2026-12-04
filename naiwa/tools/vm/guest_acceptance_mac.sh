#!/usr/bin/env bash
# Transport only. The run record and all GUI execution live in the guest.
set -euo pipefail
if [[ $# -lt 2 || $# -gt 3 || ! $2 =~ ^[a-f0-9]{32}$ ]]; then
    printf '%s\n' 'Usage: guest_acceptance_mac.sh start|status|live-status|stop|collect RUN_ID [suite]' >&2
    exit 2
fi
repo=$(cd "$(dirname "$0")/../.." && pwd -P)
case "$repo/" in
    "$HOME/"*) relative=${repo#"$HOME/"} ;;
    *) printf '%s\n' 'The guest transport requires a repository inside the shared Mac home.' >&2; exit 2 ;;
esac
windows_relative=${relative//\//\\}
script="\\\\Mac\\Home\\${windows_relative}\\tools\\vm\\guest_acceptance.ps1"
mirror="$repo/vendor/m12/mirrored/$2"
case "$1" in
    start)
        mkdir -p "$mirror"
        args=(-Action Start -Suite "${3:-pulse}" -Mirror)
        ;;
    status)
        if [[ -d $mirror ]]; then
            exec python3 "$repo/tools/vm/guest_dispatch_mac.py" mirror-status "$mirror"
        fi
        args=(-Action Status)
        ;;
    live-status) args=(-Action Status) ;;
    stop) args=(-Action Stop) ;;
    collect)
        if [[ -f $mirror/result.json ]] && python3 "$repo/tools/vm/guest_dispatch_mac.py" \
            mirror-collect "$mirror" "$repo/vendor/m12/collected"; then
            exit 0
        fi
        args=(-Action Collect -Destination "\\\\Mac\\Home\\${windows_relative}\\vendor\\m12\\collected")
        ;;
    *) printf '%s\n' 'Unknown guest acceptance action.' >&2; exit 2 ;;
esac
if [[ $1 == start && ${NAIWA_M12_CANDIDATE:-0} == 1 ]]; then args+=(-Candidate); fi
transport=(prlctl exec "${NAIWA_VM_NAME:-Windows 11}" --current-user powershell.exe
    -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "$script" "${args[@]}" -RunId "$2")
if [[ $1 == start ]]; then
    exec python3 "$repo/tools/vm/guest_dispatch_mac.py" "$2" "${transport[@]}"
fi
exec "${transport[@]}"
