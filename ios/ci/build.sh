#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
work="${RUNNER_TEMP:-$PWD/.build}/device"
mkdir -p "$work" .build/output
flags=(CODE_SIGNING_ALLOWED=NO)
variant=unsigned
if [[ "${1:-}" == signed ]]; then
    variant=signed
    flags=(CODE_SIGN_STYLE=Manual "DEVELOPMENT_TEAM=$TEAM" "PRODUCT_BUNDLE_IDENTIFIER=$BUNDLE_ID"
           "PROVISIONING_PROFILE_SPECIFIER=$PROFILE" "CODE_SIGN_IDENTITY=$IDENTITY")
fi
xcodebuild -quiet -project Mudhakir.xcodeproj -scheme Mudhakir -configuration Release \
    -derivedDataPath "$work" -destination 'generic/platform=iOS' \
    "CURRENT_PROJECT_VERSION=${GITHUB_RUN_NUMBER:-1}" "${flags[@]}" build
app="$work/Build/Products/Release-iphoneos/Mudhakir.app"
test -f "$app/Assets.car"
test -f "$app/water.md"
test -x "$app/Mudhakir"
lipo -verify_arch arm64 "$app/Mudhakir"
plutil -lint "$app/Info.plist" "$app/PrivacyInfo.xcprivacy"
if [[ "$variant" == signed ]]; then
    test -f "$app/embedded.mobileprovision"
    codesign --verify --deep --strict "$app"
else
    test ! -f "$app/embedded.mobileprovision"
fi
stage=$(mktemp -d "$work/package.XXXXXXXX")
mkdir -p "$stage/Payload"
ditto "$app" "$stage/Payload/Mudhakir.app"
out="$PWD/.build/output/Mudhakir-Beta-$variant.ipa"
ditto -c -k --keepParent --norsrc "$stage/Payload" "$out"
unzip -tq "$out"
shasum -a 256 "$out"
