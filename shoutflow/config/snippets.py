"""Snippet library manager for voice-triggered text shortcuts."""

import json
from pathlib import Path
from typing import Optional

from shoutflow.utils.logger import log


class SnippetManager:
    """Manages voice shortcuts that expand to full text.

    Example: saying "calendar link" expands to "Book a call: https://cal.com/you"
    Snippets are checked during post-processing by GPT.
    """

    def __init__(self, data_dir: Path):
        self._path = data_dir / "snippets.json"
        self._snippets: dict[str, str] = self._load()

    def _load(self) -> dict[str, str]:
        """Load snippets from disk."""
        if self._path.exists():
            try:
                with open(self._path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    log.info("Loaded %d snippets", len(data))
                    return data
            except Exception as e:
                log.warning("Failed to load snippets: %s", e)
        return {}

    def _save(self):
        """Persist snippets to disk."""
        try:
            with open(self._path, "w", encoding="utf-8") as f:
                json.dump(self._snippets, f, indent=2)
        except Exception as e:
            log.error("Failed to save snippets: %s", e)

    @property
    def snippets(self) -> dict[str, str]:
        """Get all snippets as {trigger: expansion}."""
        return dict(self._snippets)

    def add(self, trigger: str, expansion: str):
        """Add or update a snippet."""
        trigger = trigger.strip().lower()
        expansion = expansion.strip()
        if trigger and expansion:
            self._snippets[trigger] = expansion
            self._save()
            log.info("Added snippet: '%s' -> '%s'", trigger, expansion[:50])

    def remove(self, trigger: str):
        """Remove a snippet by its trigger phrase."""
        trigger = trigger.strip().lower()
        if trigger in self._snippets:
            del self._snippets[trigger]
            self._save()
            log.info("Removed snippet: '%s'", trigger)

    def get_map(self) -> Optional[dict[str, str]]:
        """Get snippet map for GPT processing, or None if empty."""
        return self._snippets if self._snippets else None
