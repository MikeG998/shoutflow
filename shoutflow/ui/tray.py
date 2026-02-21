"""System tray icon and menu using pystray."""

import threading
from typing import Callable, Optional

from PIL import Image, ImageDraw

from shoutflow.utils.logger import log

try:
    import pystray
    from pystray import MenuItem, Menu

    HAS_PYSTRAY = True
except ImportError:
    HAS_PYSTRAY = False
    log.warning("pystray not available - system tray disabled")


def _create_icon_image(color: str = "green", size: int = 64) -> Image.Image:
    """Create a simple colored circle icon."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    colors = {
        "green": (34, 197, 94),
        "red": (220, 38, 38),
        "yellow": (234, 179, 8),
        "gray": (107, 114, 128),
    }
    rgb = colors.get(color, colors["green"])

    # Draw filled circle
    margin = 4
    draw.ellipse(
        [margin, margin, size - margin, size - margin],
        fill=(*rgb, 255),
    )

    # Draw microphone-like shape in center
    cx, cy = size // 2, size // 2
    mic_w, mic_h = size // 6, size // 4
    draw.rectangle(
        [cx - mic_w, cy - mic_h, cx + mic_w, cy + mic_h // 2],
        fill=(255, 255, 255, 230),
    )
    draw.arc(
        [cx - mic_w - 3, cy - 2, cx + mic_w + 3, cy + mic_h],
        0, 180,
        fill=(255, 255, 255, 230),
        width=2,
    )

    return img


class SystemTray:
    """System tray icon with status indication and menu."""

    def __init__(
        self,
        on_settings: Optional[Callable] = None,
        on_quit: Optional[Callable] = None,
        on_toggle_enabled: Optional[Callable] = None,
    ):
        self._on_settings = on_settings
        self._on_quit = on_quit
        self._on_toggle_enabled = on_toggle_enabled
        self._icon: Optional[pystray.Icon] = None
        self._enabled = True

    def start(self):
        """Start the system tray icon. Blocks the calling thread."""
        if not HAS_PYSTRAY:
            log.warning("Cannot start system tray - pystray not available")
            return

        menu = Menu(
            MenuItem(
                "ShoutFlow",
                None,
                enabled=False,
            ),
            Menu.SEPARATOR,
            MenuItem(
                lambda item: "Disable" if self._enabled else "Enable",
                self._toggle_enabled,
            ),
            MenuItem("Settings...", self._open_settings),
            Menu.SEPARATOR,
            MenuItem("Quit", self._quit),
        )

        self._icon = pystray.Icon(
            name="ShoutFlow",
            icon=_create_icon_image("green"),
            title="ShoutFlow - Voice to Text",
            menu=menu,
        )

        log.info("System tray started")
        self._icon.run()

    def stop(self):
        """Stop and remove the tray icon."""
        if self._icon:
            self._icon.stop()

    def set_recording(self, recording: bool):
        """Update tray icon to indicate recording state."""
        if self._icon:
            color = "red" if recording else "green"
            self._icon.icon = _create_icon_image(color)
            self._icon.title = (
                "ShoutFlow - Recording..." if recording
                else "ShoutFlow - Ready"
            )

    def set_processing(self):
        """Update tray icon to indicate processing state."""
        if self._icon:
            self._icon.icon = _create_icon_image("yellow")
            self._icon.title = "ShoutFlow - Processing..."

    def _toggle_enabled(self, icon, item):
        self._enabled = not self._enabled
        if self._on_toggle_enabled:
            self._on_toggle_enabled(self._enabled)
        color = "green" if self._enabled else "gray"
        if self._icon:
            self._icon.icon = _create_icon_image(color)

    def _open_settings(self, icon, item):
        if self._on_settings:
            threading.Thread(target=self._on_settings, daemon=True).start()

    def _quit(self, icon, item):
        log.info("Quit requested from tray")
        if self._on_quit:
            self._on_quit()
        self.stop()
