from __future__ import annotations

import ctypes
import datetime
import os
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
