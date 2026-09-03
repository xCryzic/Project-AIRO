"""Tests for Bluetooth foundation types."""

from dataclasses import asdict

from airo.bluetooth import BluetoothDevice


def test_bluetooth_device_defaults_to_unknown_state() -> None:
    device = BluetoothDevice(
        name="My Earphones", identifier="AA:BB:CC:DD:EE:FF"
    )

    assert device.name == "My Earphones"
    assert device.identifier == "AA:BB:CC:DD:EE:FF"
    assert device.address == "AA:BB:CC:DD:EE:FF"
    assert device.connected is None


def test_bluetooth_device_connection_state_is_mutable() -> None:
    device = BluetoothDevice(name="Speaker", identifier="11:22:33:44:55:66")

    device.connected = True

    assert asdict(device)["connected"] is True
