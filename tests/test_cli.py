"""Tests for Alpha's small command-line interface."""

from airo.__main__ import main
from tests.test_assistant import FakeBluetooth


def test_plain_alpha_still_starts_without_discovery(capsys) -> None:
    bluetooth = FakeBluetooth()

    assert main([], bluetooth_factory=lambda: bluetooth) == 0
    assert bluetooth.connection_requests == []
    assert capsys.readouterr().out == ""


def test_bluetooth_list_command_prints_devices(capsys) -> None:
    bluetooth = FakeBluetooth()

    assert main(
        ["bluetooth", "list"], bluetooth_factory=lambda: bluetooth
    ) == 0

    output = capsys.readouterr().out
    assert "My Earphones" in output
    assert "AA:BB:CC:DD:EE:FF" in output
    assert "Status: Disconnected" in output


def test_bluetooth_status_command(capsys) -> None:
    bluetooth = FakeBluetooth()

    assert main(
        ["bluetooth", "status", "My Earphones"],
        bluetooth_factory=lambda: bluetooth,
    ) == 0

    assert "My Earphones: Disconnected" in capsys.readouterr().out


def test_connect_command_routes_through_alpha(capsys) -> None:
    bluetooth = FakeBluetooth()

    assert main(
        ["connect", "My Earphones"], bluetooth_factory=lambda: bluetooth
    ) == 0

    assert bluetooth.connection_requests == ["My Earphones"]
    assert "Connected." in capsys.readouterr().out


def test_disconnect_command_routes_through_alpha(capsys) -> None:
    bluetooth = FakeBluetooth()
    bluetooth.devices["My Earphones"].connected = True

    assert main(
        ["disconnect", "My Earphones"], bluetooth_factory=lambda: bluetooth
    ) == 0

    assert bluetooth.disconnection_requests == ["My Earphones"]
    assert "Disconnected." in capsys.readouterr().out


def test_unknown_device_command_returns_failure(capsys) -> None:
    bluetooth = FakeBluetooth()

    assert main(
        ["connect", "Unknown"], bluetooth_factory=lambda: bluetooth
    ) == 1

    assert "Reason: Device not found." in capsys.readouterr().out
