"""Active window detection using Win32 API."""

import re
from dataclasses import dataclass
from typing import Optional

from shoutflow.utils.logger import log

try:
    import win32gui
    import win32process
    import psutil

    HAS_WIN32 = True
except ImportError:
    HAS_WIN32 = False
    log.warning("pywin32/psutil not available - window detection disabled")


@dataclass
class ActiveWindow:
    """Information about the currently focused window."""
    title: str
    process_name: str
    exe_path: str


def get_active_window() -> Optional[ActiveWindow]:
    """Get information about the currently focused window.

    Returns:
        ActiveWindow with title, process name, and exe path, or None on failure.
    """
    if not HAS_WIN32:
        return None

    try:
        hwnd = win32gui.GetForegroundWindow()
        if not hwnd:
            return None

        title = win32gui.GetWindowText(hwnd)

        # Get the process ID for this window
        _, pid = win32process.GetWindowThreadProcessId(hwnd)

        try:
            proc = psutil.Process(pid)
            process_name = proc.name().lower().replace(".exe", "")
            exe_path = proc.exe()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            process_name = ""
            exe_path = ""

        return ActiveWindow(
            title=title,
            process_name=process_name,
            exe_path=exe_path,
        )
    except Exception as e:
        log.debug("Failed to get active window: %s", e)
        return None


def detect_tone(process_name: str, app_tones: dict[str, str]) -> str:
    """Determine the appropriate tone based on the active application.

    Args:
        process_name: Lowercase process name without .exe
        app_tones: Mapping of process name patterns to tone names

    Returns:
        Tone string: "developer", "casual", "professional", or "general"
    """
    if not process_name:
        return "general"

    # Direct match
    if process_name in app_tones:
        return app_tones[process_name]

    # Partial match (e.g., "code" matches "code", "cursor" matches "cursor")
    for pattern, tone in app_tones.items():
        if pattern in process_name or process_name in pattern:
            return tone

    return "general"
