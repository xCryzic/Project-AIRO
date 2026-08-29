"""Alpha assistant orchestration."""

from __future__ import annotations

import logging

from airo.bluetooth.interface import BluetoothInterface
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

    def connect_bluetooth_device(self, identifier: str) -> bool:
        """Request a Bluetooth connection through the configured subsystem.

        Returns ``False`` when no Bluetooth implementation is configured.
        """
        if self.bluetooth is None:
            logger.warning(
                "Bluetooth is unavailable; cannot connect to %s", identifier
            )
            return False

        logger.info("Requesting Bluetooth connection to %s", identifier)
        return self.bluetooth.connect(identifier)
