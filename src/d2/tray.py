from __future__ import annotations

import ctypes
import os
import threading
from ctypes import wintypes
from typing import Any


class TrayController:
    """Minimal native Windows notification-area menu for the running D2 window."""

    def __init__(self, window: Any, api: Any) -> None:
        self.window = window
        self.api = api
        self.thread: threading.Thread | None = None
        self.running = False
        self._wnd_proc = None

    def start(self) -> bool:
        if os.name != "nt" or self.running:
            return False
        self.running = True
        self.thread = threading.Thread(target=self._run, name="d2-tray", daemon=True)
        self.thread.start()
        return True

    def _run(self) -> None:
        user32 = ctypes.windll.user32
        shell32 = ctypes.windll.shell32
        WM_DESTROY, WM_USER, WM_RBUTTONUP = 0x0002, 0x0400, 0x0205
        WM_LBUTTONDBLCLK = 0x0203
        NIM_ADD, NIM_DELETE = 0x00000000, 0x00000002
        NIF_MESSAGE, NIF_ICON, NIF_TIP = 0x00000001, 0x00000002, 0x00000004
        ID_OPEN, ID_MUTE, ID_STOP, ID_EXIT = 1001, 1002, 1003, 1004
        WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_long, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

        class WNDCLASSW(ctypes.Structure):
            _fields_ = [("style", wintypes.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                        ("cbWndExtra", ctypes.c_int), ("hInstance", wintypes.HINSTANCE), ("hIcon", wintypes.HICON),
                        ("hCursor", wintypes.HCURSOR), ("hbrBackground", wintypes.HBRUSH),
                        ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR)]

        class NOTIFYICONDATAW(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND), ("uID", wintypes.UINT),
                        ("uFlags", wintypes.UINT), ("uCallbackMessage", wintypes.UINT), ("hIcon", wintypes.HICON),
                        ("szTip", wintypes.WCHAR * 128), ("dwState", wintypes.DWORD), ("dwStateMask", wintypes.DWORD),
                        ("szInfo", wintypes.WCHAR * 256), ("uTimeout", wintypes.UINT), ("szInfoTitle", wintypes.WCHAR * 64),
                        ("dwInfoFlags", wintypes.DWORD), ("guidItem", ctypes.c_byte * 16), ("hBalloonIcon", wintypes.HICON)]

        class POINT(ctypes.Structure):
            _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]

        def proc(hwnd: int, msg: int, wparam: int, lparam: int) -> int:
            if msg == WM_LBUTTONDBLCLK:
                self.window.show()
            elif msg == WM_USER and lparam == WM_RBUTTONUP:
                menu = user32.CreatePopupMenu()
                user32.AppendMenuW(menu, 0, ID_OPEN, "Open D2")
                user32.AppendMenuW(menu, 0, ID_MUTE, "Mute")
                user32.AppendMenuW(menu, 0, ID_STOP, "STOP")
                user32.AppendMenuW(menu, 0, ID_EXIT, "Exit")
                point = POINT()
                user32.GetCursorPos(ctypes.byref(point))
                user32.SetForegroundWindow(hwnd)
                choice = user32.TrackPopupMenu(menu, 0x0100, point.x, point.y, 0, hwnd, None)
                user32.DestroyMenu(menu)
                if choice == ID_OPEN:
                    self.window.show()
                elif choice == ID_MUTE:
                    self.api.submit_command("mute")
                elif choice == ID_STOP:
                    self.api.emergency_stop()
                elif choice == ID_EXIT:
                    self.window.destroy()
                    user32.DestroyWindow(hwnd)
            elif msg == WM_DESTROY:
                user32.PostQuitMessage(0)
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

        self._wnd_proc = WNDPROC(proc)
        class_name = "D2TrayWindow"
        instance = ctypes.windll.kernel32.GetModuleHandleW(None)
        wc = WNDCLASSW(0, self._wnd_proc, 0, 0, instance, user32.LoadIconW(None, 32512), None, None, None, class_name)
        user32.RegisterClassW(ctypes.byref(wc))
        hwnd = user32.CreateWindowExW(0, class_name, "D2", 0, 0, 0, 0, 0, None, None, instance, None)
        data = NOTIFYICONDATAW(ctypes.sizeof(NOTIFYICONDATAW), hwnd, 1, NIF_MESSAGE | NIF_ICON | NIF_TIP, WM_USER, user32.LoadIconW(None, 32512), "D2", 0, 0, "", 0, "", 0, (ctypes.c_byte * 16)(), None)
        shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(data))
        message = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(message))
            user32.DispatchMessageW(ctypes.byref(message))
        shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(data))
        self.running = False
