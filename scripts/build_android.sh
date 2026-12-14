#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../android"
# Gradle 8.10.2 / JDK 17 / SDK platform 35 / Python 3.13.
# Stable signing is opt-in. Never silently downgrade a requested signed build.
if [[ -z "${D75_KEYSTORE:-}" && -n "${D75_STORE_PASSWORD:-}${D75_KEY_ALIAS:-}${D75_KEY_PASSWORD:-}" ]]; then
    echo 'Incomplete signing configuration' >&2; exit 1
fi
gradle --no-daemon :app:stagePython
mkdir -p ../dist
rm -f ../dist/D75Gateway-Android-arm64-preview.apk ../dist/D75Gateway-Android-arm64-signed.apk \
      ../dist/D75Gateway-Android-arm64-preview.signer.txt ../dist/D75Gateway-Android-arm64-signed.signer.txt ../dist/ANDROID-SHA256SUMS.txt
if [[ -n "${D75_KEYSTORE:-}" ]]; then
    test -s "$D75_KEYSTORE"
    gradle --no-daemon :app:assembleRelease
    cp app/build/outputs/apk/release/app-release.apk ../dist/D75Gateway-Android-arm64-signed.apk
else
    gradle --no-daemon :app:assembleDebug
    cp app/build/outputs/apk/debug/app-debug.apk ../dist/D75Gateway-Android-arm64-preview.apk
fi
