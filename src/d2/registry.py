from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable


class ToolLevel(str, Enum):
    L0 = "L0"  # Read-only, inspection, system info (safe)
    L1 = "L1"  # State modification, settings, safe input
    L2 = "L2"  # Dangerous, destructive, or irreversible (requires on-screen confirmation)


@dataclass
class ToolParameter:
    name: str
    type: str = "str"  # "str", "int", "float", "bool", "dict", "list"
    description: str = ""
    required: bool = True
    default: Any = None


@dataclass
class ToolDefinition:
    name: str
    level: ToolLevel
    parameters: list[ToolParameter]
    handler: Callable[..., Any]
    offline_ok: bool
    description: str
    category: str
    enabled: bool = True


class ToolRegistry:
    """Central registry for all D2 tools with schema validation."""

    def __init__(self):
        self._tools: dict[str, ToolDefinition] = {}

    def register(self, tool: ToolDefinition) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> ToolDefinition | None:
        return self._tools.get(name)

    def list_all(self) -> list[ToolDefinition]:
        return list(self._tools.values())

    def set_tool_enabled(self, name: str, enabled: bool) -> bool:
        t = self.get(name)
        if not t:
            return False
        t.enabled = enabled
        return True

    def validate_arguments(
        self, tool: ToolDefinition, args: dict[str, Any]
    ) -> tuple[bool, str, dict[str, Any]]:
        """Validates arguments against the tool parameter schema and applies defaults."""
        validated: dict[str, Any] = {}
        param_map = {p.name: p for p in tool.parameters}

        # Check required params
        for param in tool.parameters:
            if param.required and param.name not in args:
                if param.default is not None:
                    validated[param.name] = param.default
                else:
                    return False, f"Missing required parameter: '{param.name}'", {}

        # Validate types and unknown params
        for k, v in args.items():
            if k not in param_map:
                # Do not reject extra benign kwargs, but pass validated
                validated[k] = v
                continue

            param = param_map[k]
            expected_type = param.type.lower()
            try:
                if expected_type == "int":
                    validated[k] = int(v)
                elif expected_type == "float":
                    validated[k] = float(v)
                elif expected_type == "bool":
                    if isinstance(v, str):
                        validated[k] = v.lower() in ("true", "1", "yes")
                    else:
                        validated[k] = bool(v)
                elif expected_type == "str":
                    validated[k] = str(v)
                else:
                    validated[k] = v
            except (ValueError, TypeError):
                return False, f"Parameter '{k}' must be of type {expected_type}, got {type(v).__name__}", {}

        # Fill defaults for optional params not supplied
        for param in tool.parameters:
            if param.name not in validated and param.default is not None:
                validated[param.name] = param.default

        return True, "", validated


registry = ToolRegistry()
