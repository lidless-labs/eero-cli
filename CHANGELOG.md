# Changelog

This project follows the [Keep a Changelog format](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

Version 0.2.0 is prepared and awaits a tag and publication.

### Added

- Added `status` to check sign-in state, account access, and visible networks.
- Added `--json` output to `devices`, `profiles`, and `status`.
- Added plain-text device search and the `rename` command.
- Added commands to list and create profiles, assign or remove devices, set or
  clear bedtime schedules, and manage blocked apps.

### Changed

- Pinned `eero-api` below 6 to keep installs on the supported client interfaces.

### Fixed

- Status checks bypass cached account and network data and distinguish rejected
  authentication from remote validation errors.
- Schedule writes use the maintained client methods. Replacing a schedule
  previews existing blocks even with `--yes` and stops if the read fails.

## [0.1.1] - 2026-07-06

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
