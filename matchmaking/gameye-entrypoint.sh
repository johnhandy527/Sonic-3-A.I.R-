#!/bin/sh
set -eu

# Bridge mode exposes the fixed container port. In host mode Gameye assigns
# a free port on the host and supplies it in GAMEYE_PORT_UDP_28841.
case "${GAMEYE_NETWORK_MODE:-bridge}" in
  bridge) ;;
  host)
    port=${GAMEYE_PORT_UDP_28841:-}
    case "$port" in
      ''|*[!0-9]*) echo 'GAMEYE_PORT_UDP_28841 must be a port number' >&2; exit 2 ;;
    esac
    if [ "${#port}" -gt 5 ] || [ "$port" -lt 1 ] || [ "$port" -gt 65535 ]; then
      echo 'GAMEYE_PORT_UDP_28841 must be between 1 and 65535' >&2
      exit 2
    fi
    # An explicit port argument must not override the allocated host port.
    set -- "$@" --port "$port"
    ;;
  *) echo 'GAMEYE_NETWORK_MODE must be bridge or host' >&2; exit 2 ;;
esac
exec python -u ./matchmaker.py "$@"
