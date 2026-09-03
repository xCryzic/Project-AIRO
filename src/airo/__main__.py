"""Application entry point for ``python -m airo``."""

import argparse
from collections.abc import Callable, Sequence
import logging
import sys

from airo.bluetooth.interface import BluetoothInterface
from airo.bluetooth.models import BluetoothDevice, BluetoothOperationResult
from airo.config import AiroConfig
from airo.core.assistant import Alpha
from airo.logging_config import configure_logging


logger = logging.getLogger(__name__)

BluetoothFactory = Callable[[], BluetoothInterface | None]


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="alpha")
    commands = parser.add_subparsers(dest="command")
    bluetooth = commands.add_parser("bluetooth", help="Bluetooth operations")
    bluetooth_commands = bluetooth.add_subparsers(dest="bluetooth_command")
    bluetooth_commands.add_parser("list", help="List Bluetooth devices")
    status = bluetooth_commands.add_parser(
        "status", help="Show a Bluetooth device's connection state"
    )
    status.add_argument("device", help="Exact device name or stable identifier")
    connect = commands.add_parser("connect", help="Connect a Bluetooth device")
    connect.add_argument("device", help="Exact device name or stable identifier")
    disconnect = commands.add_parser(
        "disconnect", help="Disconnect a Bluetooth device"
    )
    disconnect.add_argument("device", help="Exact device name or stable identifier")
    return parser.parse_args(argv)


def _create_platform_bluetooth() -> BluetoothInterface | None:
    if sys.platform != "win32":
        logger.info("Bluetooth discovery is unsupported on %s", sys.platform)
        return None

    try:
        from airo.bluetooth.windows import WindowsBluetooth
    except ImportError as error:
        logger.warning("Windows Bluetooth support is unavailable: %s", error)
        return None
    return WindowsBluetooth()


def _print_devices(devices: list[BluetoothDevice]) -> None:
    print("Bluetooth devices:")
    if not devices:
        print("\nNo Bluetooth devices found.")
        return

    for device in devices:
        state = {True: "Connected", False: "Disconnected", None: "Unknown"}[
            device.connected
        ]
        print(f"\n{device.name}")
        print(f"  ID: {device.identifier}")
        print(f"  Status: {state}")


def _print_operation_result(result: BluetoothOperationResult) -> None:
    if result.success:
        print(result.message)
    else:
        print("Operation failed.")
        print(f"Reason: {result.message}")


def main(
    argv: Sequence[str] | None = None,
    *,
    bluetooth_factory: BluetoothFactory | None = None,
) -> int:
    """Configure Alpha, start it, and process an optional small command."""
    args = _parse_args(argv)
    config = AiroConfig.from_environment()
    configure_logging(config.log_level)

    factory = bluetooth_factory or _create_platform_bluetooth
    alpha = Alpha(config=config, bluetooth=factory())
    alpha.start()

    if args.command == "bluetooth":
        if args.bluetooth_command == "list":
            _print_devices(alpha.discover_bluetooth_devices())
        elif args.bluetooth_command == "status":
            result = alpha.bluetooth_device_status(args.device)
            if result.success and result.device is not None:
                print(f"{result.device.name}: {result.message}")
            else:
                _print_operation_result(result)
            return 0 if result.success else 1
        else:
            raise SystemExit("alpha bluetooth requires a command")
    elif args.command == "connect":
        print(f"Connecting to {args.device}...")
        result = alpha.connect_bluetooth_device_detailed(args.device)
        _print_operation_result(result)
        return 0 if result.success else 1
    elif args.command == "disconnect":
        print(f"Disconnecting from {args.device}...")
        result = alpha.disconnect_bluetooth_device_detailed(args.device)
        _print_operation_result(result)
        return 0 if result.success else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
