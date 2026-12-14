[简体中文](release-notes-v0.9.0.md) | **English**

# D75Gateway v0.9.0

## Changes

- Add independent GUI Demo launch, a scenario selector, and actual authenticated HTTP checks in both frozen executable builds. Existing Demo API v1 remains compatible.
- Install the wheel under a per-user, versioned Linux environment with a separate data directory and optional systemd user unit. No automatic service start or Pi-Star modifications.
- Coordinate Windows and Android tag builds before preparing one draft release; validate APK identity, version, certificate and hashes. Optional certificate pinning preserves a chosen signing identity. Unsigned-release workflows build an explicitly named debug preview, never a stable-signed APK.
- Correct the optional mbelib-neo 2.2 API adapter, provide a local CMake build and ABI smoke checker. No decoder library is bundled.

## Validation and limits

The maintainer reports v0.8.9 acceptance passed. The recovered baseline and new offline tests are checked locally. Physical Windows EXE, Android APK, real decoder, Pi systemd/boot and long-running radio checks remain release gates. Keep the draft unpublished until device testing and resource/dependency redistribution review pass. Callsign lookup, country identification and persistent quality metrics remain future work.

See [deployment](deployment.en.md), [decoder](decoder.en.md), [demo](demo.en.md) and [release workflow](release.en.md).
