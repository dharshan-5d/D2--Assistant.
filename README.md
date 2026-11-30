# D2

D2 is a Windows-only private desktop assistant. Typed commands are supported now; voice input remains optional and offline.

## Run

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
\.venv\Scripts\python.exe src\d2\app.py
```

## Test

```powershell
.\.venv\Scripts\python.exe -m pytest tests/ -v
```

The test suite verifies the Permission Gate, blocklist, audit redaction, offline policy, Level 2 confirmation, lockdown, voice settings, status tools, setup flow, and UI JavaScript syntax.

## Safety notes

- Offline is the default policy for new installs; web search and cloud brain calls are refused while offline.
- AI output is accepted only as a validated registered tool call.
- Level 2 actions require an on-screen approval and the emergency STOP action clears pending confirmations.
- D2 refuses to operate as Administrator.
- Never put API keys in source files or logs. Keys are stored through Windows Credential Manager when available.

## Current limitations

Live microphone capture and Piper synthesis are not included yet. The native tray controller and reproducible PyInstaller build script are present, but the packaged build still requires smoke-testing on the target Windows machine.

## Build a Windows package

PyInstaller is pinned in `requirements.txt`. After installing dependencies, run:

```powershell
.\scripts\build.ps1
```

The output is a one-directory build at `dist\D2\D2.exe`. Run it as a standard user; do not use Administrator mode.
