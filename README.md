# GRL V-DPWR Hardware Test Automation Suite

A pythonnet-based hardware control and sequence automation framework for **GRL V-DPWR EPR** hardware test units using the official API libraries in `C:\GRL\GRL-V-DPWR-EPR\API\Libraries`.

---

## 📌 Architecture & Features

This repository provides **Command Line Interface (CLI)**, **Desktop GUI**, and **Streamlit Web UI** options to interact with GRL V-DPWR hardware units.

```
                  ┌────────────────────────────────────────────────┐
                  │    C:\GRL\GRL-V-DPWR-EPR\API\Libraries        │
                  │ (GRLSharedModule, GrlPdLib, GrlC2ApiLib, etc.) │
                  └───────────────────────┬────────────────────────┘
                                          │
                           ┌──────────────┴──────────────┐
                           │ backend/controller_backend.py│
                           │ (Canonical Hardware Backend) │
                           └──────────┬───────────┬───────┘
                                      │           │
                     ┌────────────────┴─────┐  ┌──┴────────────────────┐
                     │   backend/cli_app.py │  │   backend/gui_app.py  │
                     │  (CLI & Sequences)   │  │   (Desktop GUI)       │
                     └──────────────────────┘  └───────────────────────┘
                                      │
                              ┌───────┴────────────────┐
                              │ backend/streamlit_app.py│
                              │  (Web UI / Test Suite) │
                              └────────────────────────┘
```

### Core Components

1. **`backend/controller_backend.py`**
   - Canonical hardware backend for GRL EPR API (`GRLSharedModule.dll`, `GrlPdLib.dll`, `GrlUsbPdControllerLibC2.dll`, `GrlC2ApiLib.dll`, `TestCaseHelper.dll`).
   - Primary API / DLL location: `C:\GRL\GRL-V-DPWR-EPR\API\Libraries`.
   - Handles automatic translation of Python types to .NET types (`ControllerPort.ONE`, `ControllerMode`, `CableSelectionType`).
   - Supported operations: `initialize()`, `disconnect()`, `attach()`, `detach()`, `set_cable_type()`, `set_controller_mode()`, `get_vbus_data()`, `set_vbus_current()`, `get_dut_capabilities()`, `generate_test_report()`.

2. **`backend/cli_app.py`**
   - Command Line Interface for direct hardware manipulation, interactive REPL shell, and scriptable JSON sequence execution.

3. **`backend/gui_app.py`**
   - Desktop Tkinter GUI application.

4. **`backend/streamlit_app.py`**
   - Modern Streamlit Web Application for manual hardware quick actions, interactive VBUS current load control, automated sequence runner with progress bar, and real-time execution log console.

5. **`sample_sequence.json`**
   - Pre-configured 12-step verification sequence (Connect -> Attach -> Read Caps -> Apply VBUS Load -> Detach -> Disconnect).

---

## ⚙️ Prerequisites

- **Operating System**: Windows
- **Python Runtime**: **32-bit Python 3.7+** (Required because `VseriesControllerLibrary_V1.dll` is compiled for 32-bit/x86 architecture).
  - Environment Path: `C:\Users\GRL\AppData\Local\Programs\Python\Python37-32\python.exe`
- **Dependencies**: `pythonnet` (`clr`), `streamlit`

---

## 🚀 Quick Start & Usage

> ⚠️ **Important**: Always execute commands using the 32-bit Python interpreter.

### 1. Interactive CLI Shell

Start an interactive REPL shell to run hardware commands step-by-step:

```powershell
C:\Users\GRL\AppData\Local\Programs\Python\Python37-32\python.exe -m backend.cli_app interactive
```

**Available Shell Commands:**
- `connect [IP]` — Connect to controller (Default: `192.168.101.107`)
- `attach [port]` — Soft attach port (0 or 1)
- `detach [port]` — Soft detach port
- `vbus [port]` — Read VBUS voltage and current
- `set-load <amps> [port]` — Apply VBUS load current in Amps
- `caps [port]` — Read DUT Capabilities
- `contract [port]` — Check PD contract negotiation status
- `loopback-start [port]` — Start loopback mode
- `loopback-stop [port]` — Stop loopback mode
- `run-seq <json_file>` — Run automated JSON sequence
- `disconnect` — Disconnect controller

---

### 2. Run Automated Sequence via CLI

Run a multi-step test sequence from a JSON configuration file:

```powershell
C:\Users\GRL\AppData\Local\Programs\Python\Python37-32\python.exe -m backend.cli_app run-sequence sample_sequence.json
```

---

### 3. Launch Streamlit Web Application (UI)

To start the modern Streamlit web UI:

```powershell
C:\Users\GRL\AppData\Local\Programs\Python\Python37-32\python.exe -m streamlit run backend/streamlit_app.py
```

**Streamlit Web UI Features:**
- **Sidebar Connection Panel**: Input target IP and connect/disconnect with visual status indicator.
- **Manual Control Tab**: Soft Attach, Detach, Read System Info, Query DUT Caps, Read VBUS Telemetry.
- **VBUS Load Control**: Numerical slider current entry field with one-click **Apply Load** and **Stop Load**.
- **Automated Sequence Runner**: Upload or load JSON sequences, view steps in a structured table, track execution with a progress bar, and monitor real-time output in the log console.
- **Sequence Runner**: Load any JSON sequence, view steps in a structured table, track execution with a progress bar, and monitor real-time output in the log console.

---

## 📝 Creating Custom JSON Test Sequences

You can create custom sequence files by defining steps in JSON format:

```json
{
  "name": "Custom Hardware Test",
  "description": "Applies 2.0A load on VBUS for 5 seconds",
  "target_ip": "192.168.101.107",
  "steps": [
    { "step": 1, "action": "initialize", "params": { "ip": "192.168.101.107" }, "description": "Initialize unit" },
    { "step": 2, "action": "attach", "params": { "port": 0 }, "description": "Attach port 0" },
    { "step": 3, "action": "set_vbus_current", "params": { "current_amps": 2.0, "port": 0, "eload_on": 1 }, "description": "Apply 2A load" },
    { "step": 4, "action": "delay", "params": { "seconds": 5 }, "description": "Hold load" },
    { "step": 5, "action": "set_vbus_current", "params": { "current_amps": 0.0, "port": 0, "eload_on": 0 }, "description": "Turn off load" },
    { "step": 6, "action": "detach", "params": { "port": 0 }, "description": "Detach port 0" },
    { "step": 7, "action": "disconnect", "params": {}, "description": "Disconnect" }
  ]
}
```

---

## 📁 Repository Structure

```
VDPWR_EPR_Automation/
├── backend/                  # Canonical hardware backend & applications
│   ├── __init__.py
│   ├── controller_backend.py # Canonical Hardware Controller Backend
│   ├── cli_app.py            # CLI tool, JSON sequence runner & Sink test runner
│   ├── gui_app.py            # Desktop Tkinter GUI application
│   └── streamlit_app.py      # Modern Streamlit Web Application & Sink Test Suite Runner
├── sample_sequence.json      # Example automated JSON sequence
├── README.md                 # Project Documentation
└── test_cases/               # Modular Test Suite Directory
    └── snk/                  # Sink Operations Test Suite (TID 1 to TID 12)
        ├── base_test.py      # Base test case class
        ├── runner.py         # Registry & test discovery manager
        └── tid_*.py          # Individual Sink test case modules (TID 1 to TID 12)
```
