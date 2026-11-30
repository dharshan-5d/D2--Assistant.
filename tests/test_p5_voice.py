import json
import sys
from pathlib import Path

# Add src to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import d2.tools  # Register default tools
from d2.app import D2BridgeApi
from d2.config import config
from d2.voice.stt import SpeechToTextEngine, stt_engine
from d2.voice.tts import VoiceEngine, voice_engine


def test_voice_engine_windows_voices():
    voices = voice_engine.list_installed_windows_voices()
    assert isinstance(voices, list)
    assert len(voices) >= 1
    voice_names = [v["name"] for v in voices]
    # Standard desktop voices
    assert any("David" in name or "Zira" in name or "Desktop" in name for name in voice_names)


def test_voice_engine_custom_piper_import_and_delete(tmp_path):
    ve = VoiceEngine(voices_dir=tmp_path)
    
    # Create fake onnx and json voice files
    dummy_onnx = tmp_path / "test_piper_voice.onnx"
    dummy_onnx.write_text("dummy onnx model bytes")
    dummy_json = tmp_path / "test_piper_voice.json"
    dummy_json.write_text('{"audio": {"sample_rate": 22050}}')

    # Import voice
    imported = ve.import_piper_voice(str(dummy_onnx), str(dummy_json))
    assert imported is True

    custom = ve.list_custom_piper_voices()
    assert len(custom) == 1
    assert custom[0]["name"] == "test_piper_voice"
    assert custom[0]["has_config"] is True

    # Delete voice
    deleted = ve.delete_custom_voice("test_piper_voice")
    assert deleted is True
    assert len(ve.list_custom_piper_voices()) == 0


def test_stt_command_hints():
    hints = stt_engine.get_command_hints()
    assert isinstance(hints, list)
    assert len(hints) >= 15
    # Verify core command verbs and tool hints are present
    assert "open" in hints
    assert "chrome" in hints
    assert "volume" in hints
    assert "time" in hints
    assert "battery" in hints


def test_bridge_voice_settings():
    api = D2BridgeApi()
    v_settings = api.get_voice_settings()
    assert "installed_voices" in v_settings
    assert "command_hints" in v_settings
    assert "speed" in v_settings
    assert "volume" in v_settings

    # Save voice settings
    res = api.save_voice_settings(
        voice_name="Microsoft Zira Desktop",
        speed=1.2,
        pitch=0.9,
        volume=85,
    )
    assert res["selected_voice"] == "Microsoft Zira Desktop"
    assert res["speed"] == 1.2
    assert res["pitch"] == 0.9
    assert res["volume"] == 85

    # Test preview voice
    preview_res = api.test_voice()
    assert preview_res["ok"] is True
