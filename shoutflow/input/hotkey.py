"""Global hotkey listener for triggering recording."""

import threading
import time
from typing import Callable, Optional

from pynput import keyboard

from shoutflow.utils.logger import log


# Map string names to pynput Key objects
_KEY_MAP = {
    "ctrl": keyboard.Key.ctrl_l,
    "ctrl_l": keyboard.Key.ctrl_l,
    "ctrl_r": keyboard.Key.ctrl_r,
    "shift": keyboard.Key.shift_l,
    "shift_l": keyboard.Key.shift_l,
    "shift_r": keyboard.Key.shift_r,
    "alt": keyboard.Key.alt_l,
    "alt_l": keyboard.Key.alt_l,
    "alt_r": keyboard.Key.alt_r,
    "space": keyboard.Key.space,
    "tab": keyboard.Key.tab,
    "enter": keyboard.Key.enter,
    "esc": keyboard.Key.esc,
    "f1": keyboard.Key.f1,
    "f2": keyboard.Key.f2,
    "f3": keyboard.Key.f3,
    "f4": keyboard.Key.f4,
    "f5": keyboard.Key.f5,
    "f6": keyboard.Key.f6,
    "f7": keyboard.Key.f7,
    "f8": keyboard.Key.f8,
    "f9": keyboard.Key.f9,
    "f10": keyboard.Key.f10,
    "f11": keyboard.Key.f11,
    "f12": keyboard.Key.f12,
}


def _parse_hotkey(combo_str: str) -> set:
    """Parse a hotkey string like 'ctrl+shift+space' into a set of keys."""
    keys = set()
    for part in combo_str.lower().strip().split("+"):
        part = part.strip()
        if part in _KEY_MAP:
            keys.add(_KEY_MAP[part])
        elif len(part) == 1:
            # Single character key
            keys.add(keyboard.KeyCode.from_char(part))
        else:
            log.warning("Unknown key in hotkey combo: '%s'", part)
    return keys


class HotkeyListener:
    """Listens for global hotkey combinations.

    Supports two modes:
    - "hold": Callback fires on press, stop callback fires on release
    - "toggle": Each press toggles between start and stop
    """

    def __init__(
        self,
        hotkey_combo: str = "ctrl+shift+space",
        mode: str = "hold",
        on_start: Optional[Callable] = None,
        on_stop: Optional[Callable] = None,
    ):
        self._target_keys = _parse_hotkey(hotkey_combo)
        self._mode = mode
        self._on_start = on_start
        self._on_stop = on_stop
        self._pressed_keys: set = set()
        self._is_active = False  # For toggle mode tracking
        self._hotkey_held = False  # For hold mode tracking
        self._listener: Optional[keyboard.Listener] = None
        self._running = False

        log.info(
            "Hotkey configured: %s (mode=%s, keys=%s)",
            hotkey_combo, mode, self._target_keys
        )

    def start(self):
        """Start listening for the global hotkey."""
        if self._running:
            return

        self._running = True
        self._listener = keyboard.Listener(
            on_press=self._on_press,
            on_release=self._on_release,
        )
        self._listener.daemon = True
        self._listener.start()
        log.info("Hotkey listener started")

    def stop(self):
        """Stop listening."""
        self._running = False
        if self._listener:
            self._listener.stop()
            self._listener = None
        log.info("Hotkey listener stopped")

    def _normalize_key(self, key) -> keyboard.Key | keyboard.KeyCode:
        """Normalize a key to match our target set."""
        # Map right-side modifiers to their left-side equivalents
        if key == keyboard.Key.ctrl_r:
            return keyboard.Key.ctrl_l
        if key == keyboard.Key.shift_r:
            return keyboard.Key.shift_l
        if key == keyboard.Key.alt_r:
            return keyboard.Key.alt_l
        return key

    def _on_press(self, key):
        """Handle key press events."""
        if not self._running:
            return

        normalized = self._normalize_key(key)
        self._pressed_keys.add(normalized)

        # Check if all target keys are pressed
        if self._target_keys.issubset(self._pressed_keys):
            if self._mode == "hold":
                if not self._hotkey_held:
                    self._hotkey_held = True
                    log.debug("Hotkey pressed (hold mode)")
                    if self._on_start:
                        threading.Thread(target=self._on_start, daemon=True).start()
            elif self._mode == "toggle":
                if not self._is_active:
                    self._is_active = True
                    log.debug("Hotkey toggled ON")
                    if self._on_start:
                        threading.Thread(target=self._on_start, daemon=True).start()
                else:
                    self._is_active = False
                    log.debug("Hotkey toggled OFF")
                    if self._on_stop:
                        threading.Thread(target=self._on_stop, daemon=True).start()

    def _on_release(self, key):
        """Handle key release events."""
        if not self._running:
            return

        normalized = self._normalize_key(key)
        self._pressed_keys.discard(normalized)

        # Also discard the raw key in case normalization differs
        self._pressed_keys.discard(key)

        if self._mode == "hold" and self._hotkey_held:
            # Check if any of the target keys were released
            if not self._target_keys.issubset(self._pressed_keys):
                self._hotkey_held = False
                log.debug("Hotkey released (hold mode)")
                if self._on_stop:
                    threading.Thread(target=self._on_stop, daemon=True).start()
