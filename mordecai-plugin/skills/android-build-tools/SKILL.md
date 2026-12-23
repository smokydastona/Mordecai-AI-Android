# Android Build Tools

## Activation
Activate when the Android build tools (`aidl`, `aapt`, `aapt2`, `zipalign`) need to be built from source for Linux. This skill covers the `android-build-tools` repository, which provides an easier way to build the Android build tools using cmake and a system toolchain.

## Procedure
1. Build dependencies: C and C++ toolchain, bison, flex, cmake, ninja, git, linux-headers, pkgconf (plus libfmt, googletest, expat, libpng, protobuf for runtime).
2. Clone the repository with submodules: `git clone --recurse-submodules --depth 1 <repository_url>`.
3. Configure and build: `cmake -B build && cmake --build build`.
4. Install with `cmake --install build`.
5. The supported tools (`aidl`, `aapt`, `aapt2`, `zipalign`) will be available in the install prefix.

## Official References

- android-build-tools repository: https://github.com/termux/android-build-tools
- android-build-tools README: https://github.com/termux/android-build-tools/blob/main/README.md

## Mobile Agent Boundaries

- Building native tools requires a Linux host with the listed dependencies; do not attempt to build on Android without Termux environment.
- Keep installed binaries' locations within the workspace or user prefix.
