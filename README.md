# Hear Assist 3.1 — Native Low Latency

Native Android microphone-to-headphones amplifier using Kotlin, C++ and Oboe.

**Russian build and installation guide:** [README_RU.md](README_RU.md) and [BUILD_AND_INSTALL_RU.md](BUILD_AND_INSTALL_RU.md).

This version requests Oboe low-latency streams, prefers exclusive sharing with a shared-mode fallback, keeps the output buffer near two hardware bursts, uses a bounded fresh-audio queue, and retries after transient stream/route failures. Bluetooth codec and headset buffering remain outside the application's control; no fixed end-to-end Bluetooth latency is promised.

The exact toolchain is pinned in [BUILD_VERSIONS.md](BUILD_VERSIONS.md). GitHub Actions installs the exact Gradle distribution from `gradle.properties`; a Gradle Wrapper is intentionally not included because the supplied prototype archive did not contain a complete wrapper.

License: GPL-3.0-or-later.
