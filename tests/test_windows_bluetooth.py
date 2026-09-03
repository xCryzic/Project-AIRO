"""Hardware-free tests for the Windows Bluetooth backend."""

import inspect
import logging
import sys
from types import SimpleNamespace

import pytest

import airo.core.assistant as assistant_module
from airo.bluetooth import BluetoothOperationResult
from airo.bluetooth.interface import AmbiguousBluetoothDeviceError
from airo.bluetooth.windows import BluetoothEnumerationTimeout, WindowsBluetooth
from airo.config import AiroConfig
from airo.core.assistant import Alpha


def api_device(
    identifier: str,
    name: str | None,
    connected: object = None,
    paired: object = True,
    present: object = None,
) -> SimpleNamespace:
    properties = {}
    if connected is not None:
        properties["System.Devices.Aep.IsConnected"] = connected
    if paired is not None:
        properties["System.Devices.Aep.IsPaired"] = paired
    if present is not None:
        properties["System.Devices.Aep.IsPresent"] = present
    return SimpleNamespace(id=identifier, name=name, properties=properties)


def enumerator_with(*devices: SimpleNamespace):
    def enumerate_devices():
        return devices

    return enumerate_devices


def test_converts_windows_api_results() -> None:
    bluetooth = WindowsBluetooth(
        enumerator_with(api_device("Bluetooth#Headphones", "Headphones", True))
    )

    devices = bluetooth.discover_devices()

    assert len(devices) == 1
    assert devices[0].name == "Headphones"
    assert devices[0].identifier == "Bluetooth#Headphones"
    assert devices[0].connected is True
    assert devices[0].paired is True


def test_handles_unnamed_device_safely() -> None:
    bluetooth = WindowsBluetooth(
        enumerator_with(api_device("BluetoothLE#1", "", paired=None))
    )

    device = bluetooth.discover_devices()[0]

    assert device.name == "(Unnamed Bluetooth device)"
    assert device.connected is None
    assert device.paired is None


def test_deduplicates_device_ids_case_insensitively() -> None:
    bluetooth = WindowsBluetooth(
        enumerator_with(
            api_device("BluetoothLE#ABC", "", paired=None),
            api_device("bluetoothle#abc", "Sensor", False),
        )
    )

    devices = bluetooth.discover_devices()

    assert len(devices) == 1
    assert devices[0].name == "Sensor"
    assert devices[0].connected is False


def test_discovery_sources_complete_and_combine_results() -> None:
    bluetooth = WindowsBluetooth(
        classic_enumerator=lambda timeout: [
            api_device("Bluetooth#1", "Classic Headset", False)
        ],
        ble_enumerator=lambda timeout: [
            api_device("BluetoothLE#1", "BLE Sensor", True)
        ],
        adapter_checker=lambda timeout: True,
    )

    devices = bluetooth.discover_devices()

    assert {device.name for device in devices} == {"Classic Headset", "BLE Sensor"}


def test_classic_results_survive_ble_failure(caplog) -> None:
    def failing_ble(timeout):
        raise OSError("BLE failed")

    bluetooth = WindowsBluetooth(
        classic_enumerator=lambda timeout: [
            api_device("Bluetooth#1", "Nirvana Ion ANC", False)
        ],
        ble_enumerator=failing_ble,
        adapter_checker=lambda timeout: True,
    )

    devices = bluetooth.discover_devices()

    assert [device.name for device in devices] == ["Nirvana Ion ANC"]
    assert "Low Energy Bluetooth enumeration failed" in caplog.text


def test_ble_results_survive_classic_failure(caplog) -> None:
    def failing_classic(timeout):
        raise OSError("classic failed")

    bluetooth = WindowsBluetooth(
        classic_enumerator=failing_classic,
        ble_enumerator=lambda timeout: [
            api_device("BluetoothLE#1", "Harmonics 222", False)
        ],
        adapter_checker=lambda timeout: True,
    )

    devices = bluetooth.discover_devices()

    assert [device.name for device in devices] == ["Harmonics 222"]
    assert "classic Bluetooth enumeration failed" in caplog.text


def test_both_sources_fail_cleanly(caplog) -> None:
    def failing_source(timeout):
        raise OSError("enumeration failed")

    bluetooth = WindowsBluetooth(
        classic_enumerator=failing_source,
        ble_enumerator=failing_source,
        adapter_checker=lambda timeout: True,
    )

    assert bluetooth.discover_devices() == []
    assert "Windows Bluetooth discovery failed" in caplog.text


def test_empty_successful_enumeration_is_not_an_error(caplog) -> None:
    caplog.set_level(logging.INFO)
    bluetooth = WindowsBluetooth(
        classic_enumerator=lambda timeout: [],
        ble_enumerator=lambda timeout: [],
        adapter_checker=lambda timeout: True,
    )

    assert bluetooth.discover_devices() == []
    assert "found 0 device(s)" in caplog.text
    assert "discovery failed" not in caplog.text


def test_timeout_is_distinct_from_adapter_unavailable(caplog) -> None:
    def timed_out_source(timeout):
        raise BluetoothEnumerationTimeout

    bluetooth = WindowsBluetooth(
        classic_enumerator=timed_out_source,
        ble_enumerator=lambda timeout: [],
        adapter_checker=lambda timeout: True,
        discovery_timeout_seconds=2,
    )

    bluetooth.discover_devices()

    assert "enumeration timed out after 2 seconds" in caplog.text
    assert "adapter unavailable" not in caplog.text


def test_adapter_unavailable_is_classified_separately(caplog) -> None:
    bluetooth = WindowsBluetooth(adapter_checker=lambda timeout: False)

    assert bluetooth.discover_devices() == []
    assert "Bluetooth adapter unavailable" in caplog.text


@pytest.mark.skipif(sys.platform != "win32", reason="WinRT is Windows-only")
def test_pending_winrt_operation_is_cancelled_at_timeout() -> None:
    from winrt.windows.foundation import AsyncStatus

    class PendingOperation:
        cancelled = False
        closed = False

        def wait(self, timeout):
            assert timeout == 0.1
            return AsyncStatus.STARTED

        def cancel(self):
            self.cancelled = True

        def close(self):
            self.closed = True

    operation = PendingOperation()

    with pytest.raises(TimeoutError):
        WindowsBluetooth._wait_for_operation(operation, 0.1)

    assert operation.cancelled is True
    assert operation.closed is True


@pytest.mark.skipif(sys.platform != "win32", reason="WinRT is Windows-only")
def test_completed_winrt_operation_returns_and_closes() -> None:
    from winrt.windows.foundation import AsyncStatus

    class CompletedOperation:
        closed = False

        def wait(self, timeout):
            return AsyncStatus.COMPLETED

        def get(self):
            return ["device"]

        def close(self):
            self.closed = True

    operation = CompletedOperation()

    assert WindowsBluetooth._wait_for_operation(operation, 1) == ["device"]
    assert operation.closed is True


def test_internal_and_avrcp_entries_are_filtered() -> None:
    bluetooth = WindowsBluetooth(
        enumerator_with(
            api_device("ROOT#1", "Microsoft Bluetooth Enumerator"),
            api_device("ROOT#2", "Microsoft Bluetooth LE Enumerator"),
            api_device("ROOT#3", "Bluetooth Device (RFCOMM Protocol TDI)"),
            api_device("Bluetooth#1", "Nirvana Ion ANC"),
            api_device("Bluetooth#2", "Nirvana Ion ANC Avrcp Transport"),
            api_device("Bluetooth#3", "Harmonics 222"),
        )
    )

    devices = bluetooth.discover_devices()

    assert [device.name for device in devices] == [
        "Nirvana Ion ANC",
        "Harmonics 222",
    ]


def test_exact_name_and_identifier_lookup() -> None:
    bluetooth = WindowsBluetooth(
        enumerator_with(api_device("Bluetooth#ABC", "Headphones", False))
    )

    assert bluetooth.get_device("headphones").identifier == "Bluetooth#ABC"
    assert bluetooth.get_device("bluetooth#abc").name == "Headphones"


def test_duplicate_exact_names_are_ambiguous() -> None:
    bluetooth = WindowsBluetooth(
        enumerator_with(
            api_device("Bluetooth#1", "Headphones", False),
            api_device("Bluetooth#2", "Headphones", False),
        )
    )

    with pytest.raises(AmbiguousBluetoothDeviceError) as error:
        bluetooth.get_device("HEADPHONES")

    assert "Bluetooth#1" in str(error.value)
    assert "Bluetooth#2" in str(error.value)


@pytest.mark.parametrize(
    ("connected", "expected"),
    [(True, True), (False, False), (None, None)],
)
def test_connection_state_preserves_three_states(connected, expected) -> None:
    bluetooth = WindowsBluetooth(
        enumerator_with(api_device("Bluetooth#1", "Device", connected))
    )

    assert bluetooth.connection_state("Device") is expected


@pytest.mark.parametrize(
    ("windows_value", "expected"),
    [(True, True), (False, False), (None, None), ("true", None), (1, None)],
)
def test_refreshed_connection_state_maps_only_windows_booleans(
    windows_value, expected
) -> None:
    bluetooth = WindowsBluetooth(
        enumerator_with(api_device("Bluetooth#1", "Device", None)),
        state_reader=lambda device, timeout: windows_value,
    )

    assert bluetooth.connection_state("Device") is expected


@pytest.mark.skipif(sys.platform != "win32", reason="WinRT is Windows-only")
@pytest.mark.parametrize(("value", "expected"), [(True, True), (False, False)])
def test_winrt_boxed_boolean_is_mapped(value, expected) -> None:
    from winrt._winrt import box_boolean

    bluetooth = WindowsBluetooth(
        enumerator_with(
            api_device("Bluetooth#1", "Device", box_boolean(value))
        )
    )

    assert bluetooth.discover_devices()[0].connected is expected


def test_paired_and_present_do_not_imply_connected() -> None:
    bluetooth = WindowsBluetooth(
        enumerator_with(
            api_device(
                "Bluetooth#1",
                "Headset",
                connected=False,
                paired=True,
                present=True,
            )
        )
    )

    device = bluetooth.discover_devices()[0]

    assert device.paired is True
    assert bluetooth.connection_state(device.identifier) is False


def test_status_property_request_failure_does_not_crash_discovery(caplog) -> None:
    def failing_status_reader(device, timeout):
        raise OSError("property request failed")

    bluetooth = WindowsBluetooth(
        enumerator_with(api_device("Bluetooth#1", "Headset", None)),
        state_reader=failing_status_reader,
    )

    assert [device.name for device in bluetooth.discover_devices()] == ["Headset"]
    assert bluetooth.connection_state("Headset") is None
    assert "status request for Headset failed" in caplog.text


def test_alpha_status_uses_refreshed_windows_state() -> None:
    bluetooth = WindowsBluetooth(
        enumerator_with(api_device("Bluetooth#1", "Headset", None)),
        state_reader=lambda device, timeout: True,
    )
    alpha = Alpha(AiroConfig(), bluetooth)

    result = alpha.bluetooth_device_status("Headset")

    assert result.success is True
    assert result.message == "Connected"
    assert result.device is not None
    assert result.device.connected is True


def test_successful_connection_delegates_to_api_boundary() -> None:
    calls = []

    def connect(device, timeout):
        calls.append((device.identifier, timeout))
        return BluetoothOperationResult(True, "Connected.", device)

    bluetooth = WindowsBluetooth(
        enumerator_with(api_device("BluetoothLE#1", "Sensor", False)),
        connector=connect,
        timeout_seconds=3,
    )

    result = bluetooth.connect("Sensor")

    assert result.success is True
    assert calls == [("BluetoothLE#1", 3)]


def test_failed_connection_preserves_reason() -> None:
    def connect(device, timeout):
        return BluetoothOperationResult(False, "Radio unavailable.", device)

    bluetooth = WindowsBluetooth(
        enumerator_with(api_device("BluetoothLE#1", "Sensor", False)),
        connector=connect,
    )

    result = bluetooth.connect("Sensor")

    assert result.success is False
    assert result.message == "Radio unavailable."


def test_already_connected_does_not_call_connector() -> None:
    def unexpected_connect(device, timeout):
        raise AssertionError("connector should not be called")

    bluetooth = WindowsBluetooth(
        enumerator_with(api_device("BluetoothLE#1", "Sensor", True)),
        connector=unexpected_connect,
    )

    result = bluetooth.connect("Sensor")

    assert result.success is True
    assert "already connected" in result.message


def test_connection_timeout_is_reported() -> None:
    def timed_out_connect(device, timeout):
        raise TimeoutError

    bluetooth = WindowsBluetooth(
        enumerator_with(api_device("BluetoothLE#1", "Sensor", False)),
        connector=timed_out_connect,
    )

    result = bluetooth.connect("Sensor")

    assert result.success is False
    assert "timed out" in result.message


def test_successful_disconnect_delegates_to_api_boundary() -> None:
    calls = []

    def disconnect(device, timeout):
        calls.append(device.identifier)
        return BluetoothOperationResult(True, "Disconnected.", device)

    bluetooth = WindowsBluetooth(
        enumerator_with(api_device("Bluetooth#1", "Speaker", True)),
        disconnector=disconnect,
    )

    result = bluetooth.disconnect("Speaker")

    assert result.success is True
    assert calls == ["Bluetooth#1"]


def test_failed_disconnect_preserves_reason() -> None:
    def disconnect(device, timeout):
        return BluetoothOperationResult(False, "Profile is OS-managed.", device)

    bluetooth = WindowsBluetooth(
        enumerator_with(api_device("Bluetooth#1", "Speaker", True)),
        disconnector=disconnect,
    )

    result = bluetooth.disconnect("Speaker")

    assert result.success is False
    assert "OS-managed" in result.message


def test_already_disconnected_does_not_call_disconnector() -> None:
    def unexpected_disconnect(device, timeout):
        raise AssertionError("disconnector should not be called")

    bluetooth = WindowsBluetooth(
        enumerator_with(api_device("Bluetooth#1", "Speaker", False)),
        disconnector=unexpected_disconnect,
    )

    result = bluetooth.disconnect("Speaker")

    assert result.success is True
    assert "already disconnected" in result.message


def test_unpaired_device_is_not_connected() -> None:
    bluetooth = WindowsBluetooth(
        enumerator_with(api_device("Bluetooth#1", "Speaker", False, False))
    )

    result = bluetooth.connect("Speaker")

    assert result.success is False
    assert "not paired" in result.message


def test_discovery_failure_does_not_crash_alpha(caplog) -> None:
    def failing_enumerator():
        raise OSError("Windows API unavailable")

    alpha = Alpha(AiroConfig(), WindowsBluetooth(failing_enumerator))

    assert alpha.discover_bluetooth_devices() == []
    assert "Windows Bluetooth discovery failed" in caplog.text


def test_status_reports_windows_enumeration_failure() -> None:
    def failing_enumerator():
        raise OSError("query aborted")

    alpha = Alpha(AiroConfig(), WindowsBluetooth(failing_enumerator))

    result = alpha.bluetooth_device_status("Headphones")

    assert result.success is False
    assert "Bluetooth enumeration failed" in result.message
    assert "adapter unavailable" not in result.message.casefold()


def test_windows_specific_code_remains_outside_alpha() -> None:
    source = inspect.getsource(assistant_module)

    assert "winrt" not in source.casefold()
    assert "WindowsBluetooth" not in source
