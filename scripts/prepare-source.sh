#!/usr/bin/env bash
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
destination="${1:-$root/.build/sonic3air}"
revision=e2891d639a31daaee2381102b18c8c9964ef3f10

if [[ -e "$destination" || -L "$destination" ]]; then
  echo "Source destination already exists: $destination" >&2
  exit 1
fi
mkdir -p "$destination"
git -C "$destination" init -q
git -C "$destination" remote add origin https://github.com/Eukaryot/sonic3air.git
git -C "$destination" -c fetch.fsckObjects=true fetch --depth=1 --no-tags origin "$revision"
git -C "$destination" -c advice.detachedHead=false -c core.autocrlf=false checkout --detach FETCH_HEAD
[[ "$(git -C "$destination" rev-parse HEAD)" == "$revision" ]]
git -C "$destination" apply --index --whitespace=nowarn "$root/patches/ios-online-coop.patch"
git -C "$destination" apply --index --whitespace=nowarn "$root/patches/ios-online-competition.patch"
git -C "$destination" apply --index --whitespace=nowarn "$root/patches/ios-join-match.patch"
git -C "$destination" apply --index --whitespace=nowarn "$root/patches/ios-mod-manager.patch"
git -C "$destination" apply --index --whitespace=nowarn "$root/patches/ios-timeattack-replay.patch"
git -C "$destination" apply --index --whitespace=nowarn "$root/patches/ios-timeattack-leaderboard.patch"
git -C "$destination" apply --index --whitespace=nowarn "$root/patches/ios-staff-replay.patch"
git -C "$destination" apply --index --whitespace=nowarn "$root/patches/ios-race-online-ghost.patch"
git -C "$destination" apply --index --whitespace=nowarn "$root/patches/ios-blue-online-ghost.patch"
git -C "$destination" apply --index --whitespace=nowarn "$root/patches/ios-find-match.patch"
