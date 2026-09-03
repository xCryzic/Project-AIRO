"""Platform-independent Bluetooth contracts and models."""

from airo.bluetooth.interface import (
    AmbiguousBluetoothDeviceError,
    BluetoothInterface,
    BluetoothUnavailableError,
)
from airo.bluetooth.models import BluetoothDevice, BluetoothOperationResult

__all__ = [
    "AmbiguousBluetoothDeviceError",
    "BluetoothDevice",
    "BluetoothInterface",
    "BluetoothOperationResult",
    "BluetoothUnavailableError",
]
