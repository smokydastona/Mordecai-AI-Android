# BuildAPKs

## Activation
Activate when Android APK builds are required on Android handhelds, smartphones, or similar. This skill uses the BuildAPKs scripts to build APKs (Android Package Kits) directly on the device or in a Termux/PRoot environment.

## Procedure
1. Install BuildAPKs using the provided setup script (`bash setup.buildAPKs.bash`) or clone the repository.
2. After installation, open a new Termux session; the commands listed in the README become available (e.g., `build.apps.bash`, `build.buildAPKs.bash`, `buildAll.bash`, `buildApplications.bash`).
3. Use the appropriate command to build the desired APKs from the project's scripts.

## Official References

- BuildAPKs repository: https://github.com/BuildAPKs/buildAPKs
- BuildAPKs documentation: https://buildapks.github.io/buildAPKs/

## Mobile Agent Boundaries

- Builds run locally on the device; do not execute arbitrary remote scripts unless explicitly approved.
- Keep network access loopback-only or authenticated for any remote fetches.
