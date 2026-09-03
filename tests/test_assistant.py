"""Tests for Alpha orchestration."""

from airo.bluetooth import (
    BluetoothDevice,
    BluetoothInterface,
    BluetoothOperationResult,
)
from airo.config import AiroConfig
from airo.core.assistant import Alpha


class FakeBluetooth(BluetoothInterface):
    """In-memory Bluetooth implementation used only by tests."""

    def __init__(self) -> None:
        self.devices = {
            "My Earphones": BluetoothDevice(
                name="My Earphones",
                identifier="AA:BB:CC:DD:EE:FF",
                connected=False,
            )
        }
        self.connection_requests: list[str] = []
        self.disconnection_requests: list[str] = []
        self.status_requests: list[str] = []

    def discover_devices(self) -> list[BluetoothDevice]:
        return list(self.devices.values())

    def get_device(self, identifier: str) -> BluetoothDevice | None:
        return next(
            (
                device
                for device in self.devices.values()
                if identifier in (device.name, device.identifier)
            ),
            None,
        )

    def connect(self, identifier: str) -> BluetoothOperationResult:
        self.connection_requests.append(identifier)
        device = self.get_device(identifier)
        if device is None:
            return BluetoothOperationResult(False, "Device not found.")
        device.connected = True
        return BluetoothOperationResult(True, "Connected.", device)

    def disconnect(self, identifier: str) -> BluetoothOperationResult:
        self.disconnection_requests.append(identifier)
        device = self.get_device(identifier)
        if device is None:
            return BluetoothOperationResult(False, "Device not found.")
        device.connected = False
        return BluetoothOperationResult(True, "Disconnected.", device)

    def connection_state(self, identifier: str) -> bool | None:
        self.status_requests.append(identifier)
        device = self.get_device(identifier)
        return device.connected if device is not None else False


def test_alpha_uses_bluetooth_interface() -> None:
    bluetooth = FakeBluetooth()
    alpha = Alpha(AiroConfig(), bluetooth=bluetooth)

    assert alpha.connect_bluetooth_device("My Earphones") is True
    assert bluetooth.is_connected("My Earphones") is True


def test_connection_request_is_delegated() -> None:
    bluetooth = FakeBluetooth()
    alpha = Alpha(AiroConfig(), bluetooth=bluetooth)

    alpha.connect_bluetooth_device("AA:BB:CC:DD:EE:FF")

    assert bluetooth.connection_requests == ["AA:BB:CC:DD:EE:FF"]


def test_disconnection_request_is_delegated() -> None:
    bluetooth = FakeBluetooth()
    alpha = Alpha(AiroConfig(), bluetooth=bluetooth)

    assert alpha.disconnect_bluetooth_device("My Earphones") is True
    assert bluetooth.disconnection_requests == ["My Earphones"]


def test_alpha_handles_unavailable_bluetooth(caplog) -> None:
    alpha = Alpha(AiroConfig(), bluetooth=None)

    assert alpha.connect_bluetooth_device("My Earphones") is False
    assert "Bluetooth is unavailable" in caplog.text


def test_status_request_is_delegated_through_bluetooth_interface() -> None:
    bluetooth = FakeBluetooth()
    alpha = Alpha(AiroConfig(), bluetooth)

    result = alpha.bluetooth_device_status("My Earphones")

    assert result.message == "Disconnected"
    assert bluetooth.status_requests == ["AA:BB:CC:DD:EE:FF"]
