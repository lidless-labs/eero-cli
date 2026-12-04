# eero-cli

## What it does

`eero-cli` lists devices and profiles on eero networks and lets you change device nicknames, blocking, and profile settings from a terminal. It connects to the eero cloud through the unofficial `eero-api` Python client.

## Install

The published [PyPI release](https://pypi.org/project/eero-cli/0.1.1/) is `0.1.1`. It provides `eero auth`, device listing, and device blocking. It also includes experimental device deletion commands.

```sh
pipx install eero-cli==0.1.1
```

The command reference below follows the current source on `master`. Install from that branch for `status`, JSON output, device search and rename, and profile management.

```sh
pipx install 'git+https://github.com/lidless-labs/eero-cli.git@master'
```

Both installs require Python 3.12 or later. The [source package](pyproject.toml) uses `eero-api>=4.1.0,<6`.

See the [changelog](CHANGELOG.md) for release history and the [security policy](SECURITY.md) for private reporting.

## Authenticate

Run `eero auth` to enter the phone number or email address for your eero account at the prompt. For a non-interactive first step, pass the identifier as an argument. If standard input is closed at the prompt, `eero auth` exits with code `2`. Eero sends a verification code by SMS or email. Use the received code in place of `CODE` within 30 minutes.

```sh
eero auth user@example.com
eero auth --code CODE
```

The first invocation saves a pending session with a 30-minute local expiry so a second invocation can load it. After verification, the client saves the authenticated session and the CLI lists the networks visible to the account. Start again with `eero auth` when you need to sign in again.

Credentials are stored in a local JSON file at `~/.config/eero/session.json` by default. The CLI uses file storage with keyring disabled. On platforms with POSIX permissions, it creates session files with mode `0600` and tightens existing session files that grant group or other access. Put `--session-path PATH` before the subcommand to use a different file. Use the same path for both auth steps and later commands. The CLI defines no configuration environment variables.

## Commands

Run `eero --help` for the command list and `eero COMMAND --help` for a command's options. Run `eero --version` to print the installed version. See the [CLI source](src/eero_cli/cli.py) for matching and output details.

### Read network data

| Command | Output and options |
| --- | --- |
| `status` | Shows local sign-in state and checks a signed-in session with fresh account and network reads. Use `--json` for an object with the session path, account, networks, and authentication state. |
| `devices` | Lists devices in a table or as a JSON array with `--json`. Use `--filter REGEX` or `--search TERMS` to match device fields, `--mac PREFIX` to match a MAC prefix, and `--online` or `--offline` to select by connection state. Regex matching is case-insensitive and plain-text search requires every term. |
| `profiles` | Lists profiles in a table or as a JSON array with `--json`. Use `--search TERMS` to match profile names or IDs and `--devices` to include assigned devices. |

`status` exits `0` after successful validation, `1` when signed out or authentication fails, and `3` when a client or API error prevents validation. In JSON output, authentication failure sets `authenticated` to `false`. A remote validation error sets it to `null`. Both remote error cases include an `error` object with a type and message.

### Change network settings

| Command | Effect |
| --- | --- |
| `rename DEVICE NICKNAME` | Changes a device nickname. |
| `block DEVICE [--unblock]` | Blocks one device or reverses a block. |
| `block-cleanup REGEX [--include-online] [--unblock]` | Matches nicknames or hostnames. Selects offline devices by default. With `--unblock`, selects already blocked devices. |
| `profile-create NAME` | Creates a profile. |
| `profile-assign PROFILE DEVICE [DEVICE ...] [--remove]` | Adds matching devices to a profile or removes them with `--remove`. |
| `profile-schedule PROFILE --start HH:MM --end HH:MM [--days DAYS]` | Replaces the profile's whole schedule with one bedtime block. Use 24-hour times. Days default to `all` and also accept `weekdays`, `weekends`, or comma-separated day names. |
| `profile-schedule-clear PROFILE` | Clears the profile schedule. |
| `profile-block-apps PROFILE APP [APP ...] [--append]` | Replaces the blocked app list after previewing the current list, additions, and removals. Use `--append` to keep existing blocks. Requires at least one app and skips writes when the list already matches. |

`delete DEVICE [--force]` and `cleanup REGEX [--include-online] [--force]` are experimental deletion attempts. The eero REST API does not provide working device deletion on consumer accounts. Use the eero app to forget a device. For these CLI commands, `--force` permits an attempt on an online device. Bulk `cleanup` also needs `--include-online` to select online devices.

## Safety

On accounts with multiple networks, put `--network-id ID` before the subcommand for any network write. Without it, device and profile listings warn and use the first network. Commands that require one device or profile stop when the search is ambiguous.

`block` and experimental `delete` send their requests without a confirmation prompt. The other write commands preview the change and prompt for confirmation. For those commands, `-y` or `--yes` skips the prompt. If standard input reaches EOF at the prompt, the command aborts with exit code `2`. An explicit `n` aborts with exit code `0`. `profile-schedule` reads and previews existing blocks before replacing them, even with `--yes`. If it cannot read the current schedule, it stops before writing.

### Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Success, nothing to change, or the prompt was answered `n`. |
| `1` | Signed out, authentication failed, no single device or profile matched, or a regex, time, day, or network choice was rejected. |
| `2` | Missing or unknown arguments, standard input reached EOF at a prompt, an empty app list, or `delete` on an online device without `--force`. Nothing was written. |
| `3` | eero refused the request or returned an error. `profile-block-apps --append` also exits `3` when it cannot read the current list. |
| `4` | A bulk command had failures, or a local network or file error occurred. |
| `130` | Interrupted with Ctrl-C. |

## Development

In a Python 3.12 or 3.13 virtual environment, run the same lint, type, and test commands as [CI](.github/workflows/ci.yml).

```sh
python -m pip install -e ".[dev]"
ruff check .
mypy
pytest --cov=eero_cli --cov-report=term-missing --cov-fail-under=76
```

The [tests](tests) cover parsing, filtering, formatting, and command behavior without contacting eero. The repository includes a [pre-push hook](hooks/pre-push) that checks tracked files with content-guard when installed. The project is licensed under the [MIT License](LICENSE).
