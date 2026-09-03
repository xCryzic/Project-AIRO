"""Alpha assistant orchestration."""

from __future__ import annotations

import logging

from airo.bluetooth.interface import (
    AmbiguousBluetoothDeviceError,
    BluetoothInterface,
)
from airo.bluetooth.models import BluetoothDevice, BluetoothOperationResult
from airo.config import AiroConfig


logger = logging.getLogger(__name__)


class Alpha:
    """Main AIRO assistant and capability orchestrator.

    Alpha depends only on platform-independent capability interfaces. Concrete
    platform implementations can be supplied without changing this class.
    """

    def __init__(
        self,
        config: AiroConfig,
        bluetooth: BluetoothInterface | None = None,
    ) -> None:
        self.config = config
        self.bluetooth = bluetooth

    def start(self) -> None:
        """Start the assistant's currently configured services."""
        logger.info("%s is starting", self.config.assistant_name)

    def discover_bluetooth_devices(self) -> list[BluetoothDevice]:
        """Discover devices through the configured Bluetooth subsystem safely."""
        if self.bluetooth is None:
            logger.warning("Bluetooth discovery is unavailable")
            return []

        try:
            return self.bluetooth.discover_devices()
        except Exception:
            logger.exception("Bluetooth discovery failed")
            return []

    def connect_bluetooth_device(self, identifier: str) -> bool:
        """Request a Bluetooth connection through the configured subsystem.

        Returns ``False`` when no Bluetooth implementation is configured.
        """
        return self.connect_bluetooth_device_detailed(identifier).success

    def connect_bluetooth_device_detailed(
        self, identifier: str
    ) -> BluetoothOperationResult:
        """Request a connection and return its detailed outcome."""
        if self.bluetooth is None:
            logger.warning(
                "Bluetooth is unavailable; cannot connect to %s", identifier
            )
            return BluetoothOperationResult(False, "Bluetooth is unavailable.")

        logger.info("Requesting Bluetooth connection to %s", identifier)
        try:
            return self.bluetooth.connect(identifier)
        except Exception as error:
            logger.warning("Bluetooth connection failed: %s", error)
            return BluetoothOperationResult(False, str(error))

    def disconnect_bluetooth_device(self, identifier: str) -> bool:
        """Request a Bluetooth disconnection and report success."""
        return self.disconnect_bluetooth_device_detailed(identifier).success

    def disconnect_bluetooth_device_detailed(
        self, identifier: str
    ) -> BluetoothOperationResult:
        """Request a disconnection and return its detailed outcome."""
        if self.bluetooth is None:
            logger.warning(
                "Bluetooth is unavailable; cannot disconnect from %s", identifier
            )
            return BluetoothOperationResult(False, "Bluetooth is unavailable.")

        logger.info("Requesting Bluetooth disconnection from %s", identifier)
        try:
            return self.bluetooth.disconnect(identifier)
        except Exception as error:
            logger.warning("Bluetooth disconnection failed: %s", error)
            return BluetoothOperationResult(False, str(error))

    def bluetooth_device_status(
        self, identifier: str
    ) -> BluetoothOperationResult:
        """Look up a device and return its current three-state status."""
        if self.bluetooth is None:
            return BluetoothOperationResult(False, "Bluetooth is unavailable.")

        try:
            device = self.bluetooth.get_device(identifier)
        except AmbiguousBluetoothDeviceError as error:
            return BluetoothOperationResult(False, str(error))
        except Exception as error:
            logger.warning("Bluetooth status lookup failed: %s", error)
            return BluetoothOperationResult(False, str(error))

        if device is None:
            return BluetoothOperationResult(
                False, f"Bluetooth device {identifier!r} was not found."
            )
        try:
            device.connected = self.bluetooth.connection_state(device.identifier)
        except Exception as error:
            logger.warning("Bluetooth status refresh failed: %s", error)
            device.connected = None
        state = {True: "Connected", False: "Disconnected", None: "Unknown"}[
            device.connected
        ]
        return BluetoothOperationResult(True, state, device)
