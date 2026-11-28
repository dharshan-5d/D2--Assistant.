from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from typing import Any

from d2.config import config
from d2.registry import registry
from d2.secrets import DEFAULT_KEY_NAME, secrets

# Preset provider configurations
PROVIDER_PRESETS = {
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "default_model": "llama-3.3-70b-versatile",
    },
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "default_model": "gpt-4o-mini",
    },
    "custom": {
        "base_url": "https://api.groq.com/openai/v1",
        "default_model": "llama-3.3-70b-versatile",
    },
}


class BrainAdapter:
    """Universal cloud LLM adapter enforcing strict schema-only output, timeouts, and privacy."""

    def __init__(self):
        self.timeout_seconds: float = 8.0
        self.max_retries: int = 1

    def get_provider(self) -> str:
        return str(config.get("brain_provider", "groq"))

    def get_base_url(self) -> str:
        provider = self.get_provider()
        preset = PROVIDER_PRESETS.get(provider, PROVIDER_PRESETS["custom"])
        return str(config.get("brain_base_url", preset["base_url"]))

    def get_model_name(self) -> str:
        provider = self.get_provider()
        preset = PROVIDER_PRESETS.get(provider, PROVIDER_PRESETS["custom"])
        return str(config.get("brain_model", preset["default_model"]))

    def get_requests_count(self) -> int:
        return int(config.get("requests_counter", 0))

    def _increment_requests_counter(self) -> int:
        cnt = self.get_requests_count() + 1
        config.set("requests_counter", cnt)
        return cnt

    def _build_tools_prompt(self) -> list[dict[str, Any]]:
        tools_spec = []
        for t in registry.list_all():
            if not t.enabled:
                continue
            params = {}
            for p in t.parameters:
                params[p.name] = {
                    "type": p.type,
                    "description": p.description,
                    "required": p.required,
                }
            tools_spec.append(
                {
                    "name": t.name,
                    "description": t.description,
                    "level": t.level.value,
                    "parameters": params,
                }
            )
        return tools_spec

    def test_connection(self) -> dict[str, Any]:
        """Tests the cloud provider connection with 8-second timeout."""
        api_key = secrets.get_secret(DEFAULT_KEY_NAME)
        if not api_key:
            return {"ok": False, "error": "No API key configured in Windows Credential Manager."}

        base_url = self.get_base_url().rstrip("/")
        model = self.get_model_name()
        endpoint = f"{base_url}/chat/completions"

        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": "Ping test. Respond only with JSON: {\"status\": \"ok\"}"},
                {"role": "user", "content": "ping"},
            ],
            "max_tokens": 15,
        }

        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
                "User-Agent": "D2-Desktop-Assistant/0.1.0",
            },
            method="POST",
        )

        start_time = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                elapsed_ms = int((time.perf_counter() - start_time) * 1000)
                if resp.status == 200:
                    self._increment_requests_counter()
                    return {"ok": True, "latency_ms": elapsed_ms, "model": model}
                return {"ok": False, "error": f"HTTP status {resp.status}"}
        except urllib.error.HTTPError as e:
            return {"ok": False, "error": f"API error {e.code}: {e.reason}"}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def predict_tool(
        self,
        command_text: str,
        recent_context: list[str] | None = None,
    ) -> tuple[bool, str | None, dict[str, Any], str]:
        """
        Sends command text to cloud API.
        Strict Hard Rule 2: Accepts only tool name + arguments. Never runs free text or code.
        """
        if not config.is_online():
            return False, None, {}, "needs internet"

        api_key = secrets.get_secret(DEFAULT_KEY_NAME)
        if not api_key:
            return False, None, {}, "no_api_key"

        tools_spec = self._build_tools_prompt()
        system_instruction = (
            "You are the D2 Brain. You translate user requests into exactly one registered tool call.\n"
            "STRICT RULES:\n"
            "1. Output MUST be ONLY valid JSON matching: {\"tool\": \"<tool_name>\", \"args\": {<parameters>}}\n"
            "2. If no registered tool fits, output: {\"tool\": null, \"args\": {}}\n"
            "3. NEVER output markdown code blocks, python scripts, conversational prose, or shell commands.\n"
            f"REGISTERED TOOLS:\n{json.dumps(tools_spec, indent=2)}"
        )

        messages: list[dict[str, str]] = [{"role": "system", "content": system_instruction}]
        if recent_context:
            for ctx in recent_context[-3:]:
                messages.append({"role": "user", "content": ctx})
        messages.append({"role": "user", "content": command_text})

        payload = {
            "model": self.get_model_name(),
            "messages": messages,
            "temperature": 0.0,
            "max_tokens": 150,
        }

        base_url = self.get_base_url().rstrip("/")
        endpoint = f"{base_url}/chat/completions"

        data_bytes = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            endpoint,
            data=data_bytes,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
                "User-Agent": "D2-Desktop-Assistant/0.1.0",
            },
            method="POST",
        )

        # 8s timeout with 1 retry
        last_error = ""
        for attempt in range(self.max_retries + 1):
            try:
                with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                    if resp.status == 200:
                        self._increment_requests_counter()
                        body = json.loads(resp.read().decode("utf-8"))
                        content = body["choices"][0]["message"]["content"].strip()
                        return self._parse_and_validate_ai_output(content)
                    last_error = f"HTTP {resp.status}"
            except Exception as e:
                last_error = str(e)
                time.sleep(0.5)

        return False, None, {}, f"Cloud brain unavailable: {last_error}"

    def _parse_and_validate_ai_output(
        self, raw_content: str
    ) -> tuple[bool, str | None, dict[str, Any], str]:
        """
        Hard Rule 2 Enforcement:
        Validates that AI output contains ONLY a valid tool and args JSON object.
        Rejects arbitrary text, scripts, or non-tool outputs.
        """
        # Strip potential markdown fences if model erroneously added them
        clean = re.sub(r"^```(?:json)?\s*", "", raw_content.strip())
        clean = re.sub(r"\s*```$", "", clean).strip()

        try:
            data = json.loads(clean)
        except Exception:
            # Rejection: Not valid JSON
            return False, None, {}, "AI response was not valid JSON tool call."

        if not isinstance(data, dict):
            return False, None, {}, "AI response must be a JSON object."

        tool_name = data.get("tool")
        args = data.get("args", {})

        if not tool_name:
            return False, None, {}, "AI determined no tool matches."

        # Validate that tool exists in registry
        tool_def = registry.get(tool_name)
        if not tool_def:
            return False, None, {}, f"AI selected unknown tool '{tool_name}'."

        if not isinstance(args, dict):
            return False, None, {}, "Tool args must be a key-value object."

        return True, tool_name, args, "success"


brain_adapter = BrainAdapter()
