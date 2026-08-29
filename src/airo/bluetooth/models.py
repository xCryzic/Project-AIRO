"""Bluetooth domain models."""

from dataclasses import dataclass


@dataclass(slots=True)
class BluetoothDevice:
    """A Bluetooth device known to a Bluetooth subsystem."""

    name: str
    address: str
    connected: bool = False
