#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../android"
# Gradle 8.10.2 / JDK 17 / SDK platform 35 / Python 3.13.
# Debug-signed for testing only; release signing will be configured separately.
gradle --no-daemon :app:stagePython
gradle --no-daemon :app:assembleDebug
mkdir -p ../dist
cp app/build/outputs/apk/debug/app-debug.apk ../dist/D75Gateway-Android-arm64-preview.apk
