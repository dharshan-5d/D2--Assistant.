from __future__ import annotations

import ctypes
import datetime
import os
import shutil
import socket
import subprocess
import urllib.parse
import webbrowser
from pathlib import Path
from typing import Any

from d2.config import DATA_DIR

APP_MAP = {
    "chrome": "chrome.exe",
    "google chrome": "chrome.exe",
    "calc": "calc.exe",
    "calculator": "calc.exe",
    "notepad": "notepad.exe",
    "edge": "msedge.exe",
    "microsoft edge": "msedge.exe",
    "explorer": "explorer.exe",
    "file explorer": "explorer.exe",
    "paint": "mspaint.exe",
    "cmd": "cmd.exe",
    "command prompt": "cmd.exe",
}

VK_VOLUME_MUTE = 0xAD
VK_VOLUME_DOWN = 0xAE
VK_VOLUME_UP = 0xAF


def handle_date_and_time(type: str = "all") -> dict[str, Any]:
    now = datetime.datetime.now()
    time_str = now.strftime("%I:%M %p")
    date_str = now.strftime("%A, %B %d, %Y")

    if type == "time":
        msg = f"The time is {time_str}, sir."
    elif type == "date":
        msg = f"Today is {date_str}, sir."
    else:
        msg = f"It is {time_str} on {date_str}, sir."

    return {
        "status": "success",
        "time": time_str,
        "date": date_str,
        "message": msg,
    }


def handle_system_status(kind: str) -> dict[str, Any]:
    """Returns local status without contacting the network."""
    if kind == "ram":
        class MemoryStatus(ctypes.Structure):
            _fields_ = [("length", ctypes.c_ulong), ("memory_load", ctypes.c_ulong),
                        ("total_phys", ctypes.c_ulonglong), ("avail_phys", ctypes.c_ulonglong),
                        ("total_page", ctypes.c_ulonglong), ("avail_page", ctypes.c_ulonglong),
                        ("total_virtual", ctypes.c_ulonglong), ("avail_virtual", ctypes.c_ulonglong),
                        ("avail_extended", ctypes.c_ulonglong)]
        status = MemoryStatus()
        status.length = ctypes.sizeof(MemoryStatus)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return {"status": "success", "memory_load_percent": status.memory_load,
                    "total_bytes": status.total_phys, "available_bytes": status.avail_phys}
        return {"status": "failed", "message": "Windows memory status unavailable."}
    if kind == "disk":
        usage = shutil.disk_usage(Path.home().anchor or "C:\\")
        return {"status": "success", "path": Path.home().anchor or "C:\\",
                "total_bytes": usage.total, "free_bytes": usage.free, "used_bytes": usage.used}
    if kind == "cpu":
        return {"status": "success", "logical_processors": os.cpu_count() or 1}
    if kind == "network":
        try:
            socket.gethostbyname("localhost")
            return {"status": "success", "hostname": socket.gethostname(), "local": True}
        except OSError:
            return {"status": "success", "hostname": socket.gethostname(), "local": False}
    return {"status": "failed", "message": f"Unknown status kind: {kind}"}


def handle_battery() -> dict[str, Any]:
    class PowerStatus(ctypes.Structure):
        _fields_ = [("ac_line_status", ctypes.c_ubyte), ("battery_flag", ctypes.c_ubyte),
                    ("battery_percent", ctypes.c_ubyte), ("reserved", ctypes.c_ubyte),
                    ("battery_life_seconds", ctypes.c_ulong), ("battery_full_seconds", ctypes.c_ulong)]

    status = PowerStatus()
    if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status)):
        return {"status": "success", "on_ac_power": status.ac_line_status == 1,
                "battery_percent": None if status.battery_percent == 255 else status.battery_percent,
                "battery_flag": status.battery_flag}
    return {"status": "failed", "message": "Windows power status unavailable."}


def handle_lock_screen() -> dict[str, Any]:
    try:
        ok = bool(ctypes.windll.user32.LockWorkStation())
        return {"status": "success" if ok else "failed", "message": "Workstation locked." if ok else "Windows refused the lock request."}
    except Exception as e:
        return {"status": "failed", "error": str(e)}


def handle_list_running() -> dict[str, Any]:
    try:
        result = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True, check=True, timeout=5)
        return {"status": "success", "processes": result.stdout.splitlines()}
    except Exception as e:
        return {"status": "failed", "error": str(e)}


def handle_open_settings(page: str = "home") -> dict[str, Any]:
    pages = {"home", "display", "sound", "network", "bluetooth", "wifi", "apps", "privacy", "windowsupdate"}
    if page not in pages:
        return {"status": "failed", "message": f"Unsupported Settings page: {page}"}
    uri = f"ms-settings:{page}"
    try:
        os.startfile(uri)
        return {"status": "success", "uri": uri, "message": f"Opening Windows Settings: {page}."}
    except Exception as e:
        return {"status": "failed", "uri": uri, "error": str(e)}


def handle_open_app(app_name: str) -> dict[str, Any]:
    clean = app_name.strip().lower()
    target = APP_MAP.get(clean, app_name)

    try:
        # Non-elevated launch
        subprocess.Popen(target, shell=True)
        return {
            "status": "success",
            "app_name": app_name,
            "target": target,
            "message": f"Opening {app_name}, sir.",
        }
    except Exception as e:
        return {
            "status": "failed",
            "app_name": app_name,
            "error": str(e),
            "message": f"Could not launch {app_name}: {e}",
        }


def handle_volume(action: str, level: int | None = None, step: int = 5) -> dict[str, Any]:
    act = action.strip().lower()
    user32 = ctypes.windll.user32

    if act in ("mute", "unmute"):
        # Toggle mute key
        user32.keybd_event(VK_VOLUME_MUTE, 0, 0, 0)
        user32.keybd_event(VK_VOLUME_MUTE, 0, 2, 0)
        msg = f"Volume {act}d, sir."
    elif act == "up":
        clicks = max(1, step // 2)
        for _ in range(clicks):
            user32.keybd_event(VK_VOLUME_UP, 0, 0, 0)
            user32.keybd_event(VK_VOLUME_UP, 0, 2, 0)
        msg = f"Turned volume up, sir."
    elif act == "down":
        clicks = max(1, step // 2)
        for _ in range(clicks):
            user32.keybd_event(VK_VOLUME_DOWN, 0, 0, 0)
            user32.keybd_event(VK_VOLUME_DOWN, 0, 2, 0)
        msg = f"Turned volume down, sir."
    elif act == "set" and level is not None:
        # Step all the way down, then up to level
        for _ in range(50):
            user32.keybd_event(VK_VOLUME_DOWN, 0, 0, 0)
            user32.keybd_event(VK_VOLUME_DOWN, 0, 2, 0)
        up_clicks = max(0, min(50, level // 2))
        for _ in range(up_clicks):
            user32.keybd_event(VK_VOLUME_UP, 0, 0, 0)
            user32.keybd_event(VK_VOLUME_UP, 0, 2, 0)
        msg = f"Volume set to approximately {level}%, sir."
    else:
        msg = f"Volume adjusted, sir."

    return {
        "status": "success",
        "action": act,
        "message": msg,
    }


def handle_screenshot(target_folder: str | None = None) -> dict[str, Any]:
    shots_dir = Path(target_folder) if target_folder else DATA_DIR / "screenshots"
    shots_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    out_file = shots_dir / f"screenshot_{timestamp}.png"

    ps_cmd = (
        f"Add-Type -AssemblyName System.Windows.Forms,System.Drawing; "
        f"$b = New-Object Drawing.Bitmap([Windows.Forms.Screen]::PrimaryScreen.Bounds.Width, [Windows.Forms.Screen]::PrimaryScreen.Bounds.Height); "
        f"$g = [Drawing.Graphics]::FromImage($b); "
        f"$g.CopyFromScreen(0,0,0,0, $b.Size); "
        f"$b.Save('{str(out_file).replace('\\', '\\\\')}'); "
        f"$g.Dispose(); $b.Dispose();"
    )

    try:
        subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], check=True, timeout=10)
        return {
            "status": "success",
            "path": str(out_file),
            "filename": out_file.name,
            "message": f"Screenshot saved to {out_file.name}, sir.",
        }
    except Exception as e:
        return {
            "status": "failed",
            "error": str(e),
            "message": f"Could not capture screenshot: {e}",
        }


def handle_web_search(query: str) -> dict[str, Any]:
    encoded = urllib.parse.quote_plus(query)
    url = f"https://www.google.com/search?q={encoded}"
    try:
        webbrowser.open(url)
        return {
            "status": "success",
            "query": query,
            "url": url,
            "message": f"Searching for '{query}', sir.",
        }
    except Exception as e:
        return {
            "status": "failed",
            "query": query,
            "error": str(e),
            "message": f"Failed to open browser: {e}",
        }


def _run_power_command(command: list[str], message: str) -> dict[str, Any]:
    """Runs a built-in Windows session command without elevation or a shell."""
    try:
        subprocess.run(command, check=True, timeout=5, shell=False)
        return {"status": "success", "command": command[0], "message": message}
    except Exception as e:
        return {"status": "failed", "command": command[0], "error": str(e), "message": str(e)}


def handle_sleep() -> dict[str, Any]:
    return _run_power_command(
        ["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"],
        "Putting the PC to sleep, sir.",
    )


def handle_shutdown() -> dict[str, Any]:
    return _run_power_command(["shutdown.exe", "/s", "/t", "0"], "Shutting down the PC, sir.")


def handle_restart() -> dict[str, Any]:
    return _run_power_command(["shutdown.exe", "/r", "/t", "0"], "Restarting the PC, sir.")


def handle_sign_out() -> dict[str, Any]:
    return _run_power_command(["shutdown.exe", "/l"], "Signing out, sir.")
