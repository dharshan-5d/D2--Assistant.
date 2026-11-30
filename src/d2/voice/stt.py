from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from d2.config import DATA_DIR
from d2.matcher import matcher
from d2.registry import registry

MODELS_DIR = DATA_DIR / "models"
MODELS_DIR.mkdir(parents=True, exist_ok=True)


class SpeechToTextEngine:
    """Offline speech-to-text pipeline using command words as hints."""

    def __init__(self, models_dir: Path | None = None):
        self.models_dir = models_dir or MODELS_DIR
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self.vosk_model_path = self.models_dir / "vosk-model-small-en-us"

    def get_command_hints(self) -> list[str]:
        """Collects canonical tool names and shorthand keywords to feed STT grammar/hints."""
        hints = set()
        # Add tool names and parameter keywords
        for t in registry.list_all():
            hints.add(t.name.replace("_", " "))
            for p in t.parameters:
                hints.add(p.name)

        # Add alias dictionary keywords
        for k in matcher.get_aliases().keys():
            hints.add(k)

        # Add common command verbs
        common_verbs = [
            "open", "launch", "start", "close", "quit", "exit",
            "volume", "mute", "unmute", "up", "down",
            "time", "date", "battery", "screenshot", "search",
            "lock", "screen", "stop", "approve", "deny"
        ]
        hints.update(common_verbs)

        return sorted(list(hints))

    def has_offline_model(self) -> bool:
        return self.vosk_model_path.exists()

    def transcribe_audio_file(self, audio_file_path: str | Path) -> str:
        """
        Transcribes a WAV/audio file.
        Uses Vosk if model exists, or returns fallback.
        """
        path = Path(audio_file_path)
        if not path.exists():
            return ""

        # If vosk model is present
        if self.has_offline_model():
            try:
                import vosk
                import wave
                wf = wave.open(str(path), "rb")
                model = vosk.Model(str(self.vosk_model_path))
                rec = vosk.KaldiRecognizer(model, wf.getframerate())
                rec.SetWords(True)

                results = []
                while True:
                    data = wf.readframes(4000)
                    if len(data) == 0:
                        break
                    if rec.AcceptWaveform(data):
                        res = json.loads(rec.Result())
                        results.append(res.get("text", ""))
                final = json.loads(rec.FinalResult())
                results.append(final.get("text", ""))
                return " ".join(filter(None, results)).strip()
            except Exception as e:
                print(f"[Warning] Vosk transcription error: {e}")

        # Simulated or lightweight fallback transcription
        return ""


stt_engine = SpeechToTextEngine()
