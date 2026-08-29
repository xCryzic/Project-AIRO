"""Bluetooth subsystem contract."""

from __future__ import annotations

from abc import ABC, abstractmethod

from airo.bluetooth.models import BluetoothDevice


class BluetoothInterface(ABC):
    """Platform-independent interface implemented by Bluetooth backends."""

    @abstractmethod
    def discover_devices(self) -> list[BluetoothDevice]:
        """Discover and return nearby or known Bluetooth devices."""

    @abstractmethod
    def get_device(self, identifier: str) -> BluetoothDevice | None:
        """Return a device matching a name or address, if available."""

    @abstractmethod
    def connect(self, identifier: str) -> bool:
        """Connect to a device by name or address and report success."""

    @abstractmethod
    def disconnect(self, identifier: str) -> bool:
        """Disconnect from a device by name or address and report success."""

    @abstractmethod
    def is_connected(self, identifier: str) -> bool:
        """Return whether the identified device is connected."""
