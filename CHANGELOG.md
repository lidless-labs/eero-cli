# Changelog

This project follows the [Keep a Changelog format](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

Version 0.2.0 is prepared and awaits a tag and publication. `master` has no
publishing workflow yet, so tagging alone does not publish to PyPI.

### Added

- Added `status` to check sign-in state, account access, and visible networks.
- Added `--json` output to `devices`, `profiles`, and `status`.
- Added plain-text device search and the `rename` command.
- Added commands to list and create profiles, assign or remove devices, set or
  clear bedtime schedules, and manage blocked apps.
- Added Python 3.13 to CI and the package classifiers.
- Added `eero --version` and an exit code table in the README.

### Changed

- Pinned `eero-api` below 6 to keep installs on the supported client interfaces.
- `eero_cli.__version__` now reads the installed package version instead of a
  hardcoded string.
- Package metadata uses the SPDX license expression `MIT`.
- Confirmation and login prompts are written to stderr. When standard input is
  closed at a prompt, the command exits with code 2 and writes nothing.
- `profile-block-apps` previews current, added, and removed apps, skips writes
  that change nothing, and refuses `--append` when it cannot read the current
  list.
- `profiles --devices` fetches profile devices concurrently.

### Fixed

- Status checks bypass cached account and network data and distinguish rejected
  authentication from remote validation errors.
- Schedule writes use the maintained client methods. Replacing a schedule
  previews existing blocks even with `--yes` and stops if the read fails.

### Security

- Terminal output escapes control, format, and line separator characters in
  values from eero, including bidi overrides that could reorder a line. JSON
  output is unchanged.
- Session files are created with mode `0600` and existing session files with
  wider permissions are tightened, without following symlinks.

## [0.1.1] - 2026-07-06

Cut from the `release/eero-cli-readiness-2026-07-06` branch, which was not
merged into `master`. `master` has its own tests and CI, but not this
release's publishing workflow or package metadata changes.

### Added

- Added tests, CI, and a PyPI publishing workflow to the release branch.

### Changed

- Updated the README branding, installation instructions, and command overview.
- Updated package metadata to use the SPDX license expression `MIT` and
  link to the source repository.

## [0.1.0] - 2026-05-16

### Added

- Added two-step eero authentication with a local session file.
- Added device listing with regex, MAC prefix, and online or offline filters.
- Added single-device and bulk blocking and unblocking, plus experimental
  device deletion and cleanup commands.
- Added `--network-id` and required explicit network selection for write
  commands when the account has multiple networks.

[Unreleased]: https://github.com/lidless-labs/eero-cli/compare/v0.1.1...master
[0.1.1]: https://github.com/lidless-labs/eero-cli/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/lidless-labs/eero-cli/tree/v0.1.0
