"""Command-boundary regressions using synthetic clients, without credentials or IO."""

import asyncio
import json
import os
from pathlib import Path
from stat import S_IMODE
from unittest.mock import AsyncMock, Mock

import pytest

from eero_cli import __version__, cli
from eero_cli.cli import EeroAPIException, EeroAuthenticationException, EeroException


class FakeClient:
    is_authenticated = True

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


@pytest.fixture
def client(monkeypatch):
    client = FakeClient()
    client.get_account = AsyncMock(return_value={"data": {"name": "Test User"}})
    client.get_networks = AsyncMock(return_value={"data": {"networks": []}})
    monkeypatch.setattr(cli, "_client", lambda args: client)
    return client


@pytest.mark.parametrize("json_mode", [False, True])
def test_status_local_logout_makes_no_requests(client, capsys, json_mode):
    client.is_authenticated = False
    assert cli.main(["status", *(["--json"] if json_mode else [])]) == 1
    output = capsys.readouterr()
    if json_mode:
        assert json.loads(output.out)["authenticated"] is False
    else:
        assert "False" in output.out
        assert "eero auth" in output.out
    client.get_account.assert_not_awaited()
    client.get_networks.assert_not_awaited()


@pytest.mark.parametrize("json_mode", [False, True])
@pytest.mark.parametrize("networks", [[], [{"id": "net-1", "name": "Test Network"}]])
def test_status_valid_session_including_zero_networks(client, capsys, json_mode, networks):
    client.get_networks.return_value = {"data": {"networks": networks}}
    assert cli.main(["status", *(["--json"] if json_mode else [])]) == 0
    client.get_account.assert_awaited_once_with(refresh_cache=True)
    client.get_networks.assert_awaited_once_with(refresh_cache=True)
    output = capsys.readouterr()
    if json_mode:
        result = json.loads(output.out)
        assert result == {
            "authenticated": True,
            "session_path": str(cli.DEFAULT_SESSION_PATH),
            "account": {"name": "Test User"},
            "networks": networks,
        }
    else:
        assert "True" in output.out
        assert "Test User" in output.out
        assert "networks:" in output.out
        if networks:
            assert "Test Network (net-1)" in output.out
    assert output.err == ""


@pytest.mark.parametrize("json_mode", [False, True])
@pytest.mark.parametrize("failed_read", ["get_account", "get_networks"])
@pytest.mark.parametrize(
    ("error", "exit_code", "error_type"),
    [
        (EeroAuthenticationException("session expired"), 1, "authentication_failed"),
        (EeroAPIException(503, "service unavailable"), 3, "remote_validation_failed"),
        (EeroException("connection lost"), 3, "remote_validation_failed"),
    ],
)
def test_status_reports_remote_failures(client, capsys, json_mode, failed_read, error, exit_code, error_type):
    getattr(client, failed_read).side_effect = error
    assert cli.main(["status", *(["--json"] if json_mode else [])]) == exit_code
    output = capsys.readouterr()
    if json_mode:
        result = json.loads(output.out)
        assert result["authenticated"] is (False if exit_code == 1 else None)
        assert result["error"]["type"] == error_type
        assert str(error) in result["error"]["message"]
        if failed_read == "get_networks":
            assert result["account"] == {"name": "Test User"}
    else:
        assert str(error) in output.err
        assert "auth" in output.err if exit_code == 1 else "validation" in output.err
        assert "True" not in output.out
        if failed_read == "get_networks":
            assert "Test User" in output.out


@pytest.fixture
def schedule_client(client):
    client.get_networks.return_value = {"data": {"networks": [{"id": "net-1"}]}}
    client.get_profiles = AsyncMock(return_value={"data": [{"id": "profile-1", "name": "Test Profile"}]})
    client.get_profile = AsyncMock(return_value={"data": {"schedule": [
        {"days": ["monday", "tuesday"], "start": "20:15", "end": "06:30", "type": "bedtime"},
        {"days": ["saturday"], "start": "13:00", "end": "14:00", "name": "Study", "enabled": False},
    ]}})
    client.set_profile_schedule = AsyncMock()
    return client


SCHEDULE_COMMAND = ["profile-schedule", "Test Profile", "--start", "21:00", "--end", "08:00", "--days", "Friday"]


def assert_schedule_preview(output):
    assert "2 existing schedule block(s)" in output
    for detail in ("monday", "tuesday", "20:15", "06:30", "bedtime", "saturday", "13:00", "14:00", "Study"):
        assert detail in output
    assert "enabled" in output and "false" in output.lower()
    assert "replaces the entire schedule" in output
    assert "21:00-08:00 on Friday" in output


@pytest.mark.parametrize("reply", ["y", "n", None], ids=["confirm", "cancel", "yes-flag"])
def test_schedule_previews_replacement_before_prompt_or_write(schedule_client, monkeypatch, capsys, reply):
    def confirm(prompt):
        schedule_client.get_profile.assert_awaited_once()
        assert_schedule_preview(capsys.readouterr().out)
        schedule_client.set_profile_schedule.assert_not_awaited()
        return reply

    prompt = Mock(side_effect=confirm)
    monkeypatch.setattr("builtins.input", prompt)

    async def write(**kwargs):
        schedule_client.get_profile.assert_awaited_once()
        if reply is None:
            assert_schedule_preview(capsys.readouterr().out)
        else:
            prompt.assert_called_once()

    schedule_client.set_profile_schedule.side_effect = write
    assert cli.main([*SCHEDULE_COMMAND, *(["--yes"] if reply is None else [])]) == 0
    output = capsys.readouterr().out
    if reply == "n":
        assert "aborted" in output
        schedule_client.set_profile_schedule.assert_not_awaited()
    else:
        schedule_client.set_profile_schedule.assert_awaited_once_with(
            profile_id="profile-1", network_id="net-1",
            time_blocks=[{"days": ["friday"], "start": "21:00", "end": "08:00", "type": "bedtime"}],
        )
    if reply is None:
        prompt.assert_not_called()


@pytest.mark.parametrize("yes", [False, True])
def test_schedule_read_failure_prevents_prompt_and_write(schedule_client, monkeypatch, capsys, yes):
    schedule_client.get_profile.side_effect = EeroAPIException(503, "schedule unavailable")
    prompt = Mock(return_value="y")
    monkeypatch.setattr("builtins.input", prompt)
    assert cli.main([*SCHEDULE_COMMAND, *(["--yes"] if yes else [])]) == 3
    assert "schedule unavailable" in capsys.readouterr().err
    prompt.assert_not_called()
    schedule_client.set_profile_schedule.assert_not_awaited()


def test_schedule_with_no_existing_blocks_still_previews(schedule_client, monkeypatch, capsys):
    schedule_client.get_profile.return_value = {"data": {}}
    prompt = Mock()
    monkeypatch.setattr("builtins.input", prompt)

    async def write(**kwargs):
        output = capsys.readouterr().out
        assert "0 existing schedule block(s)" in output
        assert "replaces the entire schedule" in output
        assert "21:00-08:00 on Friday" in output

    schedule_client.set_profile_schedule.side_effect = write
    assert cli.main([*SCHEDULE_COMMAND, "--yes"]) == 0
    prompt.assert_not_called()
    schedule_client.set_profile_schedule.assert_awaited_once()


REMOTE_TEXT = "remote\x1b\x07\r\n\t\x7f\x9b"
DISPLAY_TEXT = r"remote\x1b\x07\x0d\x0a\x09\x7f\x9b"


@pytest.fixture
def device_client(client):
    client.get_networks.return_value = {"data": [{"id": "net-1", "name": REMOTE_TEXT}]}
    client.get_devices = AsyncMock(return_value={"data": [
        {"url": "/devices/device-1", "hostname": REMOTE_TEXT, "mac": REMOTE_TEXT},
    ]})
    client.block_device = AsyncMock()
    client.set_device_nickname = AsyncMock()
    return client


def test_device_text_escapes_controls_and_json_preserves_them(device_client, capsys):
    assert cli.main(["devices"]) == 0
    output = capsys.readouterr().out
    assert output.count(DISPLAY_TEXT) == 2
    assert "\x1b" not in output
    assert cli.main(["devices", "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == device_client.get_devices.return_value["data"]


def test_device_mutation_uses_raw_id_and_escapes_remote_output(device_client, capsys):
    device_client.get_devices.return_value["data"][0]["url"] = f"/devices/{REMOTE_TEXT}"
    assert cli.main(["block", REMOTE_TEXT]) == 0
    device_client.block_device.assert_awaited_once_with(device_id=REMOTE_TEXT, blocked=True, network_id="net-1")
    assert capsys.readouterr().out == f"blocked {DISPLAY_TEXT} ({DISPLAY_TEXT})\n"


@pytest.mark.parametrize("json_mode", [False, True])
def test_status_escapes_remote_text_only_in_human_output(client, capsys, json_mode):
    client.get_account.return_value = {"data": {"name": REMOTE_TEXT}}
    client.get_networks.return_value = {"data": [{"id": REMOTE_TEXT, "name": REMOTE_TEXT}]}
    assert cli.main(["status", *(["--json"] if json_mode else [])]) == 0
    output = capsys.readouterr().out
    if json_mode:
        result = json.loads(output)
        assert result["account"]["name"] == REMOTE_TEXT
        assert result["networks"] == [{"id": REMOTE_TEXT, "name": REMOTE_TEXT}]
    else:
        assert output.count(DISPLAY_TEXT) == 3


def test_remote_error_escapes_controls(device_client, capsys):
    device_client.block_device.side_effect = EeroException(REMOTE_TEXT)
    assert cli.main(["block", "device-1"]) == 3
    assert capsys.readouterr().err == f"eero client error: {DISPLAY_TEXT}\n"


@pytest.mark.parametrize(("command", "method"), [
    (["rename", "device-1", "new name"], "set_device_nickname"),
    (["block-cleanup", "remote"], "block_device"),
    (["cleanup", "remote"], "_forget_device"),
    (["profile-create", "New Profile"], "create_profile"),
    (["profile-assign", "Test Profile", "device-1"], "set_profile_devices"),
    (SCHEDULE_COMMAND, "set_profile_schedule"),
    (["profile-schedule-clear", "Test Profile"], "clear_profile_schedule"),
    (["profile-block-apps", "Test Profile", "youtube"], "set_blocked_applications"),
])
def test_confirmation_eof_aborts_without_writing(
    device_client, schedule_client, monkeypatch, capsys, command, method,
):
    device_client.get_profile_devices = AsyncMock(return_value={"data": {"devices": []}})
    device_client.get_blocked_applications = AsyncMock(return_value={"data": {}})
    write = AsyncMock()
    if method == "_forget_device":
        monkeypatch.setattr(cli, method, write)
    else:
        setattr(schedule_client, method, write)
    monkeypatch.setattr("builtins.input", Mock(side_effect=EOFError))
    assert cli.main(command) == 2
    assert not write.await_count
    output = capsys.readouterr()
    assert "aborted" in output.err
    assert "stdin" in output.err and "-y/--yes" in output.err
    assert "Proceed?" not in output.out and "aborted" not in output.out


def test_auth_eof_explains_how_to_supply_identifier(client, monkeypatch, capsys, tmp_path):
    client.login = AsyncMock()
    monkeypatch.setattr(cli, "EeroClient", Mock(return_value=client))
    monkeypatch.setattr("builtins.input", Mock(side_effect=EOFError))
    assert cli.main(["--session-path", str(tmp_path / "session.json"), "auth"]) == 2
    assert "eero auth <identifier>" in capsys.readouterr().err
    client.login.assert_not_awaited()


APP_COMMAND = ["profile-block-apps", "Test Profile"]


@pytest.fixture
def apps_client(schedule_client):
    schedule_client.get_blocked_applications = AsyncMock()
    schedule_client.set_blocked_applications = AsyncMock()
    return schedule_client


@pytest.mark.parametrize("premium_dns", [None, {"blocked_applications": ["tiktok"]}])
def test_block_apps_handles_premium_dns_payload(apps_client, premium_dns):
    apps_client.get_blocked_applications.return_value = {"data": {"premium_dns": premium_dns}}
    assert cli.main([*APP_COMMAND, "youtube", "--append", "-y"]) == 0
    apps_client.set_blocked_applications.assert_awaited_once_with(
        profile_id="profile-1", network_id="net-1",
        applications=["tiktok", "youtube"] if isinstance(premium_dns, dict) else ["youtube"],
    )


def test_block_apps_append_refuses_malformed_premium_dns(apps_client, capsys):
    apps_client.get_blocked_applications.return_value = {"data": {"premium_dns": ["unexpected"]}}
    assert cli.main([*APP_COMMAND, "youtube", "--append", "-y"]) == 3
    assert "refusing --append" in capsys.readouterr().err
    apps_client.set_blocked_applications.assert_not_awaited()


def test_block_apps_previews_sorted_changes_before_prompt(apps_client, monkeypatch, capsys):
    apps_client.get_blocked_applications.return_value = {
        "data": {"blocked_applications": ["zeta", "keep", "beta"]},
    }

    def confirm(prompt):
        output = capsys.readouterr().out
        assert "Currently blocked: beta, keep, zeta" in output
        assert "Will add: alpha, youtube" in output
        assert "Will remove: beta, zeta" in output
        apps_client.set_blocked_applications.assert_not_awaited()
        return "y"

    monkeypatch.setattr("builtins.input", confirm)
    assert cli.main([*APP_COMMAND, "youtube", "keep", "alpha"]) == 0
    apps_client.set_blocked_applications.assert_awaited_once_with(
        profile_id="profile-1", network_id="net-1", applications=["youtube", "keep", "alpha"],
    )


@pytest.mark.parametrize("append", [False, True])
def test_block_apps_noop_skips_prompt_and_write(apps_client, monkeypatch, capsys, append):
    apps_client.get_blocked_applications.return_value = {"data": {"blocked_applications": ["youtube", "tiktok"]}}
    prompt = Mock(return_value="y")
    monkeypatch.setattr("builtins.input", prompt)
    assert cli.main([*APP_COMMAND, "tiktok", "YouTube", *(["--append"] if append else [])]) == 0
    assert "No changes needed" in capsys.readouterr().out
    prompt.assert_not_called()
    apps_client.set_blocked_applications.assert_not_awaited()


def test_block_apps_rejects_whitespace_only_arguments(apps_client, capsys):
    apps_client.get_blocked_applications.return_value = {"data": {"blocked_applications": ["youtube"]}}
    assert cli.main([*APP_COMMAND, "  ", "\t", "-y"]) == 2
    assert "at least one application" in capsys.readouterr().err
    apps_client.set_blocked_applications.assert_not_awaited()


@pytest.mark.skipif(os.name != "posix", reason="requires POSIX permissions")
def test_session_file_created_private_before_dependency_chmod(monkeypatch, tmp_path):
    session = tmp_path / "config" / "eero" / "session.json"
    tmp_path.chmod(0o755)
    modes = []

    def create_session(*, cookie_file, use_keyring):
        path = Path(cookie_file)
        path.write_text("{}")
        modes.append(S_IMODE(path.stat().st_mode))
        client = FakeClient()
        client.is_authenticated = False
        return client

    monkeypatch.setattr(cli, "EeroClient", create_session)
    previous_umask = os.umask(0o022)
    try:
        assert cli.main(["--session-path", str(session), "status"]) == 1
        assert os.umask(0o022) == 0o022
    finally:
        os.umask(previous_umask)
    assert modes == [0o600]
    assert S_IMODE(session.parent.stat().st_mode) == 0o700
    assert S_IMODE(session.parent.parent.stat().st_mode) == 0o700
    assert S_IMODE(tmp_path.stat().st_mode) == 0o755


@pytest.mark.skipif(os.name != "posix", reason="requires POSIX permissions")
def test_existing_session_tightened_without_changing_parent(monkeypatch, tmp_path):
    session = tmp_path / "session.json"
    session.touch()
    session.chmod(0o664)
    tmp_path.chmod(0o755)

    def open_session(**kwargs):
        assert S_IMODE(session.stat().st_mode) == 0o600
        client = FakeClient()
        client.is_authenticated = False
        return client

    monkeypatch.setattr(cli, "EeroClient", open_session)
    assert cli.main(["--session-path", str(session), "status"]) == 1
    assert S_IMODE(tmp_path.stat().st_mode) == 0o755


@pytest.mark.parametrize("json_mode", [False, True])
def test_profile_devices_fetched_concurrently_in_profile_order(schedule_client, capsys, json_mode):
    profiles = [
        {"id": "first", "name": REMOTE_TEXT, "devices": []},
        {"url": "/profiles/second", "name": "Second", "devices": []},
    ]
    schedule_client.get_profiles.return_value = {"data": profiles}
    fetched = []

    async def get_devices(*, profile_id, network_id):
        if profile_id == "first":
            await asyncio.sleep(0)
            assert "second" in fetched
        fetched.append(profile_id)
        return {"data": [{"hostname": f"device-{profile_id}"}]}

    schedule_client.get_profile_devices = AsyncMock(side_effect=get_devices)
    assert cli.main(["profiles", "--devices", *(["--json"] if json_mode else [])]) == 0
    output = capsys.readouterr().out
    assert fetched == ["second", "first"]
    assert schedule_client.get_profile_devices.await_count == 2
    if json_mode:
        assert json.loads(output) == [
            {**profile, "devices": [{"hostname": f"device-{profile_id}"}]}
            for profile, profile_id in zip(profiles, ["first", "second"], strict=True)
        ]
    else:
        assert output.index(DISPLAY_TEXT) < output.index("Second")
        assert output.index(f"\n{DISPLAY_TEXT}:") < output.index("device-first") < output.index("\nSecond:")
        assert output.index("\nSecond:") < output.index("device-second")


def test_version_exits_without_client(client, capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out == f"eero {__version__}\n"
    client.get_networks.assert_not_awaited()


def test_version_constructs_no_client(monkeypatch, capsys):
    monkeypatch.setattr(cli, "_client", Mock(side_effect=AssertionError("no client for --version")))
    monkeypatch.setattr(cli, "EeroClient", Mock(side_effect=AssertionError("no client for --version")))
    with pytest.raises(SystemExit) as exc:
        cli.main(["--version"])
    assert exc.value.code == 0


def test_invalid_regex_is_handled_in_device_filter():
    with pytest.raises(SystemExit, match="invalid regex"):
        cli._filter_devices([], name_regex="[")


@pytest.mark.parametrize(("raw", "shown"), [
    ("iPhone\u202eevil", "iPhone\\u202eevil"),
    ("a\u2066b\u2069c", "a\\u2066b\\u2069c"),
    ("zero\u200bwidth\ufeff", "zero\\u200bwidth\\ufeff"),
    ("line\u2028sep\u2029", "line\\u2028sep\\u2029"),
    ("tag\U000e0041", "tag\\U000e0041"),
    ("caf\xe9 \u5bb6", "caf\xe9 \u5bb6"),
])
def test_safe_escapes_bidi_and_invisible_format_characters(raw, shown):
    assert cli._safe(raw) == shown


def test_ambiguous_match_table_escapes_remote_text(device_client, capsys):
    device_client.get_devices.return_value = {"data": [
        {"url": "/devices/a", "hostname": f"lamp {REMOTE_TEXT}", "mac": "aa"},
        {"url": "/devices/b", "hostname": "lamp\u202eevil", "mac": "bb"},
    ]}
    assert cli.main(["block", "lamp"]) == 1
    device_client.block_device.assert_not_awaited()
    captured = capsys.readouterr()
    shown = captured.out + captured.err
    assert DISPLAY_TEXT in shown and "lamp\\u202eevil" in shown
    assert "\x1b" not in shown and "\u202e" not in shown


def test_cli_invalid_filter_regex_exits_cleanly(device_client, capsys):
    with pytest.raises(SystemExit, match="invalid regex"):
        cli.main(["devices", "--filter", "["])


@pytest.mark.skipif(os.name != "posix", reason="requires POSIX permissions")
def test_session_tightening_does_not_follow_symlinks(monkeypatch, tmp_path):
    target = tmp_path / "dotfile.txt"
    target.write_text("unrelated")
    target.chmod(0o644)
    session = tmp_path / "session.json"
    session.symlink_to(target)

    def open_session(**kwargs):
        client = FakeClient()
        client.is_authenticated = False
        return client

    monkeypatch.setattr(cli, "EeroClient", open_session)
    assert cli.main(["--session-path", str(session), "status"]) == 1
    assert S_IMODE(target.stat().st_mode) == 0o644


def test_profile_device_fetch_failure_waits_for_siblings(schedule_client, capsys):
    schedule_client.get_profiles.return_value = {"data": [
        {"id": "slow", "name": "Slow"}, {"id": "bad", "name": "Bad"},
    ]}
    finished = []

    async def get_devices(*, profile_id, network_id):
        if profile_id == "bad":
            raise EeroAPIException(500, "boom")
        await asyncio.sleep(0.01)
        finished.append(profile_id)
        return {"data": []}

    schedule_client.get_profile_devices = AsyncMock(side_effect=get_devices)
    assert cli.main(["profiles", "--devices"]) == 3
    assert finished == ["slow"]
    assert "boom" in capsys.readouterr().err


def test_profile_devices_skip_missing_ids_and_dedupe(schedule_client, capsys):
    schedule_client.get_profiles.return_value = {"data": [
        {"name": "No id one"}, {"name": "No id two"}, {"id": "p1", "name": "One"}, {"id": "p1", "name": "Again"},
    ]}
    schedule_client.get_profile_devices = AsyncMock(return_value={"data": [{"hostname": "dev"}]})
    assert cli.main(["profiles", "--devices", "--json"]) == 0
    schedule_client.get_profile_devices.assert_awaited_once_with(profile_id="p1", network_id="net-1")
    result = json.loads(capsys.readouterr().out)
    assert [len(p["devices"]) for p in result] == [0, 0, 1, 1]


def test_block_apps_append_refuses_unreadable_current_list(apps_client, capsys):
    apps_client.get_blocked_applications.return_value = {"data": {"blocked_applications": "youtube,tiktok"}}
    assert cli.main([*APP_COMMAND, "reddit", "--append", "-y"]) == 3
    assert "refusing --append" in capsys.readouterr().err
    apps_client.set_blocked_applications.assert_not_awaited()


def test_block_apps_dedupes_requested_apps(apps_client):
    apps_client.get_blocked_applications.return_value = {"data": {"blocked_applications": []}}
    assert cli.main([*APP_COMMAND, "YouTube", "youtube", " tiktok ", "-y"]) == 0
    apps_client.set_blocked_applications.assert_awaited_once_with(
        profile_id="profile-1", network_id="net-1", applications=["youtube", "tiktok"],
    )


@pytest.mark.parametrize(("command", "method"), [
    (["rename", "device-1", "new name", "-y"], "set_device_nickname"),
    (["block-cleanup", "remote", "-y"], "block_device"),
    (["profile-create", "New Profile", "-y"], "create_profile"),
    (["profile-assign", "Test Profile", "device-1", "-y"], "set_profile_devices"),
    (["profile-schedule-clear", "Test Profile", "-y"], "clear_profile_schedule"),
    (["profile-block-apps", "Test Profile", "youtube", "-y"], "set_blocked_applications"),
])
def test_yes_flag_writes_without_reading_stdin(device_client, schedule_client, monkeypatch, command, method):
    device_client.get_profile_devices = AsyncMock(return_value={"data": {"devices": []}})
    device_client.get_blocked_applications = AsyncMock(return_value={"data": {}})
    write = AsyncMock(return_value={"data": {}})
    setattr(schedule_client, method, write)
    prompt = Mock(side_effect=AssertionError("input() must not be called with --yes"))
    monkeypatch.setattr("builtins.input", prompt)
    assert cli.main(command) == 0
    write.assert_awaited()
    prompt.assert_not_called()


def test_block_apps_normalizes_remote_entries(apps_client, monkeypatch):
    apps_client.get_blocked_applications.return_value = {
        "data": {"blocked_applications": [" YouTube ", "", None, "tiktok"]},
    }
    assert cli.main([*APP_COMMAND, "reddit", "--append", "-y"]) == 0
    apps_client.set_blocked_applications.assert_awaited_once_with(
        profile_id="profile-1", network_id="net-1", applications=["reddit", "tiktok", "youtube"],
    )


def test_profile_table_not_printed_when_device_fetch_fails(schedule_client, capsys):
    schedule_client.get_profile_devices = AsyncMock(side_effect=EeroAPIException(500, "boom"))
    assert cli.main(["profiles", "--devices"]) == 3
    assert capsys.readouterr().out == ""


def test_prompt_goes_to_stderr_not_stdout(schedule_client, monkeypatch, capsys):
    schedule_client.create_profile = AsyncMock(return_value={"data": {"id": "p9", "name": "Kids"}})
    monkeypatch.setattr("sys.stdin", __import__("io").StringIO("y\n"))
    assert cli.main(["profile-create", "Kids"]) == 0
    captured = capsys.readouterr()
    assert "Proceed? [y/N] " in captured.err
    assert "Proceed?" not in captured.out
    schedule_client.create_profile.assert_awaited_once()


@pytest.mark.parametrize("payload", [
    {"data": {}},
    {"data": {"security": {"blocked_applications": ["tiktok"]}}},
    {"data": []},
    {},
])
def test_block_apps_append_refuses_when_field_missing(apps_client, capsys, payload):
    apps_client.get_blocked_applications.return_value = payload
    assert cli.main([*APP_COMMAND, "youtube", "--append", "-y"]) == 3
    assert "refusing --append" in capsys.readouterr().err
    apps_client.set_blocked_applications.assert_not_awaited()


def test_block_apps_replace_still_works_when_field_missing(apps_client):
    apps_client.get_blocked_applications.return_value = {"data": {}}
    assert cli.main([*APP_COMMAND, "youtube", "-y"]) == 0
    apps_client.set_blocked_applications.assert_awaited_once_with(
        profile_id="profile-1", network_id="net-1", applications=["youtube"],
    )


def test_cleanup_yes_flag_writes_without_reading_stdin(device_client, monkeypatch):
    forget = AsyncMock(return_value={})
    monkeypatch.setattr(cli, "_forget_device", forget)
    monkeypatch.setattr("builtins.input", Mock(side_effect=AssertionError("input() must not be called with --yes")))
    assert cli.main(["cleanup", "remote", "-y"]) == 0
    forget.assert_awaited_once()


@pytest.mark.skipif(os.name != "posix", reason="requires POSIX permissions")
def test_auth_tightens_session_but_not_symlink_target(client, monkeypatch, tmp_path, capsys):
    target = tmp_path / "dotfile.txt"
    target.write_text("{}")
    target.chmod(0o644)
    session = tmp_path / "session.json"
    session.symlink_to(target)
    client.verify = AsyncMock(return_value=True)
    monkeypatch.setattr(cli, "EeroClient", Mock(return_value=client))
    assert cli.main(["--session-path", str(session), "auth", "--code", "123456"]) == 0
    assert S_IMODE(target.stat().st_mode) == 0o644


@pytest.mark.skipif(os.name != "posix", reason="requires POSIX permissions")
def test_auth_tightens_existing_regular_session(client, monkeypatch, tmp_path, capsys):
    session = tmp_path / "session.json"
    session.write_text("{}")
    session.chmod(0o644)
    client.verify = AsyncMock(side_effect=lambda code: session.chmod(0o644) or True)
    monkeypatch.setattr(cli, "EeroClient", Mock(return_value=client))
    assert cli.main(["--session-path", str(session), "auth", "--code", "123456"]) == 0
    assert S_IMODE(session.stat().st_mode) == 0o600
