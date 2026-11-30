from __future__ import annotations

import os
import shutil
import subprocess
import threading
from pathlib import Path
from typing import Any

from d2.config import DATA_DIR, config

VOICES_DIR = DATA_DIR / "voices"
VOICES_DIR.mkdir(parents=True, exist_ok=True)


class VoiceEngine:
    """Windows Text-To-Speech engine supporting SAPI5 voices and importable Piper models."""

    def __init__(self, voices_dir: Path | None = None):
        self.voices_dir = voices_dir or VOICES_DIR
        self.voices_dir.mkdir(parents=True, exist_ok=True)

    def get_selected_voice(self) -> str:
        return str(config.get("voice_name", "Microsoft David Desktop"))

    def get_voice_speed(self) -> float:
        return float(config.get("voice_speed", 1.0))

    def get_voice_volume(self) -> int:
        return int(config.get("voice_volume", 90))

    def get_voice_pitch(self) -> float:
        return float(config.get("voice_pitch", 1.0))

    def list_installed_windows_voices(self) -> list[dict[str, str]]:
        """Queries installed Windows desktop TTS voices."""
        voices = [
            {"name": "Microsoft David Desktop", "culture": "en-US", "gender": "Male"},
            {"name": "Microsoft Zira Desktop", "culture": "en-US", "gender": "Female"},
        ]

        # Try PowerShell query for additional installed SAPI tokens
        ps_cmd = (
            "$v = New-Object -ComObject SAPI.SpVoice; "
            "$v.GetVoices() | ForEach-Object { "
            "Write-Output ($_.GetDescription() + '|' + $_.Id) "
            "}"
        )
        try:
            res = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_cmd],
                capture_output=True,
                text=True,
                timeout=4,
            )
            if res.returncode == 0 and res.stdout.strip():
                detected = []
                for line in res.stdout.strip().splitlines():
                    parts = line.strip().split("|")
                    if parts and parts[0]:
                        name = parts[0].strip()
                        gender = "Female" if "zira" in name.lower() or "eva" in name.lower() else "Male"
                        detected.append({"name": name, "culture": "en-US", "gender": gender})
                if detected:
                    return detected
        except Exception:
            pass

        return voices

    def list_custom_piper_voices(self) -> list[dict[str, Any]]:
        """Lists imported Piper voice models (.onnx + .json)."""
        custom_voices = []
        for onnx_file in self.voices_dir.glob("*.onnx"):
            json_file = onnx_file.with_suffix(".json")
            custom_voices.append(
                {
                    "name": onnx_file.stem,
                    "onnx_path": str(onnx_file),
                    "json_path": str(json_file) if json_file.exists() else None,
                    "has_config": json_file.exists(),
                }
            )
        return custom_voices

    def import_piper_voice(self, onnx_source: str, json_source: str | None = None) -> bool:
        """Imports an ONNX voice model file and optional config JSON into voices directory."""
        onnx_p = Path(onnx_source)
        if not onnx_p.exists() or onnx_p.suffix.lower() != ".onnx":
            return False

        dest_onnx = self.voices_dir / onnx_p.name
        # A file picker may select a model that is already in the destination
        # directory.  Copying a file onto itself fails on Windows (WinError 32).
        if onnx_p.resolve() != dest_onnx.resolve():
            shutil.copy2(onnx_p, dest_onnx)

        if json_source:
            json_p = Path(json_source)
            if json_p.exists():
                dest_json = self.voices_dir / f"{onnx_p.stem}.json"
                if json_p.resolve() != dest_json.resolve():
                    shutil.copy2(json_p, dest_json)

        return True

    def delete_custom_voice(self, voice_name: str) -> bool:
        """Removes a custom imported voice model."""
        deleted = False
        onnx_file = self.voices_dir / f"{voice_name}.onnx"
        json_file = self.voices_dir / f"{voice_name}.json"
        if onnx_file.exists():
            onnx_file.unlink()
            deleted = True
        if json_file.exists():
            json_file.unlink()
            deleted = True
        return deleted

    def speak(
        self,
        text: str,
        voice_name: str | None = None,
        speed: float | None = None,
        volume: int | None = None,
        blocking: bool = False,
    ) -> bool:
        """Synthesizes text through Windows SAPI voice."""
        clean_text = text.replace('"', '\\"').replace("'", "")
        target_voice = voice_name or self.get_selected_voice()
        target_speed = speed if speed is not None else self.get_voice_speed()
        target_vol = volume if volume is not None else self.get_voice_volume()

        # Map speed (0.5 - 2.0) to SAPI Rate (-10 to 10)
        sapi_rate = max(-10, min(10, int((target_speed - 1.0) * 10)))
        sapi_vol = max(0, min(100, target_vol))

        ps_script = (
            f"$v = New-Object -ComObject SAPI.SpVoice; "
            f"$v.Rate = {sapi_rate}; "
            f"$v.Volume = {sapi_vol}; "
            f"foreach ($t in $v.GetVoices()) {{ "
            f"  if ($t.GetDescription() -like '*{target_voice}*') {{ $v.Voice = $t; break; }} "
            f"}} "
            f"$v.Speak('{clean_text}');"
        )

        def _run():
            try:
                subprocess.run(
                    ["powershell", "-NoProfile", "-Command", ps_script],
                    capture_output=True,
                    timeout=15,
                )
            except Exception:
                pass

        if blocking:
            _run()
            return True
        else:
            t = threading.Thread(target=_run, daemon=True)
            t.start()
            return True

    def preview_voice(self, custom_text: str | None = None) -> bool:
        phrase = custom_text or "Good evening, sir. D2 is at your service."
        return self.speak(phrase, blocking=False)


voice_engine = VoiceEngine()
