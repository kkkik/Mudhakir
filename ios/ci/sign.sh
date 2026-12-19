#!/bin/bash
# Used only by manual runs on the default branch. Never enable shell tracing.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${IOS_P12_BASE64:?Configure IOS_P12_BASE64 in repository secrets}"
: "${IOS_PROFILE_BASE64:?Configure IOS_PROFILE_BASE64 in repository secrets}"
if [[ "${PRIVATE_REPO:-false}" != true ]]; then
    : "${IOS_ARCHIVE_PASSWORD:?Set IOS_ARCHIVE_PASSWORD to protect the signed profile in a public repository}"
    packer=$(command -v 7zz || command -v 7z)
fi
umask 077
temp=$(mktemp -d "$RUNNER_TEMP/ios.XXXXXXXX")
kc="$temp/build.keychain-db"
password=$(openssl rand -hex 24)
profile_file=""
cleanup() {
    security delete-keychain "$kc" >/dev/null 2>&1 || true
    if [[ -n "$profile_file" ]]; then rm -f "$profile_file"; fi
    rm -rf "$temp"
}
trap cleanup EXIT
printf '%s' "$IOS_P12_BASE64" | base64 -D > "$temp/developer.p12"
printf '%s' "$IOS_PROFILE_BASE64" | base64 -D > "$temp/app.mobileprovision"
unset IOS_P12_BASE64 IOS_PROFILE_BASE64
security cms -D -i "$temp/app.mobileprovision" > "$temp/app.plist"
security create-keychain -p "$password" "$kc"
security set-keychain-settings -lut 1800 "$kc"
security unlock-keychain -p "$password" "$kc"
security import "$temp/developer.p12" -k "$kc" -P "${IOS_P12_PASSWORD:-}" -T /usr/bin/codesign -T /usr/bin/security >/dev/null
unset IOS_P12_PASSWORD
security set-key-partition-list -S apple-tool:,apple:,codesign: -s -k "$password" "$kc" >/dev/null
security list-keychains -d user -s "$kc" "$HOME/Library/Keychains/login.keychain-db"
security find-identity -v -p codesigning "$kc" > "$temp/identities"
python3 ci/apple_profile.py "$temp"
export TEAM="$(cat "$temp/team")" PROFILE="$(cat "$temp/uuid")"
export IDENTITY="$(cat "$temp/identity")" BUNDLE_ID="$(cat "$temp/bundle")"
profiles="$HOME/Library/Developer/Xcode/UserData/Provisioning Profiles"
mkdir -p "$profiles"
profile_file="$profiles/$PROFILE.mobileprovision"
cp "$temp/app.mobileprovision" "$profile_file"
bash ci/build.sh signed
mkdir -p .build/distribution
cd .build/output
if [[ "${PRIVATE_REPO:-false}" == true ]]; then
    mv Mudhakir-Beta-signed.ipa ../distribution/
else
    "$packer" a -tzip -mem=AES256 "-p$IOS_ARCHIVE_PASSWORD" ../distribution/Mudhakir-Beta-protected.zip Mudhakir-Beta-signed.ipa >/dev/null
    "$packer" t "-p$IOS_ARCHIVE_PASSWORD" ../distribution/Mudhakir-Beta-protected.zip >/dev/null
    rm -f Mudhakir-Beta-signed.ipa
fi
