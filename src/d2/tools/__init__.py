from __future__ import annotations

from typing import Any
from d2.registry import ToolDefinition, ToolLevel, ToolParameter, registry
from d2.tools.handlers import (
    handle_date_and_time,
    handle_open_app,
    handle_screenshot,
    handle_volume,
    handle_web_search,
    handle_sleep,
    handle_shutdown,
    handle_restart,
    handle_sign_out,
    handle_system_status,
    handle_list_running,
    handle_open_settings,
    handle_battery,
    handle_lock_screen,
)


def dummy_handler(**kwargs: Any) -> dict[str, Any]:
    """Default handler placeholder for registered tools."""
    return {"status": "success", "executed_args": kwargs}


def register_default_tools() -> None:
    # L0 Tools
    registry.register(
        ToolDefinition(
            name="date_and_time",
            level=ToolLevel.L0,
            parameters=[
                ToolParameter(name="type", type="str", description="time, date, or all", required=False, default="all")
            ],
            handler=handle_date_and_time,
            offline_ok=True,
            description="Reports current system date and time",
            category="System",
        )
    )
    registry.register(
        ToolDefinition(
            name="battery",
            level=ToolLevel.L0,
            parameters=[],
            handler=handle_battery,
            offline_ok=True,
            description="Inspects system battery and power status",
            category="System",
        )
    )
    for name, kind, description in (
        ("ram_status", "ram", "Reports memory usage"),
        ("cpu_status", "cpu", "Reports processor information"),
        ("disk_status", "disk", "Reports system disk usage"),
        ("network_status", "network", "Reports local network status"),
    ):
        registry.register(ToolDefinition(
            name=name, level=ToolLevel.L0, parameters=[],
            handler=lambda kind=kind: handle_system_status(kind), offline_ok=True,
            description=description, category="System"))
    registry.register(ToolDefinition(
        name="list_running", level=ToolLevel.L0, parameters=[], handler=handle_list_running,
        offline_ok=True, description="Lists running Windows processes", category="Apps"))
    registry.register(ToolDefinition(
        name="open_settings", level=ToolLevel.L0,
        parameters=[ToolParameter(name="page", type="str", required=False, default="home")],
        handler=handle_open_settings, offline_ok=True,
        description="Opens a Windows Settings page", category="Settings"))
    registry.register(
        ToolDefinition(
            name="open_app",
            level=ToolLevel.L0,
            parameters=[
                ToolParameter(name="app_name", type="str", description="Name or path of the application", required=True)
            ],
            handler=handle_open_app,
            offline_ok=True,
            description="Launches an approved application by name",
            category="Apps",
        )
    )
    registry.register(
        ToolDefinition(
            name="web_search",
            level=ToolLevel.L0,
            parameters=[
                ToolParameter(name="query", type="str", description="Search query string", required=True)
            ],
            handler=handle_web_search,
            offline_ok=False,  # Needs internet
            description="Searches the web using default browser",
            category="Web",
        )
    )
    registry.register(
        ToolDefinition(
            name="screenshot",
            level=ToolLevel.L0,
            parameters=[
                ToolParameter(name="target_folder", type="str", description="Folder to save screenshot", required=False, default=None)
            ],
            handler=handle_screenshot,
            offline_ok=True,
            description="Captures screen to Pictures/Screenshots",
            category="Media",
        )
    )

    # L1 Tools
    registry.register(
        ToolDefinition(
            name="volume",
            level=ToolLevel.L1,
            parameters=[
                ToolParameter(name="action", type="str", description="mute, unmute, up, down, set", required=True),
                ToolParameter(name="level", type="int", description="Target volume 0-100", required=False, default=None),
                ToolParameter(name="step", type="int", description="Step delta", required=False, default=5),
            ],
            handler=handle_volume,
            offline_ok=True,
            description="Controls Windows audio volume and mute state",
            category="System",
        )
    )
    registry.register(
        ToolDefinition(
            name="lock_screen",
            level=ToolLevel.L1,
            parameters=[],
            handler=handle_lock_screen,
            offline_ok=True,
            description="Locks the Windows workstation",
            category="System",
        )
    )

    # L2 Tools (Destructive / Dangerous / Requires explicit on-screen click confirmation)
    registry.register(
        ToolDefinition(
            name="close_app",
            level=ToolLevel.L2,
            parameters=[
                ToolParameter(name="app_name", type="str", description="Name of the app to close", required=True)
            ],
            handler=dummy_handler,
            offline_ok=True,
            description="Terminates or closes an open application window",
            category="Apps",
        )
    )
    registry.register(
        ToolDefinition(
            name="delete_file",
            level=ToolLevel.L2,
            parameters=[
                ToolParameter(name="path", type="str", description="Path of file to send to Recycle Bin", required=True)
            ],
            handler=dummy_handler,
            offline_ok=True,
            description="Moves a file to Windows Recycle Bin",
            category="Files",
        )
    )
    registry.register(
        ToolDefinition(
            name="format_disk",
            level=ToolLevel.L2,
            parameters=[
                ToolParameter(name="path", type="str", description="Drive letter to format", required=True)
            ],
            handler=dummy_handler,
            offline_ok=True,
            description="Format drive (strictly blocked)",
            category="System",
        )
    )
    for name, handler, description in (
        ("sleep", handle_sleep, "Puts Windows to sleep"),
        ("shut_down", handle_shutdown, "Shuts down Windows"),
        ("restart", handle_restart, "Restarts Windows"),
        ("sign_out", handle_sign_out, "Signs out of Windows"),
    ):
        registry.register(
            ToolDefinition(
                name=name,
                level=ToolLevel.L2,
                parameters=[],
                handler=handler,
                offline_ok=True,
                description=description,
                category="System",
            )
        )


# Automatically register defaults upon importing tools
register_default_tools()
