#!/usr/bin/env bash
# SPDX-FileCopyrightText: Copyright (c) 2026 Open Frontiers
# SPDX-License-Identifier: Apache-2.0
# Adds this fork to a working NOCA v0.0.2 setup. See "Install" in README.md.
set -euo pipefail
cd "$(dirname "$0")/.."
IMAGE=localhost/ofca:v0.0.2
OUT=open-frontiers/out

usage() { echo "Usage: open-frontiers/setup.sh build | install VM | restore VM"; exit 2; }
in_vm() { multipass exec "$VM" -- "$@" </dev/null; }

find_service() {
  local version
  version=$(noca vm services status "$VM" | sed -n 's/^Version: *//p')
  [[ "$version" =~ ^[0-9][0-9A-Za-z.-]*$ ]] || { echo "Could not read the NOCA service version on $VM. Is it running?" >&2; exit 1; }
  SERVICE=/opt/noca/services/$version/browser_controller
  ORIGINAL=/home/ubuntu/noca-original-browser_controller-$version
}

# NOCA only stops services whose program file it recognizes, so they are stopped before the file changes.
replace_with() {
  noca vm services stop "$VM"
  trap 'noca vm services start "$VM"' EXIT
  in_vm sh -c "sudo cp '$1' '$SERVICE.new' && sudo chown --reference='$SERVICE' '$SERVICE.new' && sudo chmod --reference='$SERVICE' '$SERVICE.new' && sudo mv '$SERVICE.new' '$SERVICE'"
  trap - EXIT
  noca vm services start "$VM"
}

case "${1:-}" in
  build)
    docker build -t "$IMAGE" -f open-frontiers/agent.Dockerfile .
    docker build --output "type=local,dest=$OUT" -f open-frontiers/browser.Dockerfile .
    echo "Built the agent image $IMAGE and the browser service in $OUT."
    ;;
  install)
    VM=${2:-}; [ -n "$VM" ] || usage
    [ -f "$OUT/browser_controller" ] || { echo "Run open-frontiers/setup.sh build first." >&2; exit 1; }
    find_service
    in_vm sh -c "test -f '$ORIGINAL' || cp '$SERVICE' '$ORIGINAL'"
    multipass transfer "$OUT/browser_controller" "$VM:/home/ubuntu/browser_controller.fork"
    replace_with /home/ubuntu/browser_controller.fork
    in_vm rm /home/ubuntu/browser_controller.fork
    echo "Installed on $VM. NVIDIA's original is kept in the VM at $ORIGINAL."
    ;;
  restore)
    VM=${2:-}; [ -n "$VM" ] || usage
    find_service
    in_vm test -f "$ORIGINAL" || { echo "There is no saved original for this version on $VM." >&2; exit 1; }
    replace_with "$ORIGINAL"
    echo "NVIDIA's browser service is back on $VM."
    ;;
  *) usage ;;
esac
