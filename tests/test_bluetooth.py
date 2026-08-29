"""Tests for Bluetooth foundation types."""

from dataclasses import asdict

from airo.bluetooth import BluetoothDevice


def test_bluetooth_device_defaults_to_disconnected() -> None:
    device = BluetoothDevice(name="My Earphones", address="AA:BB:CC:DD:EE:FF")

    assert device.name == "My Earphones"
    assert device.address == "AA:BB:CC:DD:EE:FF"
    assert device.connected is False


def test_bluetooth_device_connection_state_is_mutable() -> None:
    device = BluetoothDevice(name="Speaker", address="11:22:33:44:55:66")

    device.connected = True

    assert asdict(device)["connected"] is True
