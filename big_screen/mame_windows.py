"""Placement des fenêtres MAME (Win32). No-op sur les autres plateformes.

Par défaut la fenêtre MAME n'est pas redimensionnée : elle est centrée dans le
rectangle (x, y, width, height) du frontend, ce qui préserve la résolution au
bon ratio calculée au lancement (voir mame_launch.compute_window_size).
"""
from __future__ import annotations

import sys

if sys.platform == "win32":
    import psutil
    import win32con
    import win32gui
    import win32process

    def strip_window_decoration(hwnd: int) -> None:
        style = win32gui.GetWindowLong(hwnd, win32con.GWL_STYLE)
        style &= ~(
            win32con.WS_CAPTION
            | win32con.WS_THICKFRAME
            | win32con.WS_MINIMIZEBOX
            | win32con.WS_MAXIMIZEBOX
            | win32con.WS_SYSMENU
        )
        win32gui.SetWindowLong(hwnd, win32con.GWL_STYLE, style)
        win32gui.SetWindowPos(
            hwnd,
            None,
            0,
            0,
            0,
            0,
            win32con.SWP_FRAMECHANGED
            | win32con.SWP_NOMOVE
            | win32con.SWP_NOSIZE
            | win32con.SWP_NOZORDER
            | win32con.SWP_NOOWNERZORDER,
        )

    def place_mame_windows(
        x: int,
        y: int,
        width: int,
        height: int,
        sans_contours: bool,
        *,
        skip_diemwin: bool = False,
        resize: bool = False,
        center: bool = True,
    ) -> None:
        def enum_callback(hwnd: int, _: object) -> bool:
            try:
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                try:
                    proc = psutil.Process(pid)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    return True
                if proc.name().lower() != "mame.exe":
                    return True
                if skip_diemwin and "diemwin" in win32gui.GetWindowText(hwnd).lower():
                    return True
                if not win32gui.IsWindowVisible(hwnd):
                    return True
                if sans_contours:
                    strip_window_decoration(hwnd)
                flags = win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE | win32con.SWP_SHOWWINDOW
                if resize:
                    win32gui.SetWindowPos(
                        hwnd, None, int(x), int(y), int(width), int(height), flags
                    )
                else:
                    left, top, right, bottom = win32gui.GetWindowRect(hwnd)
                    ww, wh = right - left, bottom - top
                    nx, ny = int(x), int(y)
                    if center:
                        nx += max(0, (int(width) - ww) // 2)
                        ny += max(0, (int(height) - wh) // 2)
                    win32gui.SetWindowPos(hwnd, None, nx, ny, 0, 0, flags | win32con.SWP_NOSIZE)
            except Exception:  # noqa: BLE001 - fenêtre/processus disparu pendant l'énumération
                pass
            return True

        win32gui.EnumWindows(enum_callback, None)

else:

    def strip_window_decoration(hwnd: int) -> None:
        pass

    def place_mame_windows(
        x: int,
        y: int,
        width: int,
        height: int,
        sans_contours: bool,
        *,
        skip_diemwin: bool = False,
        resize: bool = False,
        center: bool = True,
    ) -> None:
        pass
