# AGENTS.md

## Working in this repo

The CLI lives in `src/eero_cli/cli.py`. Tests live in `tests/` and must never contact eero.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/ruff check .
.venv/bin/mypy
.venv/bin/pytest --cov=eero_cli --cov-report=term-missing --cov-fail-under=76
```

These are the same checks CI runs on Python 3.12 and 3.13. The `hooks/pre-push`
hook runs content-guard on tracked files when it is installed.

Every command that changes network settings must resolve the network with
`destructive=True`. New write commands must also preview the change and ask
for confirmation, with `-y`/`--yes` to skip the prompt while still showing the
preview. Two existing commands are documented exceptions that send without a
prompt: single-device `block` and experimental `delete`. Do not change that
behavior without updating the README Safety section.

The `eero-api<6` pin is deliberate. Private client attributes are used only
in `_forget_device` and the auth workaround. Cut releases only on request.

## GitHub agent attribution

Every issue body, pull request body, and GitHub comment an agent writes or edits on Solomon's behalf in this repository ends with this block. Keep the human author identity. Use the actual model, harness, and client. Credit only work performed, include the provider if a model name is ambiguous, and list each review pass. Report the exact checks and observed results above the block. Credit verification to the model that ran the checks.

```text
Sent on behalf of Solomon by <orchestrator model> via <harness> in <client>
Models used:
- Implementation/build: <model> via <harness>, or none
- Test/verification: <model> via <harness> (checks: listed above), or not run
- Review: <model> via <harness> for each pass, or none
```

Every agent-written review comment and review summary on Solomon's behalf also includes `Review by <model> via <harness> in <client>`.
