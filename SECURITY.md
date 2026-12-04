# Security policy

## Supported versions

Security fixes land on `master` and ship in the next PyPI release. Older
releases, including `0.1.1`, do not receive backported fixes.

## Reporting a vulnerability

Report privately through GitHub: open the repository's **Security** tab and
select **Report a vulnerability**, or go to
<https://github.com/lidless-labs/eero-cli/security/advisories/new>.
Reports are handled on a best-effort basis by a single maintainer.

## What the CLI stores

The CLI stores an eero session token in a local JSON file, by default
`~/.config/eero/session.json`. The token is not encrypted. Anyone who can read
that file can act on the eero account. Keyring storage is disabled. On POSIX
systems the CLI restricts the file to mode `0600`. Other platforms rely on the
default permissions of the directory that holds the file.

The phone number or email passed to `eero auth`, and the verification code
passed with `--code`, can appear in shell history and process listings.

## Trust boundaries

The CLI talks only to the eero cloud, through the unofficial `eero-api`
client. Device names and hostnames come from devices on the local network, and
other fields such as profile names, account details, network names, and API
error text come from the eero cloud. Treat all of them as untrusted input,
especially in `--json` output, which passes values through unchanged.
