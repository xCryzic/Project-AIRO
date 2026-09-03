"""Windows Bluetooth discovery and supported device operations through WinRT."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
import logging
from typing import Any, Protocol

from airo.bluetooth.interface import (
    AmbiguousBluetoothDeviceError,
    BluetoothInterface,
    BluetoothUnavailableError,
)
from airo.bluetooth.models import BluetoothDevice, BluetoothOperationResult


logger = logging.getLogger(__name__)

_CONNECTED_PROPERTY = "System.Devices.Aep.IsConnected"
_PAIRED_PROPERTY = "System.Devices.Aep.IsPaired"
_PRESENT_PROPERTY = "System.Devices.Aep.IsPresent"
_ADDRESS_PROPERTY = "System.Devices.Aep.DeviceAddress"
_STATUS_PROPERTIES = (
    _CONNECTED_PROPERTY,
    _PAIRED_PROPERTY,
    _PRESENT_PROPERTY,
    _ADDRESS_PROPERTY,
)
_UNNAMED_DEVICE = "(Unnamed Bluetooth device)"
_DEFAULT_TIMEOUT_SECONDS = 15.0
_DEFAULT_DISCOVERY_TIMEOUT_SECONDS = 5.0
_INTERNAL_DEVICE_NAMES = {
    "bluetooth device (rfcomm protocol tdi)",
    "microsoft bluetooth enumerator",
    "microsoft bluetooth le enumerator",
}
_TRANSPORT_NAME_SUFFIXES = (" avrcp transport",)


class _WindowsDeviceInfo(Protocol):
    """The subset of WinRT DeviceInformation consumed by this module."""

    id: str
    name: str
    properties: Mapping[str, Any]


DeviceEnumerator = Callable[[], Iterable[_WindowsDeviceInfo]]
DiscoverySource = Callable[[float], Iterable[_WindowsDeviceInfo]]
AdapterChecker = Callable[[float], bool | None]
DeviceOperation = Callable[[BluetoothDevice, float], BluetoothOperationResult]
DeviceStateReader = Callable[[BluetoothDevice, float], object]


class BluetoothEnumerationTimeout(TimeoutError):
    """Raised when a bounded Windows enumeration does not complete in time."""


class WindowsBluetooth(BluetoothInterface):
    """Bluetooth backend based on public Windows Runtime APIs.

    WinRT offers real, verifiable connections for BLE/GATT and some classic
    RFCOMM devices. It does not expose a generic public connect/disconnect API
    for every profile, notably many OS-managed audio endpoints.
    """

    def __init__(
        self,
        enumerator: DeviceEnumerator | None = None,
        classic_enumerator: DiscoverySource | None = None,
        ble_enumerator: DiscoverySource | None = None,
        adapter_checker: AdapterChecker | None = None,
        state_reader: DeviceStateReader | None = None,
        connector: DeviceOperation | None = None,
        disconnector: DeviceOperation | None = None,
        timeout_seconds: float = _DEFAULT_TIMEOUT_SECONDS,
        discovery_timeout_seconds: float = _DEFAULT_DISCOVERY_TIMEOUT_SECONDS,
    ) -> None:
        if enumerator is not None:
            self._discovery_sources = (("injected", lambda _timeout: enumerator()),)
        else:
            self._discovery_sources = (
                ("classic", classic_enumerator or self._enumerate_classic_devices),
                ("Low Energy", ble_enumerator or self._enumerate_ble_devices),
            )
        self._adapter_checker = (
            adapter_checker
            if adapter_checker is not None
            else (lambda _timeout: True)
            if enumerator is not None
            else self._check_winrt_adapter
        )
        self._state_reader = (
            state_reader
            if state_reader is not None
            else (lambda device, _timeout: device.connected)
            if enumerator is not None
            else self._read_current_connection_state
        )
        self._connector = connector or self._connect_winrt_device
        self._disconnector = disconnector or self._disconnect_winrt_device
        self._timeout_seconds = timeout_seconds
        self._discovery_timeout_seconds = discovery_timeout_seconds
        self._devices: dict[str, BluetoothDevice] = {}
        self._native_handles: dict[str, tuple[Any, Any]] = {}
        self._last_discovery_error: str | None = None

    def discover_devices(self) -> list[BluetoothDevice]:
        """Return a deduplicated snapshot of devices exposed by Windows."""
        logger.info("Windows Bluetooth discovery started")
        try:
            adapter_available = self._adapter_checker(self._discovery_timeout_seconds)
        except Exception as error:
            adapter_available = None
            logger.warning("Windows Bluetooth adapter check failed: %s", error)

        if adapter_available is False:
            self._last_discovery_error = "Bluetooth adapter unavailable."
            self._devices = {}
            logger.warning(self._last_discovery_error)
            return []

        api_devices: list[_WindowsDeviceInfo] = []
        failures: list[str] = []
        successful_sources = 0
        for source_name, source in self._discovery_sources:
            try:
                source_devices = list(source(self._discovery_timeout_seconds))
            except BluetoothEnumerationTimeout:
                message = (
                    f"Windows {source_name} Bluetooth enumeration timed out "
                    f"after {self._discovery_timeout_seconds:g} seconds"
                )
                failures.append(message)
                logger.warning(message)
                continue
            except Exception as error:
                message = (
                    f"Windows {source_name} Bluetooth enumeration failed: {error}"
                )
                failures.append(message)
                logger.warning(message)
                logger.debug(
                    "%s enumeration failure details", source_name, exc_info=True
                )
                continue

            successful_sources += 1
            api_devices.extend(source_devices)

        if successful_sources == 0:
            self._last_discovery_error = "; ".join(failures)
            self._devices = {}
            logger.warning("Windows Bluetooth discovery failed")
            return []

        devices = self._convert_devices(api_devices)

        self._last_discovery_error = None
        self._devices = {
            device.identifier.casefold(): device for device in devices
        }
        logger.info("Windows Bluetooth discovery found %d device(s)", len(devices))
        return devices

    def get_device(self, identifier: str) -> BluetoothDevice | None:
        """Resolve an exact device ID or exact case-insensitive name."""
        if not self._devices:
            self.discover_devices()
        if self._last_discovery_error:
            raise BluetoothUnavailableError(self._last_discovery_error)

        normalized = identifier.strip().casefold()
        direct_match = self._devices.get(normalized)
        if direct_match is not None:
            return direct_match

        matches = [
            device
            for device in self._devices.values()
            if device.name.casefold() == normalized
        ]
        if len(matches) > 1:
            raise AmbiguousBluetoothDeviceError(identifier, matches)
        return matches[0] if matches else None

    def connect(self, identifier: str) -> BluetoothOperationResult:
        """Connect a paired device when its WinRT transport supports it."""
        device, failure = self._resolve_for_operation(identifier)
        if failure is not None:
            return failure
        assert device is not None

        if device.connected is True:
            return BluetoothOperationResult(
                True, f"{device.name} is already connected.", device
            )
        if device.paired is False:
            return BluetoothOperationResult(
                False,
                f"{device.name} is not paired. Pair it in Windows first.",
                device,
            )

        try:
            result = self._connector(device, self._timeout_seconds)
        except TimeoutError:
            result = BluetoothOperationResult(
                False, f"Connection to {device.name} timed out.", device
            )
        except Exception as error:
            logger.warning("Windows Bluetooth connection failed: %s", error)
            logger.debug("Windows connection failure details", exc_info=True)
            result = BluetoothOperationResult(
                False, f"Windows Bluetooth error: {error}", device
            )

        if result.success:
            device.connected = True
        return result

    def disconnect(self, identifier: str) -> BluetoothOperationResult:
        """Disconnect a device when WinRT can release and verify its transport."""
        device, failure = self._resolve_for_operation(identifier)
        if failure is not None:
            return failure
        assert device is not None

        if device.connected is False:
            return BluetoothOperationResult(
                True, f"{device.name} is already disconnected.", device
            )

        try:
            result = self._disconnector(device, self._timeout_seconds)
        except TimeoutError:
            result = BluetoothOperationResult(
                False, f"Disconnection from {device.name} timed out.", device
            )
        except Exception as error:
            logger.warning("Windows Bluetooth disconnection failed: %s", error)
            logger.debug("Windows disconnection failure details", exc_info=True)
            result = BluetoothOperationResult(
                False, f"Windows Bluetooth error: {error}", device
            )

        if result.success:
            device.connected = False
        return result

    def connection_state(self, identifier: str) -> bool | None:
        """Return Windows' current connected, disconnected, or unknown state."""
        device = self.get_device(identifier)
        if device is None:
            return None

        try:
            refreshed = self._state_reader(
                device, self._discovery_timeout_seconds
            )
        except TimeoutError:
            logger.warning(
                "Windows Bluetooth status request for %s timed out after %g seconds",
                device.name,
                self._discovery_timeout_seconds,
            )
            return device.connected
        except Exception as error:
            logger.warning(
                "Windows Bluetooth status request for %s failed: %s",
                device.name,
                error,
            )
            logger.debug("Windows status request failure details", exc_info=True)
            return device.connected

        state = refreshed if isinstance(refreshed, bool) else None
        device.connected = state
        return state

    def _resolve_for_operation(
        self, identifier: str
    ) -> tuple[BluetoothDevice | None, BluetoothOperationResult | None]:
        try:
            device = self.get_device(identifier)
        except AmbiguousBluetoothDeviceError as error:
            return None, BluetoothOperationResult(False, str(error))
        except BluetoothUnavailableError as error:
            return None, BluetoothOperationResult(False, str(error))

        if device is not None:
            return device, None
        return None, BluetoothOperationResult(
            False, f"Bluetooth device {identifier!r} was not found."
        )

    @staticmethod
    def _convert_devices(
        api_devices: Iterable[_WindowsDeviceInfo],
    ) -> list[BluetoothDevice]:
        devices_by_id: dict[str, BluetoothDevice] = {}

        for api_device in api_devices:
            identifier = str(getattr(api_device, "id", "")).strip()
            if not identifier:
                logger.debug("Ignoring Bluetooth result without a Windows device ID")
                continue

            name = str(getattr(api_device, "name", "") or "").strip()
            normalized_name = name.casefold()
            if normalized_name in _INTERNAL_DEVICE_NAMES or normalized_name.endswith(
                _TRANSPORT_NAME_SUFFIXES
            ):
                logger.debug("Ignoring internal Bluetooth device %s", name)
                continue
            properties = getattr(api_device, "properties", {}) or {}
            connected_value = properties.get(_CONNECTED_PROPERTY)
            paired_value = properties.get(_PAIRED_PROPERTY)
            connected = WindowsBluetooth._state_value(connected_value)
            paired = WindowsBluetooth._state_value(paired_value)
            WindowsBluetooth._log_status_properties(
                name or _UNNAMED_DEVICE, properties
            )

            key = identifier.casefold()
            candidate = BluetoothDevice(
                name=name or _UNNAMED_DEVICE,
                identifier=identifier,
                connected=connected,
                paired=paired,
            )
            current = devices_by_id.get(key)
            if current is None:
                devices_by_id[key] = candidate
                continue
            if current.name == _UNNAMED_DEVICE and name:
                current.name = name
            current.connected = WindowsBluetooth._merge_state(
                current.connected, connected
            )
            current.paired = WindowsBluetooth._merge_state(current.paired, paired)

        return list(devices_by_id.values())

    @staticmethod
    def _merge_state(current: bool | None, candidate: bool | None) -> bool | None:
        if current is True or candidate is True:
            return True
        if current is False or candidate is False:
            return False
        return None

    @staticmethod
    def _state_value(value: object) -> bool | None:
        """Map only real Windows Boolean values to AIRO's three-state model."""
        if isinstance(value, bool):
            return value
        if value is None:
            return None

        try:
            from winrt._winrt import unbox_boolean

            unboxed = unbox_boolean(value)
        except (ImportError, OSError, TypeError, ValueError):
            return None
        return unboxed if isinstance(unboxed, bool) else None

    @staticmethod
    def _string_value(value: object) -> str | None:
        """Safely unbox a WinRT string used only for diagnostics."""
        if isinstance(value, str):
            return value
        if value is None:
            return None

        try:
            from winrt._winrt import unbox_string

            unboxed = unbox_string(value)
        except (ImportError, OSError, TypeError, ValueError):
            return None
        return unboxed if isinstance(unboxed, str) else None

    @staticmethod
    def _log_status_properties(
        device_name: str, properties: Mapping[str, Any]
    ) -> None:
        logger.debug(
            "Bluetooth status properties for %s: IsConnected=%r, IsPaired=%r, "
            "IsPresent=%r, DeviceAddress=%r",
            device_name,
            WindowsBluetooth._state_value(properties.get(_CONNECTED_PROPERTY)),
            WindowsBluetooth._state_value(properties.get(_PAIRED_PROPERTY)),
            WindowsBluetooth._state_value(properties.get(_PRESENT_PROPERTY)),
            WindowsBluetooth._string_value(properties.get(_ADDRESS_PROPERTY)),
        )

    @classmethod
    def _enumerate_classic_devices(
        cls, timeout_seconds: float
    ) -> Iterable[_WindowsDeviceInfo]:
        from winrt.windows.devices.bluetooth import BluetoothDevice

        selector = BluetoothDevice.get_device_selector_from_pairing_state(True)
        return cls._find_all_devices(selector, timeout_seconds)

    @classmethod
    def _enumerate_ble_devices(
        cls, timeout_seconds: float
    ) -> Iterable[_WindowsDeviceInfo]:
        from winrt.windows.devices.bluetooth import BluetoothLEDevice

        selector = BluetoothLEDevice.get_device_selector_from_pairing_state(True)
        return cls._find_all_devices(selector, timeout_seconds)

    @classmethod
    def _find_all_devices(
        cls, selector: str, timeout_seconds: float
    ) -> Iterable[_WindowsDeviceInfo]:
        from winrt.windows.devices.enumeration import (
            DeviceInformation,
            DeviceInformationKind,
        )

        operation = (
            DeviceInformation.find_all_async_with_kind_aqs_filter_and_additional_properties(
                selector,
                list(_STATUS_PROPERTIES),
                DeviceInformationKind.ASSOCIATION_ENDPOINT,
            )
        )
        try:
            return cls._wait_for_operation(operation, timeout_seconds)
        except TimeoutError as error:
            raise BluetoothEnumerationTimeout from error

    @classmethod
    def _check_winrt_adapter(cls, timeout_seconds: float) -> bool | None:
        from winrt.windows.devices.bluetooth import BluetoothAdapter

        try:
            operation = BluetoothAdapter.get_default_async()
            adapter = cls._wait_for_operation(operation, timeout_seconds)
        except (OSError, TimeoutError) as error:
            logger.debug("Could not determine Bluetooth adapter state: %s", error)
            return None
        return adapter is not None

    @staticmethod
    def _wait_for_operation(operation: Any, timeout_seconds: float) -> Any:
        from winrt.windows.foundation import AsyncStatus

        status = operation.wait(timeout_seconds)
        if status == AsyncStatus.STARTED:
            operation.cancel()
            operation.close()
            raise TimeoutError
        try:
            return operation.get()
        finally:
            operation.close()

    def _open_native_device(
        self, device: BluetoothDevice, timeout_seconds: float
    ) -> Any:
        from winrt.windows.devices.bluetooth import BluetoothDevice, BluetoothLEDevice

        native_type = (
            BluetoothLEDevice
            if device.identifier.casefold().startswith("bluetoothle#")
            else BluetoothDevice
            if device.identifier.casefold().startswith("bluetooth#")
            else None
        )
        if native_type is None:
            return None
        operation = native_type.from_id_async(device.identifier)
        return self._wait_for_operation(operation, timeout_seconds)

    def _connect_winrt_device(
        self, device: BluetoothDevice, timeout_seconds: float
    ) -> BluetoothOperationResult:
        from winrt.windows.devices.bluetooth import (
            BluetoothCacheMode,
            BluetoothConnectionStatus,
            BluetoothError,
        )
        from winrt.windows.devices.bluetooth.genericattributeprofile import (
            GattCommunicationStatus,
        )

        native = self._open_native_device(device, timeout_seconds)
        if native is None:
            return BluetoothOperationResult(
                False,
                "Windows does not expose a supported transport for this device ID.",
                device,
            )

        if device.identifier.casefold().startswith("bluetoothle#"):
            operation = native.get_gatt_services_with_cache_mode_async(
                BluetoothCacheMode.UNCACHED
            )
            service_result = self._wait_for_operation(operation, timeout_seconds)
            transport_success = service_result.status == GattCommunicationStatus.SUCCESS
            transport_error = service_result.status.name
        else:
            operation = native.get_rfcomm_services_with_cache_mode_async(
                BluetoothCacheMode.UNCACHED
            )
            service_result = self._wait_for_operation(operation, timeout_seconds)
            transport_success = service_result.error == BluetoothError.SUCCESS
            transport_error = service_result.error.name

        connected = native.connection_status == BluetoothConnectionStatus.CONNECTED
        if transport_success and connected:
            self._native_handles[device.identifier.casefold()] = (
                native,
                service_result,
            )
            return BluetoothOperationResult(
                True, f"Connected to {device.name}.", device
            )

        self._close_native_handle((native, service_result))
        return BluetoothOperationResult(
            False,
            "Windows could not establish a supported GATT/RFCOMM connection "
            f"({transport_error}). This device profile may be OS-managed.",
            device,
        )

    def _disconnect_winrt_device(
        self, device: BluetoothDevice, timeout_seconds: float
    ) -> BluetoothOperationResult:
        key = device.identifier.casefold()
        handle = self._native_handles.pop(key, None)
        if handle is None:
            native = self._open_native_device(device, timeout_seconds)
            if native is None:
                return BluetoothOperationResult(
                    False,
                    "Windows does not expose a supported transport for this device ID.",
                    device,
                )
            handle = (native, None)

        self._close_native_handle(handle)
        state = self._read_winrt_connection_state(device, timeout_seconds)
        if state is False:
            return BluetoothOperationResult(
                True, f"Disconnected from {device.name}.", device
            )
        if state is True:
            reason = (
                "Windows still reports the device as connected. Another app or an "
                "OS-managed profile may own the connection."
            )
        else:
            reason = "Windows could not verify that the device disconnected."
        return BluetoothOperationResult(False, reason, device)

    def _read_winrt_connection_state(
        self, device: BluetoothDevice, timeout_seconds: float
    ) -> bool | None:
        from winrt.windows.devices.bluetooth import BluetoothConnectionStatus

        try:
            native = self._open_native_device(device, timeout_seconds)
            if native is None:
                return None
            connected = native.connection_status == BluetoothConnectionStatus.CONNECTED
            native.close()
            return connected
        except (OSError, TimeoutError):
            return None

    def _read_current_connection_state(
        self, device: BluetoothDevice, timeout_seconds: float
    ) -> bool | None:
        """Refresh an AEP's state, with the native Bluetooth status as fallback."""
        try:
            state = self._read_aep_connection_state(device, timeout_seconds)
        except (OSError, TimeoutError) as error:
            logger.debug(
                "AEP connection-state request failed for %s: %s",
                device.name,
                error,
            )
            state = None

        if state is not None:
            return state
        return self._read_winrt_connection_state(device, timeout_seconds)

    @classmethod
    def _read_aep_connection_state(
        cls, device: BluetoothDevice, timeout_seconds: float
    ) -> bool | None:
        """Read ``System.Devices.Aep.IsConnected`` from the device's AEP."""
        from winrt.windows.devices.enumeration import (
            DeviceInformation,
            DeviceInformationKind,
        )

        operation = (
            DeviceInformation.create_from_id_async_with_kind_and_additional_properties(
                device.identifier,
                list(_STATUS_PROPERTIES),
                DeviceInformationKind.ASSOCIATION_ENDPOINT,
            )
        )
        api_device = cls._wait_for_operation(operation, timeout_seconds)
        if api_device is None:
            return None
        properties = getattr(api_device, "properties", {}) or {}
        cls._log_status_properties(device.name, properties)
        return cls._state_value(properties.get(_CONNECTED_PROPERTY))

    @staticmethod
    def _close_native_handle(handle: tuple[Any, Any]) -> None:
        native, service_result = handle
        if service_result is not None:
            for service in service_result.services:
                service.close()
        native.close()
