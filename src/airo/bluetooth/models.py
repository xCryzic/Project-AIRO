"""Bluetooth domain models."""

from dataclasses import dataclass


@dataclass(slots=True)
class BluetoothDevice:
    """A Bluetooth device known to a Bluetooth subsystem.

    ``identifier`` is the backend's stable platform identifier. ``connected``
    and ``paired`` are ``None`` when the platform does not provide a reliable
    state.
    """

    name: str
    identifier: str
    connected: bool | None = None
    paired: bool | None = None

    @property
    def address(self) -> str:
        """Return the identifier under the legacy compatibility name."""
        return self.identifier


@dataclass(frozen=True, slots=True)
class BluetoothOperationResult:
    """Outcome of a Bluetooth operation with a user-readable explanation."""

    success: bool
    message: str
    device: BluetoothDevice | None = None
