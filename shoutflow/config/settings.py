"""Settings manager - loads/saves configuration from %APPDATA%/ShoutFlow."""

import json
import os
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional

from shoutflow.utils.logger import log


def _app_data_dir() -> Path:
    """Get the ShoutFlow config directory in %APPDATA%."""
    base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    app_dir = base / "ShoutFlow"
    app_dir.mkdir(parents=True, exist_ok=True)
    return app_dir


@dataclass
class Settings:
    """Application settings with defaults."""

    # API
    openai_api_key: str = ""
    whisper_model: str = "whisper-1"
    gpt_model: str = "gpt-5.2"

    # Audio
    mic_device_name: str = ""  # empty = system default microphone
    sample_rate: int = 16000
    channels: int = 1
    silence_threshold: float = 0.01
    silence_duration: float = 1.5  # seconds of silence before auto-stop
    max_recording_duration: float = 120.0  # max seconds per recording

    # Hotkey
    hotkey_mode: str = "hold"  # "hold" or "toggle"
    hotkey_combination: str = "ctrl+shift+space"

    # Behavior
    auto_paste: bool = True
    play_sounds: bool = True
    post_processing: bool = True
    developer_mode: bool = True

    # Output style — transforms transcription into a specific format
    # "none" = standard tone-based cleanup, or "whatsapp", "email_reply", "vibe_coding"
    active_style: str = "none"

    # UI
    show_overlay: bool = True
    start_minimized: bool = True
    start_with_windows: bool = False

    # Per-app tone overrides: {"app_name": "tone description"}
    app_tones: dict = field(default_factory=lambda: {
        "cursor": "developer",
        "code": "developer",
        "windsurf": "developer",
        "terminal": "developer",
        "cmd": "developer",
        "powershell": "developer",
        "windowsterminal": "developer",
        "slack": "casual",
        "discord": "casual",
        "teams": "professional",
        "outlook": "professional",
        "gmail": "professional",
        "chrome": "general",
        "firefox": "general",
        "edge": "general",
    })


class SettingsManager:
    """Manages loading and saving settings to disk."""

    def __init__(self):
        self._dir = _app_data_dir()
        self._path = self._dir / "config.json"
        self.settings = self._load()

    def _load(self) -> Settings:
        """Load settings from disk, merging with defaults."""
        if self._path.exists():
            try:
                with open(self._path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                log.info("Loaded settings from %s", self._path)
                return Settings(**{
                    k: v for k, v in data.items()
                    if k in Settings.__dataclass_fields__
                })
            except Exception as e:
                log.warning("Failed to load settings: %s. Using defaults.", e)
        return Settings()

    def save(self):
        """Persist current settings to disk."""
        try:
            with open(self._path, "w", encoding="utf-8") as f:
                json.dump(asdict(self.settings), f, indent=2)
            log.info("Settings saved to %s", self._path)
        except Exception as e:
            log.error("Failed to save settings: %s", e)

    def update(self, **kwargs):
        """Update specific settings and save."""
        for key, value in kwargs.items():
            if hasattr(self.settings, key):
                setattr(self.settings, key, value)
        self.save()

    def get_api_key(self) -> str:
        """Get OpenAI API key from settings or environment."""
        key = self.settings.openai_api_key
        if not key:
            key = os.environ.get("OPENAI_API_KEY", "")
        return key

    @property
    def data_dir(self) -> Path:
        return self._dir
