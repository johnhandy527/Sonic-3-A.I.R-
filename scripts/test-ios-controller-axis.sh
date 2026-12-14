#!/usr/bin/env bash
set -euo pipefail
if [[ $# -lt 1 || $# -gt 2 ]]; then
  echo "Usage: $0 <patched source directory> [SDL2 static library]" >&2
  exit 2
fi
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source_tree="$(cd "$1" && pwd)"
test_dir="$(mktemp -d)"
trap 'rm -rf "$test_dir"' EXIT
sdl="$source_tree/framework/external/sdl/SDL2"
"${CC:-cc}" -std=c11 -Wall -Wextra -Werror \
  -I"$sdl/include" -I"$sdl/src/joystick/iphoneos" \
  "$root/tests/ios_controller_axis_test.c" -o "$test_dir/ios-controller-axis-test"
"$test_dir/ios-controller-axis-test"

# A Linux SDL2 static build also exercises raw and mapped virtual-controller input.
if [[ $# == 2 ]]; then
  "${CC:-cc}" -std=c11 -Wall -Wextra -Werror \
    -I"$sdl/include" -I"$sdl/src/joystick/iphoneos" \
    "$root/tests/ios_controller_sdl_test.c" "$2" -lm -ldl -pthread -o "$test_dir/ios-controller-sdl-test"
  "$test_dir/ios-controller-sdl-test"
fi
