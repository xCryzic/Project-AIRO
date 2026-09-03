"""Bluetooth subsystem contract."""

from __future__ import annotations

from abc import ABC, abstractmethod

from airo.bluetooth.models import BluetoothDevice, BluetoothOperationResult


class AmbiguousBluetoothDeviceError(LookupError):
    """Raised when an exact device name resolves to multiple identifiers."""

    def __init__(self, name: str, devices: list[BluetoothDevice]) -> None:
        self.name = name
        self.devices = devices
        identifiers = ", ".join(device.identifier for device in devices)
        super().__init__(f"Multiple devices are named {name!r}: {identifiers}")


class BluetoothUnavailableError(RuntimeError):
    """Raised when the platform Bluetooth subsystem cannot be queried."""


class BluetoothInterface(ABC):
    """Platform-independent interface implemented by Bluetooth backends."""

    @abstractmethod
    def discover_devices(self) -> list[BluetoothDevice]:
        """Discover and return nearby or known Bluetooth devices."""

    @abstractmethod
    def get_device(self, identifier: str) -> BluetoothDevice | None:
        """Return a device matching a name or platform identifier, if available."""

    @abstractmethod
    def connect(self, identifier: str) -> BluetoothOperationResult:
        """Connect to a device by exact name or identifier."""

    @abstractmethod
    def disconnect(self, identifier: str) -> BluetoothOperationResult:
        """Disconnect from a device by exact name or identifier."""

    @abstractmethod
    def connection_state(self, identifier: str) -> bool | None:
        """Return connected, disconnected, or unknown for a device."""

    def is_connected(self, identifier: str) -> bool:
        """Return whether a device is known to be connected."""
        return self.connection_state(identifier) is True
