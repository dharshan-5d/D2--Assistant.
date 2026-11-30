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

Live microphone capture, Piper synthesis, Windows tray integration, and packaged `.exe` distribution are not included yet. The P9 packaging step is intentionally deferred until a packager is selected and verified on the target Windows machine.
