#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 1 ]]; then
  echo "Usage: $0 <patched source directory>" >&2
  exit 2
fi
source="$(cd "$1" && pwd)"
game="$source/Oxygen/sonic3air"
data="$game/build/_xcode/data"
mkdir -p "$data"

(
  cd "$game"
  # Run the upstream desktop packer only; this mode does not load a ROM.
  ./sonic3air_linux -pack
)
for package in enginedata gamedata audiodata; do
  test -s "$game/$package.bin"
  cp "$game/$package.bin" "$data/"
done
mkdir -p "$data/scripts"
cp -R "$game/scripts/." "$data/scripts/"
test -s "$data/scripts/main.lemon"
