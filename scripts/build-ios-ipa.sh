#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 2 ]]; then
  echo "Usage: $0 <patched source directory> <output.ipa>" >&2
  exit 2
fi
if [[ "$(uname -s)" != Darwin ]] || ! command -v xcodebuild >/dev/null; then
  echo "Building an iOS IPA requires macOS and Xcode with the iOS SDK." >&2
  exit 1
fi
source="$(cd "$1" && pwd)"
project="$source/Oxygen/sonic3air/build/_xcode"
repo="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$(dirname "$2")"
output="$(cd "$(dirname "$2")" && pwd)/$(basename "$2")"
if [[ "$output" != *.ipa || -e "$output" || -L "$output" ]]; then
  echo "Choose a new output path ending in .ipa: $output" >&2
  exit 1
fi
for file in enginedata.bin gamedata.bin audiodata.bin scripts/main.lemon staff-ghosts/zone01_aiz1_tails.s3rec; do
  if [[ ! -s "$project/data/$file" ]]; then
    echo "Missing app data: $project/data/$file" >&2
    exit 1
  fi
done
for ghost in "$repo"/staff-ghosts/*.s3rec; do
  cmp -s "$ghost" "$project/data/staff-ghosts/$(basename "$ghost")" || {
    echo "Missing or changed staged Staff Ghost: $(basename "$ghost")" >&2
    exit 1
  }
done

staging="$(mktemp -d)"
trap 'rm -rf "$staging"' EXIT

xcodebuild archive \
  -project "$project/sonic3air.xcodeproj" -scheme sonic3air-ios \
  -configuration Release -destination 'generic/platform=iOS' \
  -archivePath "$staging/Sonic3AIR.xcarchive" \
  -derivedDataPath "$staging/DerivedData" \
  CODE_SIGN_IDENTITY='' CODE_SIGNING_REQUIRED=NO CODE_SIGNING_ALLOWED=NO

app="$staging/Sonic3AIR.xcarchive/Products/Applications/sonic3air-ios.app"
executable="$(/usr/libexec/PlistBuddy -c 'Print CFBundleExecutable' "$app/Info.plist")"
xcrun lipo "$app/$executable" -verify_arch arm64
xcrun vtool -show-build "$app/$executable" | grep -E 'platform[[:space:]]+IOS[[:space:]]*$'
for file in enginedata.bin gamedata.bin audiodata.bin scripts/main.lemon staff-ghosts/zone01_aiz1_tails.s3rec; do
  test -s "$app/data/$file"
done
for ghost in "$repo"/staff-ghosts/*.s3rec; do
  cmp -s "$ghost" "$app/data/staff-ghosts/$(basename "$ghost")" || {
    echo "Missing or changed archived Staff Ghost: $(basename "$ghost")" >&2
    exit 1
  }
done

mkdir "$staging/Payload"
ditto "$app" "$staging/Payload/sonic3air-ios.app"
(
  cd "$staging"
  ditto -c -k --keepParent Payload Sonic3AIR.ipa
)
mv "$staging/Sonic3AIR.ipa" "$output"
echo "Unsigned IPA: $output"
