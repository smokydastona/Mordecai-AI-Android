# AAPT2-Termux

## Activation
Activate when Android asset packaging tasks (compile, link, dump, diff, optimize, convert, apkinfo, daemon, version) are required on an ARM64 Termux environment. This skill provides a native ARM64 build of AAPT2 that runs entirely inside Termux, no separate AOSP checkout needed.

## Procedure
1. Ensure Termux is installed on an Android 15+ ARM64 device.
2. Install build dependencies (`pkg install clang cmake ninja protoc` etc.) as described in the README.
3. Build AAPT2 from this repository using `./build.sh` (or the provided build instructions).
4. The resulting `aapt2` binary will be available in the Termux `bin` directory.
5. Use the supported commands (`compile`, `link`, `dump`, `diff`, `optimize`, `convert`, `apkinfo`, `daemon`, `version`) to process Android resources and manifests.

## Official References

- AAPT2-Termux repository: https://github.com/arriRgb31/aapt2-termux
- AAPT2-Termux README: https://github.com/arriRgb31/aapt2-termux/blob/main/README.md

## Mobile Agent Boundaries

- The build runs locally inside Termux; no external network access is required after the binary is built.
- Keep built binaries secured; they may contain native code but are not malware.
