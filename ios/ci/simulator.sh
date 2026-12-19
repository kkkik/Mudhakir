#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
work="${RUNNER_TEMP:-$PWD/.build}/simulator"
mkdir -p "$work" .build/output
device=$(xcrun simctl list devices available -j | python3 -c '
import json,sys
phones=[d for runtime,devices in json.load(sys.stdin)["devices"].items()
        if "iOS-" in runtime and int(runtime.split("iOS-")[1].split("-")[0])>=17
        for d in devices if d["name"].startswith("iPhone")]
print(next((d["udid"] for d in phones if d["name"]=="iPhone 16"),phones[0]["udid"]))
')
xcrun simctl boot "$device"
trap 'xcrun simctl shutdown "$device" || true' EXIT
xcodebuild -quiet -project Mudhakir.xcodeproj -scheme Mudhakir -configuration Debug \
    -derivedDataPath "$work" -destination "id=$device" build
xcrun simctl bootstatus "$device" -b
app="$work/Build/Products/Debug-iphonesimulator/Mudhakir.app"
xcrun simctl install "$device" "$app"
xcrun simctl status_bar "$device" override --time '9:41' --batteryState charged --batteryLevel 100 || true
for theme in light dark; do
    xcrun simctl ui "$device" appearance "$theme"
    xcrun simctl launch --terminate-running-process "$device" com.kkkik.mudhakir.beta -AppleLanguages '(ar)' -AppleLocale ar_IQ
    sleep 6
    xcrun simctl io "$device" screenshot ".build/output/iphone-$theme.png"
    xcrun simctl terminate "$device" com.kkkik.mudhakir.beta
done
