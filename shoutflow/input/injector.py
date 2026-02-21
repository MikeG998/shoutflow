"""Text injection into the active application via clipboard + paste."""

import time
import threading

import pyperclip
from pynput.keyboard import Controller, Key

from shoutflow.utils.logger import log


class TextInjector:
    """Injects text into the currently focused application.

    Uses clipboard + Ctrl+V approach for maximum compatibility.
    Preserves and restores the user's original clipboard contents.
    """

    def __init__(self):
        self._keyboard = Controller()
        self._lock = threading.Lock()

    def inject(self, text: str, restore_clipboard: bool = True):
        """Inject text into the active application.

        Args:
            text: The text to inject
            restore_clipboard: Whether to restore the original clipboard after pasting
        """
        if not text:
            return

        with self._lock:
            # Save current clipboard
            original_clipboard = None
            if restore_clipboard:
                try:
                    original_clipboard = pyperclip.paste()
                except Exception:
                    original_clipboard = None

            try:
                # Set clipboard to our text
                pyperclip.copy(text)

                # Small delay to ensure clipboard is set
                time.sleep(0.05)

                # Simulate Ctrl+V
                self._keyboard.press(Key.ctrl)
                self._keyboard.press("v")
                self._keyboard.release("v")
                self._keyboard.release(Key.ctrl)

                log.info("Injected %d characters via clipboard paste", len(text))

                # Wait for paste to complete before restoring
                time.sleep(0.1)

            except Exception as e:
                log.error("Text injection failed: %s", e)
            finally:
                # Restore original clipboard
                if restore_clipboard and original_clipboard is not None:
                    try:
                        time.sleep(0.2)
                        pyperclip.copy(original_clipboard)
                    except Exception:
                        pass
