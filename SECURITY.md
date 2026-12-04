# Security policy

The latest published release is supported.

To report a vulnerability privately, open the repository's **Security** tab
and select **Report a vulnerability**.

The CLI stores an eero session token in a local JSON file, by default
`~/.config/eero/session.json`. Keyring storage is disabled. After
authentication, the CLI attempts to set the file mode to `0600`.

The CLI communicates only with the eero cloud, using the unofficial
`eero-api` client. Treat device and profile names from the network as
untrusted input when reading or processing CLI output.
