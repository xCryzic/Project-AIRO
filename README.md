# Project AIRO

**AIRO** stands for **Adaptive Intelligence & Responsive Operations**. It is a
modular personal AI assistant intended to grow one carefully isolated capability
at a time. The assistant and central orchestrator is named **Alpha**.

## V0 scope

This repository currently provides:

- lightweight environment-based configuration;
- central standard-library logging;
- the `Alpha` orchestration object;
- a platform-independent Bluetooth contract and device model;
- Windows discovery of known and currently visible classic and Bluetooth Low
  Energy devices;
- deterministic lookup by exact name or stable Windows identifier;
- three-state connection status; and
- verified connection attempts for WinRT-supported BLE/GATT and classic RFCOMM
  transports;
- module and installed command entry points; and
- hardware-free unit tests.

Pairing and unpairing are not implemented. V0 also does not include aliases,
natural-language processing, voice systems, LLMs, a GUI, or other future
capabilities.

## Architecture

The project uses a `src` layout. `airo.core` contains Alpha's orchestration,
while `airo.bluetooth` contains the platform-independent interface and model
plus an isolated Windows backend. Startup injects that backend on Windows,
keeping platform details out of the core.

```text
src/airo/
|-- __main__.py          # Application startup and small CLI
|-- config.py            # Standard-library configuration
|-- logging_config.py    # Central logging setup
|-- core/assistant.py    # Alpha orchestration
`-- bluetooth/           # Contract, model, and Windows Bluetooth backend
tests/                   # Hardware-free pytest suite
```

Configuration can be overridden with `AIRO_ASSISTANT_NAME` and
`AIRO_LOG_LEVEL` environment variables.

## Windows setup

Python 3.12 or newer is required. From PowerShell in the repository root:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

If PowerShell blocks activation, either adjust the execution policy for your
user or invoke `.venv\Scripts\python.exe` directly.

## Run Alpha

After editable installation, either entry point starts Alpha and logs startup:

```powershell
python -m airo
alpha
```

To list devices exposed by Windows:

```powershell
alpha bluetooth list
```

Query or control a device by its exact displayed name or stable ID:

```powershell
alpha bluetooth status "WH-1000XM5"
alpha connect "WH-1000XM5"
alpha disconnect "WH-1000XM5"
```

The Windows backend directly uses `Windows.Devices.Enumeration` through its
Windows-only PyWinRT projection. Small Foundation, Bluetooth, GATT, and RFCOMM
namespace projections supply the types used by that API. The backend queries
paired classic Bluetooth and Bluetooth LE devices and reports the stable
Windows device ID.

Discovery uses finite paired-device snapshots. The adapter check, classic
query, and BLE query each have a five-second timeout; a failed source is logged
without discarding devices returned by another source. Internal enumerators,
RFCOMM helpers, and AVRCP transport endpoints are hidden from the user list.

Windows does not provide a public generic connect/disconnect method for every
Bluetooth profile. AIRO can trigger and verify supported BLE/GATT connections
and classic RFCOMM service connections. Many audio profiles, including A2DP
earphones, remain managed by Windows; AIRO reports that limitation if Windows
does not confirm the requested state. Disconnect releases AIRO's WinRT handles
and succeeds only when Windows subsequently reports disconnected. Because this
CLI is a one-shot process, an app-owned BLE/RFCOMM link may not persist after
the command exits unless another Windows client or profile holds it. There is
no interactive shell.

## Run tests

```powershell
python -m pytest
```

The test suite uses in-memory API results and a fake `BluetoothInterface`; it
does not need Bluetooth hardware.

## Development philosophy

AIRO favors straightforward typed Python, meaningful module boundaries, minimal
dependencies, and capabilities added only when they are needed. The core should
coordinate capability interfaces without containing platform-specific logic.

## Roadmap

Future capabilities will be designed and added individually. This repository
deliberately includes no placeholder subsystems for them.
