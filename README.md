# Project AIRO

**AIRO** stands for **Adaptive Intelligence & Responsive Operations**. It is a
modular personal AI assistant intended to grow one carefully isolated capability
at a time. The assistant and central orchestrator is named **Alpha**.

## V0 scope

This repository currently provides only the software foundation:

- lightweight environment-based configuration;
- central standard-library logging;
- the `Alpha` orchestration object;
- a platform-independent Bluetooth contract and device model;
- module and installed command entry points; and
- hardware-free unit tests.

Real Bluetooth functionality has **not** been implemented. V0 does not interact
with Windows Bluetooth, Bluetooth hardware, voice systems, LLMs, a GUI, or other
future capabilities.

## Architecture

The project uses a `src` layout. `airo.core` contains Alpha's orchestration,
while `airo.bluetooth` contains only the platform-independent interface and
model. A future Windows Bluetooth backend can implement `BluetoothInterface`
and be injected into Alpha, keeping platform details out of the core.

```text
src/airo/
├── __main__.py          # Application startup
├── config.py            # Standard-library configuration
├── logging_config.py    # Central logging setup
├── core/assistant.py    # Alpha orchestration
└── bluetooth/           # Bluetooth contract and model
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

There is intentionally no interactive CLI in V0.

## Run tests

```powershell
python -m pytest
```

The test suite uses an in-memory fake implementation of `BluetoothInterface`;
it does not need Bluetooth hardware.

## Development philosophy

AIRO favors straightforward typed Python, meaningful module boundaries, minimal
dependencies, and capabilities added only when they are needed. The core should
coordinate capability interfaces without containing platform-specific logic.

## Roadmap

The next Bluetooth step may add a separately testable Windows implementation of
the existing interface. Other capabilities will be designed and added
individually; V0 deliberately includes no placeholder subsystems for them.
