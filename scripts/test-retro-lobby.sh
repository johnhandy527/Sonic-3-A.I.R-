#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source_tree="$(cd "$1" && pwd)"
test_dir="$(mktemp -d)"
trap 'rm -rf "$test_dir"' EXIT
json="$source_tree/librmx/source/rmxbase/_jsoncpp"
"${CXX:-c++}" -std=c++17 -O1 -I"$json" -I"$source_tree/librmx/source" -I"$source_tree/Oxygen/sonic3air/source" \
  -I"$source_tree/Oxygen/sonic3air/build/_xcode/sonic3air_iosApp" \
  "$root/tests/retro_lobby_test.cpp" "$json/json_reader.cpp" "$json/json_value.cpp" "$json/json_writer.cpp" \
  -o "$test_dir/retro-lobby-test"
"$test_dir/retro-lobby-test"
python3 "$root/tests/test_retro_lobby_http.py" "$test_dir/retro-lobby-test"
